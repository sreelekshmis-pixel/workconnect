from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import get_db
from config import SKILLS_LIST, AVAILABILITY_OPTIONS, LOCALITY_DIRECTORY, lookup_location_coords
from services.auth import role_required, get_current_user
from services.matching import calculate_match, haversine_km

worker_bp = Blueprint("worker", __name__, url_prefix="/worker")


@worker_bp.route("/dashboard")
@role_required("worker")
def dashboard():
    db = get_db()
    worker, _ = get_current_user()

    stats = {
        "total_apps": db.execute("SELECT COUNT(*) FROM applications WHERE worker_id = ?", (worker["id"],)).fetchone()[0],
        "accepted_apps": db.execute(
            "SELECT COUNT(*) FROM applications WHERE worker_id = ? AND status = 'Accepted'",
            (worker["id"],),
        ).fetchone()[0],
        "favourites_count": db.execute("SELECT COUNT(*) FROM favourites WHERE worker_id = ?", (worker["id"],)).fetchone()[0],
        "unread_notifs": db.execute(
            "SELECT COUNT(*) FROM notifications WHERE user_role = 'worker' AND user_id = ? AND is_read = 0",
            (worker["id"],),
        ).fetchone()[0],
    }

    wage_totals = db.execute(
        """SELECT COALESCE(SUM(total_earned), 0) AS earned,
                  COALESCE(SUM(amount_paid), 0) AS paid,
                  COALESCE(SUM(pending_amount), 0) AS pending
           FROM wage_records WHERE worker_id = ?""",
        (worker["id"],),
    ).fetchone()

    active_jobs = db.execute(
        """SELECT j.*, e.name AS employer_name, e.company_name, e.verification_status
           FROM jobs j JOIN employers e ON j.employer_id = e.id
           WHERE j.status = 'active'"""
    ).fetchall()

    app_map = {
        r["job_id"]: r["status"]
        for r in db.execute("SELECT job_id, status FROM applications WHERE worker_id = ?", (worker["id"],)).fetchall()
    }
    fav_set = {
        r["job_id"]
        for r in db.execute("SELECT job_id FROM favourites WHERE worker_id = ?", (worker["id"],)).fetchall()
    }

    matched_jobs = []
    for j in active_jobs:
        item = dict(j)
        item["match"] = calculate_match(worker, j)
        item["application_status"] = app_map.get(j["id"])
        item["is_favourite"] = j["id"] in fav_set
        matched_jobs.append(item)

    matched_jobs.sort(key=lambda x: x["match"]["score"], reverse=True)

    return render_template(
        "worker/dashboard.html",
        worker=worker,
        stats=stats,
        wage_totals=wage_totals,
        top_jobs=matched_jobs[:5],
        availability_options=AVAILABILITY_OPTIONS,
    )


@worker_bp.route("/availability", methods=["POST"])
@role_required("worker")
def update_availability():
    worker, _ = get_current_user()
    availability = (request.form.get("availability") or "").strip()
    if availability not in AVAILABILITY_OPTIONS:
        flash("Please choose a valid availability option.", "danger")
        return redirect(url_for("worker.dashboard"))

    db = get_db()
    db.execute("UPDATE workers SET availability = ? WHERE id = ?", (availability, worker["id"]))
    db.commit()
    flash(f"Availability updated to '{availability}'.", "success")
    return redirect(request.referrer or url_for("worker.dashboard"))


@worker_bp.route("/profile", methods=["GET", "POST"])
@role_required("worker")
def profile():
    db = get_db()
    worker, _ = get_current_user()

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        city = (request.form.get("city") or "Bengaluru").strip()
        locality = (request.form.get("locality") or "").strip()
        pincode = (request.form.get("pincode") or "").strip()
        skills = [s.strip() for s in request.form.getlist("skills") if s.strip()]
        exp_raw = request.form.get("experience_years") or "0"
        exp_summary = (request.form.get("experience_summary") or "").strip()
        wage_raw = request.form.get("daily_wage_expectation") or "700"
        availability = (request.form.get("availability") or "Immediate (Today)").strip()
        bio = (request.form.get("bio") or "").strip()
        lat_raw = (request.form.get("latitude") or "").strip()
        lng_raw = (request.form.get("longitude") or "").strip()

        if not name:
            flash("Name cannot be empty.", "danger")
            return redirect(url_for("worker.profile"))
        if not skills:
            flash("Please select at least one skill.", "danger")
            return redirect(url_for("worker.profile"))

        try:
            experience_years = max(0, min(60, int(exp_raw)))
        except ValueError:
            experience_years = worker["experience_years"]
        try:
            daily_wage = max(100, min(10000, int(wage_raw)))
        except ValueError:
            daily_wage = worker["daily_wage_expectation"]

        lat = lng = None
        if lat_raw and lng_raw:
            try:
                lat, lng = float(lat_raw), float(lng_raw)
            except ValueError:
                lat = lng = None

        dir_lat, dir_lng, matched_city, matched_loc, matched_pin = lookup_location_coords(city, locality, pincode)
        if lat is None or lng is None:
            lat, lng = dir_lat, dir_lng
        final_city = matched_city or city or "Bengaluru"
        final_loc = matched_loc or locality
        final_pin = matched_pin or pincode
        location_display = ", ".join(p for p in [final_loc, final_city] if p)

        db.execute(
            """UPDATE workers SET
                name = ?, email = ?, location = ?, city = ?, locality = ?, pincode = ?,
                latitude = ?, longitude = ?, skills = ?, experience_years = ?,
                experience_summary = ?, daily_wage_expectation = ?, availability = ?, bio = ?
               WHERE id = ?""",
            (
                name, email, location_display, final_city, final_loc, final_pin,
                lat, lng, ", ".join(skills), experience_years,
                exp_summary, daily_wage, availability, bio, worker["id"],
            ),
        )
        db.commit()
        flash("Your worker profile has been updated.", "success")
        return redirect(url_for("worker.profile"))

    selected_skills = [s.strip() for s in (worker["skills"] or "").split(",") if s.strip()]
    return render_template(
        "worker/profile.html",
        worker=worker,
        skills_list=SKILLS_LIST,
        availability_options=AVAILABILITY_OPTIONS,
        localities=LOCALITY_DIRECTORY,
        selected_skills=selected_skills,
    )


@worker_bp.route("/digital-profile")
@role_required("worker")
def digital_profile():
    db = get_db()
    worker, _ = get_current_user()

    completed_jobs = db.execute(
        """SELECT j.*, e.company_name, e.name AS employer_name, e.verification_status,
                  COALESCE(w.days_worked, 0) AS days_worked,
                  COALESCE(w.total_earned, 0) AS total_earned
           FROM applications a
           JOIN jobs j ON a.job_id = j.id
           JOIN employers e ON j.employer_id = e.id
           LEFT JOIN wage_records w ON w.job_id = j.id AND w.worker_id = a.worker_id
           WHERE a.worker_id = ? AND a.status = 'Accepted' AND j.status = 'completed'
           ORDER BY j.job_date DESC""",
        (worker["id"],),
    ).fetchall()

    reviews = db.execute(
        """SELECT r.*, e.company_name, e.name AS employer_name, j.title AS job_title
           FROM reviews r
           JOIN employers e ON r.reviewer_id = e.id
           JOIN jobs j ON r.job_id = j.id
           WHERE r.reviewee_role = 'worker' AND r.reviewee_id = ?
           ORDER BY r.created_at DESC""",
        (worker["id"],),
    ).fetchall()

    rating_row = db.execute(
        "SELECT AVG(rating) AS avg_r, COUNT(*) AS cnt FROM reviews WHERE reviewee_role = 'worker' AND reviewee_id = ?",
        (worker["id"],),
    ).fetchone()

    total_days = db.execute(
        "SELECT COALESCE(SUM(days_worked), 0) FROM wage_records WHERE worker_id = ?",
        (worker["id"],),
    ).fetchone()[0]

    return render_template(
        "worker/digital_card.html",
        worker=worker,
        completed_jobs=completed_jobs,
        reviews=reviews,
        avg_rating=round(rating_row["avg_r"], 1) if rating_row["avg_r"] else None,
        reviews_count=rating_row["cnt"],
        total_days=total_days,
    )


@worker_bp.route("/jobs")
@role_required("worker")
def jobs():
    db = get_db()
    worker, _ = get_current_user()

    q = (request.args.get("q") or "").strip()
    skill = (request.args.get("skill") or "").strip()
    city = (request.args.get("city") or "").strip()
    locality = (request.args.get("locality") or "").strip()
    pincode = (request.args.get("pincode") or "").strip()
    max_distance_raw = (request.args.get("max_distance") or "").strip()
    ref_locality = (request.args.get("ref_locality") or "").strip()
    ref_pincode = (request.args.get("ref_pincode") or "").strip()

    # Build a temporary worker view if user overrides reference location manually
    worker_for_match = dict(worker)
    if ref_locality or ref_pincode:
        rlat, rlng, rcity, rloc, rpin = lookup_location_coords(city, ref_locality, ref_pincode)
        if rlat is not None:
            worker_for_match["latitude"] = rlat
            worker_for_match["longitude"] = rlng
        if rloc:
            worker_for_match["locality"] = rloc
        if rpin:
            worker_for_match["pincode"] = rpin

    sql = """SELECT j.*, e.name AS employer_name, e.company_name, e.verification_status
             FROM jobs j JOIN employers e ON j.employer_id = e.id
             WHERE j.status = 'active'"""
    params = []
    if q:
        sql += " AND (LOWER(j.title) LIKE ? OR LOWER(j.description) LIKE ? OR LOWER(j.required_skills) LIKE ?)"
        lq = f"%{q.lower()}%"
        params.extend([lq, lq, lq])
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

    rows = db.execute(sql, params).fetchall()
    app_map = {
        r["job_id"]: r["status"]
        for r in db.execute("SELECT job_id, status FROM applications WHERE worker_id = ?", (worker["id"],)).fetchall()
    }
    fav_set = {
        r["job_id"]
        for r in db.execute("SELECT job_id FROM favourites WHERE worker_id = ?", (worker["id"],)).fetchall()
    }

    max_dist = None
    if max_distance_raw:
        try:
            max_dist = float(max_distance_raw)
        except ValueError:
            max_dist = None

    jobs_list = []
    for row in rows:
        item = dict(row)
        match = calculate_match(worker_for_match, row)
        if max_dist is not None and match["distance_km"] is not None and match["distance_km"] > max_dist:
            continue
        item["match"] = match
        item["application_status"] = app_map.get(row["id"])
        item["is_favourite"] = row["id"] in fav_set
        jobs_list.append(item)

    jobs_list.sort(key=lambda x: x["match"]["score"], reverse=True)

    return render_template(
        "worker/jobs.html",
        worker=worker,
        jobs=jobs_list,
        skills_list=SKILLS_LIST,
        localities=LOCALITY_DIRECTORY,
        filters={
            "q": q,
            "skill": skill,
            "city": city,
            "locality": locality,
            "pincode": pincode,
            "max_distance": max_distance_raw,
            "ref_locality": ref_locality,
            "ref_pincode": ref_pincode,
        },
    )


@worker_bp.route("/jobs/<int:job_id>/apply", methods=["POST"])
@role_required("worker")
def apply_job(job_id):
    db = get_db()
    worker, _ = get_current_user()
    cover_note = (request.form.get("cover_note") or "").strip()

    job = db.execute("SELECT * FROM jobs WHERE id = ? AND status = 'active'", (job_id,)).fetchone()
    if not job:
        flash("This job is no longer open for applications.", "warning")
        return redirect(url_for("worker.jobs"))

    existing = db.execute(
        "SELECT id FROM applications WHERE job_id = ? AND worker_id = ?",
        (job_id, worker["id"]),
    ).fetchone()
    if existing:
        flash("You have already applied for this job.", "info")
        return redirect(request.referrer or url_for("public.job_detail", job_id=job_id))

    match = calculate_match(worker, job)
    db.execute(
        """INSERT INTO applications (job_id, worker_id, cover_note, match_score, status)
           VALUES (?, ?, ?, ?, 'Pending')""",
        (job_id, worker["id"], cover_note, match["score"]),
    )
    db.execute(
        """INSERT INTO notifications (user_role, user_id, title, message, link)
           VALUES ('employer', ?, ?, ?, ?)""",
        (
            job["employer_id"],
            f"New Applicant: {worker['name']} ({match['score']}% Match)",
            f"{worker['name']} applied for '{job['title']}'.",
            f"/employer/jobs/{job_id}/applicants",
        ),
    )
    db.commit()
    flash("Application submitted successfully!", "success")
    return redirect(request.referrer or url_for("worker.applications"))


@worker_bp.route("/jobs/<int:job_id>/favourite", methods=["POST"])
@role_required("worker")
def toggle_favourite(job_id):
    db = get_db()
    worker, _ = get_current_user()

    job = db.execute("SELECT id FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not job:
        flash("Job not found.", "warning")
        return redirect(url_for("worker.jobs"))

    existing = db.execute(
        "SELECT id FROM favourites WHERE worker_id = ? AND job_id = ?",
        (worker["id"], job_id),
    ).fetchone()

    if existing:
        db.execute("DELETE FROM favourites WHERE id = ?", (existing["id"],))
        flash("Removed from saved jobs.", "info")
    else:
        db.execute("INSERT INTO favourites (worker_id, job_id) VALUES (?, ?)", (worker["id"], job_id))
        flash("Job saved to your favourites.", "success")
    db.commit()
    return redirect(request.referrer or url_for("worker.jobs"))


@worker_bp.route("/favourites")
@role_required("worker")
def favourites():
    db = get_db()
    worker, _ = get_current_user()

    rows = db.execute(
        """SELECT j.*, e.company_name, e.name AS employer_name, e.verification_status
           FROM favourites f
           JOIN jobs j ON f.job_id = j.id
           JOIN employers e ON j.employer_id = e.id
           WHERE f.worker_id = ? AND j.status != 'removed'
           ORDER BY f.created_at DESC""",
        (worker["id"],),
    ).fetchall()

    app_map = {
        r["job_id"]: r["status"]
        for r in db.execute("SELECT job_id, status FROM applications WHERE worker_id = ?", (worker["id"],)).fetchall()
    }

    fav_jobs = []
    for row in rows:
        item = dict(row)
        item["match"] = calculate_match(worker, row)
        item["application_status"] = app_map.get(row["id"])
        fav_jobs.append(item)

    return render_template("worker/favourites.html", jobs=fav_jobs, worker=worker)


@worker_bp.route("/applications")
@role_required("worker")
def applications():
    db = get_db()
    worker, _ = get_current_user()

    rows = db.execute(
        """SELECT a.*, j.title, j.location, j.city, j.locality, j.daily_wage, j.working_hours,
                  j.job_date, j.duration_days, j.status AS job_status,
                  e.id AS employer_id, e.name AS employer_name, e.company_name, e.phone AS employer_phone,
                  e.verification_status
           FROM applications a
           JOIN jobs j ON a.job_id = j.id
           JOIN employers e ON j.employer_id = e.id
           WHERE a.worker_id = ?
           ORDER BY a.applied_at DESC""",
        (worker["id"],),
    ).fetchall()

    reviewed_jobs = {
        r["job_id"]
        for r in db.execute(
            "SELECT job_id FROM reviews WHERE reviewer_role = 'worker' AND reviewer_id = ?",
            (worker["id"],),
        ).fetchall()
    }

    return render_template(
        "worker/applications.html",
        applications=rows,
        reviewed_jobs=reviewed_jobs,
    )


@worker_bp.route("/reviews/employer", methods=["POST"])
@role_required("worker")
def review_employer():
    db = get_db()
    worker, _ = get_current_user()
    try:
        job_id = int(request.form.get("job_id") or 0)
        rating = int(request.form.get("rating") or 5)
    except ValueError:
        flash("Invalid review submission.", "danger")
        return redirect(url_for("worker.applications"))

    comment = (request.form.get("comment") or "").strip()
    rating = max(1, min(5, rating))

    app_row = db.execute(
        """SELECT a.*, j.employer_id, j.status AS job_status
           FROM applications a JOIN jobs j ON a.job_id = j.id
           WHERE a.job_id = ? AND a.worker_id = ? AND a.status = 'Accepted' AND j.status = 'completed'""",
        (job_id, worker["id"]),
    ).fetchone()

    if not app_row:
        flash("You can only review an employer after completing an accepted job.", "warning")
        return redirect(url_for("worker.applications"))

    db.execute(
        """INSERT OR REPLACE INTO reviews (job_id, reviewer_role, reviewer_id, reviewee_role, reviewee_id, rating, comment)
           VALUES (?, 'worker', ?, 'employer', ?, ?, ?)""",
        (job_id, worker["id"], app_row["employer_id"], rating, comment),
    )
    db.commit()
    flash("Thank you! Your employer review has been saved.", "success")
    return redirect(url_for("worker.applications"))


@worker_bp.route("/attendance-wages")
@role_required("worker")
def attendance_wages():
    db = get_db()
    worker, _ = get_current_user()

    wage_records = db.execute(
        """SELECT w.*, j.title AS job_title, j.location, j.status AS job_status,
                  e.company_name, e.name AS employer_name
           FROM wage_records w
           JOIN jobs j ON w.job_id = j.id
           JOIN employers e ON w.employer_id = e.id
           WHERE w.worker_id = ?
           ORDER BY w.last_updated DESC""",
        (worker["id"],),
    ).fetchall()

    attendance_logs = db.execute(
        """SELECT att.*, j.title AS job_title, e.company_name
           FROM attendance att
           JOIN jobs j ON att.job_id = j.id
           JOIN employers e ON att.employer_id = e.id
           WHERE att.worker_id = ?
           ORDER BY att.work_date DESC""",
        (worker["id"],),
    ).fetchall()

    totals = db.execute(
        """SELECT COALESCE(SUM(days_worked), 0) AS days,
                  COALESCE(SUM(total_earned), 0) AS earned,
                  COALESCE(SUM(amount_paid), 0) AS paid,
                  COALESCE(SUM(pending_amount), 0) AS pending
           FROM wage_records WHERE worker_id = ?""",
        (worker["id"],),
    ).fetchone()

    return render_template(
        "worker/attendance_wages.html",
        wage_records=wage_records,
        attendance_logs=attendance_logs,
        totals=totals,
    )


@worker_bp.route("/notifications")
@role_required("worker")
def notifications():
    db = get_db()
    worker, _ = get_current_user()

    rows = db.execute(
        """SELECT * FROM notifications
           WHERE user_role = 'worker' AND user_id = ?
           ORDER BY created_at DESC, id DESC""",
        (worker["id"],),
    ).fetchall()

    db.execute(
        "UPDATE notifications SET is_read = 1 WHERE user_role = 'worker' AND user_id = ?",
        (worker["id"],),
    )
    db.commit()

    return render_template("worker/notifications.html", notifications=rows)
