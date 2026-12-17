from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from database import get_db
from config import SKILLS_LIST, LOCALITY_DIRECTORY, lookup_location_coords
from services.auth import get_current_user
from services.matching import calculate_match, haversine_km

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
    db = get_db()
    user, role = get_current_user()

    # Category counts from active jobs
    cat_counts_rows = db.execute(
        "SELECT category, COUNT(*) AS cnt FROM jobs WHERE status = 'active' GROUP BY category"
    ).fetchall()
    cat_counts = {row["category"]: row["cnt"] for row in cat_counts_rows}
    categories = [{"name": sk, "count": cat_counts.get(sk, 0)} for sk in SKILLS_LIST]

    # Featured active jobs (prioritize verified employers, newest first)
    raw_jobs = db.execute(
        """SELECT j.*, e.name AS employer_name, e.company_name, e.verification_status
           FROM jobs j
           JOIN employers e ON j.employer_id = e.id
           WHERE j.status = 'active'
           ORDER BY CASE e.verification_status WHEN 'verified' THEN 0 ELSE 1 END, j.created_at DESC, j.id ASC
           LIMIT 6"""
    ).fetchall()

    featured_jobs = []
    for job in raw_jobs:
        item = dict(job)
        if role == "worker" and user is not None:
            item["match"] = calculate_match(user, job)
        else:
            item["match"] = None
        featured_jobs.append(item)

    if role == "worker" and user is not None:
        featured_jobs.sort(key=lambda x: x["match"]["score"], reverse=True)

    # Real platform metrics from DB
    stats = {
        "workers_count": db.execute("SELECT COUNT(*) FROM workers WHERE is_active = 1").fetchone()[0],
        "employers_count": db.execute("SELECT COUNT(*) FROM employers WHERE is_active = 1").fetchone()[0],
        "active_jobs_count": db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'active'").fetchone()[0],
        "completed_jobs_count": db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'completed'").fetchone()[0],
    }

    # Recent genuine reviews for testimonials
    testimonials = db.execute(
        """SELECT r.*,
                  CASE WHEN r.reviewer_role = 'worker' THEN w.name ELSE e.company_name END AS reviewer_name,
                  CASE WHEN r.reviewer_role = 'worker' THEN w.locality ELSE e.locality END AS reviewer_loc,
                  j.title AS job_title
           FROM reviews r
           LEFT JOIN workers w ON r.reviewer_role = 'worker' AND r.reviewer_id = w.id
           LEFT JOIN employers e ON r.reviewer_role = 'employer' AND r.reviewer_id = e.id
           JOIN jobs j ON r.job_id = j.id
           ORDER BY r.rating DESC, r.id DESC
           LIMIT 3"""
    ).fetchall()

    return render_template(
        "index.html",
        categories=categories,
        featured_jobs=featured_jobs,
        stats=stats,
        testimonials=testimonials,
    )


@public_bp.route("/jobs")
def browse_jobs():
    db = get_db()
    user, role = get_current_user()

    q = (request.args.get("q") or "").strip()
    skill = (request.args.get("skill") or "").strip()
    city = (request.args.get("city") or "").strip()
    locality = (request.args.get("locality") or "").strip()
    pincode = (request.args.get("pincode") or "").strip()
    max_distance_raw = (request.args.get("max_distance") or "").strip()
    min_wage_raw = (request.args.get("min_wage") or "").strip()
    ref_locality = (request.args.get("ref_locality") or "").strip()
    ref_pincode = (request.args.get("ref_pincode") or "").strip()
    user_lat_raw = (request.args.get("user_lat") or "").strip()
    user_lng_raw = (request.args.get("user_lng") or "").strip()
    sort_by = (request.args.get("sort_by") or "recommended").strip()

    # Determine reference coordinates for distance calculation
    ref_lat = ref_lng = None
    ref_label = ""
    if user_lat_raw and user_lng_raw:
        try:
            ref_lat = float(user_lat_raw)
            ref_lng = float(user_lng_raw)
            ref_label = "Your GPS Location"
        except ValueError:
            ref_lat = ref_lng = None
    elif ref_locality or ref_pincode:
        ref_lat, ref_lng, _, matched_loc, matched_pin = lookup_location_coords(
            city, ref_locality or locality, ref_pincode or pincode
        )
        ref_label = matched_loc or ref_pincode or ref_locality
    elif role == "worker" and user is not None:
        ref_lat = user["latitude"]
        ref_lng = user["longitude"]
        ref_label = user["locality"] or user["location"]

    sql = """SELECT j.*, e.name AS employer_name, e.company_name, e.verification_status
             FROM jobs j
             JOIN employers e ON j.employer_id = e.id
             WHERE j.status = 'active'"""
    params = []

    if q:
        sql += " AND (LOWER(j.title) LIKE ? OR LOWER(j.description) LIKE ? OR LOWER(j.required_skills) LIKE ?)"
        like_q = f"%{q.lower()}%"
        params.extend([like_q, like_q, like_q])
    if skill:
        sql += " AND (LOWER(j.required_skills) LIKE ? OR LOWER(j.category) = ?)"
        params.extend([f"%{skill.lower()}%", skill.lower()])
    if city:
        sql += " AND LOWER(j.city) LIKE ?"
        params.append(f"%{city.lower()}%")
    if locality:
        sql += " AND (LOWER(j.locality) LIKE ? OR LOWER(j.location) LIKE ?)"
        params.extend([f"%{locality.lower()}%", f"%{locality.lower()}%"])
    if pincode:
        sql += " AND j.pincode LIKE ?"
        params.append(f"%{pincode}%")
    if min_wage_raw:
        try:
            min_wage = int(min_wage_raw)
            sql += " AND j.daily_wage >= ?"
            params.append(min_wage)
        except ValueError:
            pass

    sql += " ORDER BY j.created_at DESC, j.id DESC"
    rows = db.execute(sql, params).fetchall()

    fav_ids = set()
    applied_ids = {}
    if role == "worker" and user is not None:
        fav_rows = db.execute("SELECT job_id FROM favourites WHERE worker_id = ?", (user["id"],)).fetchall()
        fav_ids = {r["job_id"] for r in fav_rows}
        app_rows = db.execute("SELECT job_id, status FROM applications WHERE worker_id = ?", (user["id"],)).fetchall()
        applied_ids = {r["job_id"]: r["status"] for r in app_rows}

    max_dist = None
    if max_distance_raw:
        try:
            max_dist = float(max_distance_raw)
        except ValueError:
            max_dist = None

    jobs = []
    for row in rows:
        item = dict(row)
        dist = haversine_km(ref_lat, ref_lng, row["latitude"], row["longitude"])
        item["distance_km"] = dist
        if max_dist is not None and dist is not None and dist > max_dist:
            continue
        if max_dist is not None and dist is None and ref_lat is not None:
            continue

        if role == "worker" and user is not None:
            item["match"] = calculate_match(user, row)
        else:
            item["match"] = None
        item["is_favourite"] = row["id"] in fav_ids
        item["application_status"] = applied_ids.get(row["id"])
        jobs.append(item)

    if sort_by == "wage_high":
        jobs.sort(key=lambda x: x["daily_wage"], reverse=True)
    elif sort_by == "distance" and ref_lat is not None:
        jobs.sort(key=lambda x: x["distance_km"] if x["distance_km"] is not None else 9999)
    elif role == "worker" and user is not None:
        jobs.sort(key=lambda x: x["match"]["score"], reverse=True)

    return render_template(
        "jobs_browse.html",
        jobs=jobs,
        skills_list=SKILLS_LIST,
        localities=LOCALITY_DIRECTORY,
        ref_label=ref_label,
        has_ref_coords=(ref_lat is not None and ref_lng is not None),
        filters={
            "q": q,
            "skill": skill,
            "city": city,
            "locality": locality,
            "pincode": pincode,
            "max_distance": max_distance_raw,
            "min_wage": min_wage_raw,
            "ref_locality": ref_locality,
            "ref_pincode": ref_pincode,
            "sort_by": sort_by,
        },
    )


@public_bp.route("/jobs/<int:job_id>")
def job_detail(job_id):
    db = get_db()
    user, role = get_current_user()

    job = db.execute(
        """SELECT j.*, e.id AS emp_id, e.name AS employer_name, e.company_name,
                  e.business_type, e.company_details, e.phone AS employer_phone,
                  e.verification_status, e.location AS employer_location
           FROM jobs j
           JOIN employers e ON j.employer_id = e.id
           WHERE j.id = ?""",
        (job_id,),
    ).fetchone()

    if not job or job["status"] == "removed":
        flash("Job listing not found or removed.", "warning")
        return redirect(url_for("public.browse_jobs"))

    match = None
    existing_app = None
    is_favourite = False
    if role == "worker" and user is not None:
        match = calculate_match(user, job)
        existing_app = db.execute(
            "SELECT * FROM applications WHERE job_id = ? AND worker_id = ?",
            (job_id, user["id"]),
        ).fetchone()
        fav = db.execute(
            "SELECT id FROM favourites WHERE job_id = ? AND worker_id = ?",
            (job_id, user["id"]),
        ).fetchone()
        is_favourite = fav is not None

    emp_reviews = db.execute(
        """SELECT r.*, w.name AS reviewer_name, j.title AS job_title
           FROM reviews r
           JOIN workers w ON r.reviewer_id = w.id
           JOIN jobs j ON r.job_id = j.id
           WHERE r.reviewee_role = 'employer' AND r.reviewee_id = ?
           ORDER BY r.created_at DESC""",
        (job["emp_id"],),
    ).fetchall()

    avg_rating_row = db.execute(
        """SELECT AVG(rating) AS avg_r, COUNT(*) AS cnt
           FROM reviews WHERE reviewee_role = 'employer' AND reviewee_id = ?""",
        (job["emp_id"],),
    ).fetchone()

    return render_template(
        "job_detail.html",
        job=job,
        match=match,
        existing_app=existing_app,
        is_favourite=is_favourite,
        emp_reviews=emp_reviews,
        avg_rating=round(avg_rating_row["avg_r"], 1) if avg_rating_row["avg_r"] else None,
        reviews_count=avg_rating_row["cnt"],
    )


@public_bp.route("/about")
def about():
    return render_template("about.html")


@public_bp.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip()
        subject = (request.form.get("subject") or "").strip()
        message = (request.form.get("message") or "").strip()

        if not name or not subject or not message:
            flash("Please fill in your name, subject, and message.", "danger")
            return render_template("contact.html", form_data=request.form)

        db = get_db()
        db.execute(
            """INSERT INTO contact_messages (name, phone, email, subject, message)
               VALUES (?, ?, ?, ?, ?)""",
            (name, phone, email, subject, message),
        )
        db.commit()
        flash("Thank you for contacting WorkConnect! Our support team has received your message.", "success")
        return redirect(url_for("public.contact"))

    return render_template("contact.html", form_data={})


@public_bp.route("/report", methods=["GET", "POST"])
def report_issue():
    user, role = get_current_user()
    target_type = request.values.get("target_type", "job")
    target_id_raw = request.values.get("target_id", "0")

    if request.method == "POST":
        reporter_name = (request.form.get("reporter_name") or (user["name"] if user else "")).strip()
        reason = (request.form.get("reason") or "").strip()
        details = (request.form.get("details") or "").strip()
        target_type = (request.form.get("target_type") or "other").strip()
        try:
            target_id = int(request.form.get("target_id") or 0)
        except ValueError:
            target_id = 0

        if not reporter_name or not reason or not details:
            flash("Please provide your name, reason, and details of the problem.", "danger")
            return render_template(
                "report.html",
                target_type=target_type,
                target_id=target_id,
                form_data=request.form,
            )

        db = get_db()
        db.execute(
            """INSERT INTO reports (reporter_role, reporter_id, reporter_name, target_type, target_id, reason, details)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (role or "guest", user["id"] if user else 0, reporter_name, target_type, target_id, reason, details),
        )
        db.commit()
        flash("Your report has been submitted to the WorkConnect moderation team.", "success")
        return redirect(url_for("public.index"))

    return render_template(
        "report.html",
        target_type=target_type,
        target_id=target_id_raw,
        form_data={},
    )


@public_bp.route("/set-lang/<lang>")
def set_language(lang):
    if lang in ("en", "kn"):
        session["lang"] = lang
    next_url = request.args.get("next") or request.referrer or url_for("public.index")
    if not next_url.startswith("/"):
        next_url = url_for("public.index")
    return redirect(next_url)


@public_bp.route("/api/localities")
def api_localities():
    return jsonify(LOCALITY_DIRECTORY)
