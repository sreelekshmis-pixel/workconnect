from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import get_db
from config import SKILLS_LIST, AVAILABILITY_OPTIONS, LOCALITY_DIRECTORY, lookup_location_coords
from services.auth import role_required, get_current_user
from services.matching import calculate_match, notify_matching_workers

employer_bp = Blueprint("employer", __name__, url_prefix="/employer")


@employer_bp.route("/dashboard")
@role_required("employer")
def dashboard():
    db = get_db()
    employer, _ = get_current_user()

    jobs = db.execute(
        """SELECT j.*,
                  (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id) AS total_apps,
                  (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id AND a.status = 'Pending') AS pending_apps,
                  (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id AND a.status = 'Accepted') AS accepted_apps
           FROM jobs j
           WHERE j.employer_id = ? AND j.status != 'removed'
           ORDER BY CASE j.status WHEN 'active' THEN 0 ELSE 1 END, j.created_at DESC""",
        (employer["id"],),
    ).fetchall()

    stats = {
        "active_jobs": sum(1 for j in jobs if j["status"] == "active"),
        "completed_jobs": sum(1 for j in jobs if j["status"] == "completed"),
        "total_applications": sum(j["total_apps"] for j in jobs),
        "pending_applications": sum(j["pending_apps"] for j in jobs),
        "accepted_workers": sum(j["accepted_apps"] for j in jobs),
    }

    notifications = db.execute(
        """SELECT * FROM notifications
           WHERE user_role = 'employer' AND user_id = ?
           ORDER BY created_at DESC LIMIT 5""",
        (employer["id"],),
    ).fetchall()

    return render_template(
        "employer/dashboard.html",
        employer=employer,
        jobs=jobs,
        stats=stats,
        notifications=notifications,
    )


@employer_bp.route("/profile", methods=["GET", "POST"])
@role_required("employer")
def profile():
    db = get_db()
    employer, _ = get_current_user()

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip()
        company_name = (request.form.get("company_name") or "").strip()
        business_type = (request.form.get("business_type") or "Contractor").strip()
        company_details = (request.form.get("company_details") or "").strip()
        city = (request.form.get("city") or "Bengaluru").strip()
        locality = (request.form.get("locality") or "").strip()
        pincode = (request.form.get("pincode") or "").strip()
        ver_note = (request.form.get("verification_doc_note") or "").strip()
        request_ver = request.form.get("request_verification") == "1"

        if not name or not company_name:
            flash("Name and company/contractor name are required.", "danger")
            return redirect(url_for("employer.profile"))

        lat, lng, matched_city, matched_loc, matched_pin = lookup_location_coords(city, locality, pincode)
        final_city = matched_city or city or "Bengaluru"
        final_loc = matched_loc or locality
        final_pin = matched_pin or pincode
        location_display = ", ".join(p for p in [final_loc, final_city] if p)

        new_ver_status = employer["verification_status"]
        if request_ver and employer["verification_status"] != "verified":
            if not ver_note:
                flash("Please provide GST/PAN/Shop license or ID details to request verification.", "warning")
                return redirect(url_for("employer.profile"))
            new_ver_status = "pending"

        db.execute(
            """UPDATE employers SET
                name = ?, email = ?, company_name = ?, business_type = ?, company_details = ?,
                location = ?, city = ?, locality = ?, pincode = ?, latitude = ?, longitude = ?,
                verification_doc_note = ?, verification_status = ?,
                verification_requested_at = CASE WHEN ? = 'pending' THEN CURRENT_TIMESTAMP ELSE verification_requested_at END
               WHERE id = ?""",
            (
                name, email, company_name, business_type, company_details,
                location_display, final_city, final_loc, final_pin, lat, lng,
                ver_note, new_ver_status, new_ver_status, employer["id"],
            ),
        )
        db.commit()
        flash("Employer profile updated successfully.", "success")
        return redirect(url_for("employer.profile"))

    return render_template("employer/profile.html", employer=employer, localities=LOCALITY_DIRECTORY)


@employer_bp.route("/jobs/new", methods=["GET", "POST"])
@role_required("employer")
def post_job():
    db = get_db()
    employer, _ = get_current_user()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        req_skills = [s.strip() for s in request.form.getlist("required_skills") if s.strip()]
        workers_req_raw = request.form.get("workers_required") or "1"
        city = (request.form.get("city") or employer["city"] or "Bengaluru").strip()
        locality = (request.form.get("locality") or "").strip()
        pincode = (request.form.get("pincode") or "").strip()
        wage_raw = request.form.get("daily_wage") or ""
        working_hours = (request.form.get("working_hours") or "9:00 AM - 6:00 PM (8 hrs)").strip()
        job_date = (request.form.get("job_date") or date.today().isoformat()).strip()
        duration_raw = request.form.get("duration_days") or "1"
        min_exp_raw = request.form.get("min_experience_years") or "0"

        errors = []
        if not title or len(title) < 3:
            errors.append("Please enter a clear job title.")
        if not description or len(description) < 10:
            errors.append("Please provide a short job description.")
        if not req_skills:
            errors.append("Please select at least one required skill.")
        if not locality and not city:
            errors.append("Please specify the job city and locality.")
        try:
            daily_wage = int(wage_raw)
            if daily_wage < 100 or daily_wage > 20000:
                errors.append("Daily wage must be between ₹100 and ₹20,000.")
        except ValueError:
            errors.append("Please enter a valid daily wage amount.")
            daily_wage = 0

        try:
            workers_required = max(1, min(100, int(workers_req_raw)))
        except ValueError:
            workers_required = 1
        try:
            duration_days = max(1, min(365, int(duration_raw)))
        except ValueError:
            duration_days = 1
        try:
            min_exp = max(0, min(40, int(min_exp_raw)))
        except ValueError:
            min_exp = 0

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "employer/post_job.html",
                skills_list=SKILLS_LIST,
                localities=LOCALITY_DIRECTORY,
                employer=employer,
                form_data=request.form,
                selected_skills=req_skills,
                today=date.today().isoformat(),
            )

        lat, lng, matched_city, matched_loc, matched_pin = lookup_location_coords(city, locality, pincode)
        final_city = matched_city or city or "Bengaluru"
        final_loc = matched_loc or locality
        final_pin = matched_pin or pincode
        location_display = ", ".join(p for p in [final_loc, final_city] if p)

        cur = db.execute(
            """INSERT INTO jobs (
                employer_id, title, category, description, required_skills, workers_required,
                location, city, locality, pincode, latitude, longitude,
                daily_wage, working_hours, job_date, duration_days, min_experience_years, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')""",
            (
                employer["id"], title, req_skills[0], description, ", ".join(req_skills),
                workers_required, location_display, final_city, final_loc, final_pin,
                lat, lng, daily_wage, working_hours, job_date, duration_days, min_exp,
            ),
        )
        new_job_id = cur.lastrowid
        notified_count = notify_matching_workers(db, new_job_id)
        db.commit()

        flash(f"Job '{title}' posted successfully! {notified_count} matching worker(s) notified.", "success")
        return redirect(url_for("employer.dashboard"))

    return render_template(
        "employer/post_job.html",
        skills_list=SKILLS_LIST,
        localities=LOCALITY_DIRECTORY,
        employer=employer,
        form_data={},
        selected_skills=[],
        today=date.today().isoformat(),
    )


@employer_bp.route("/jobs/<int:job_id>/edit", methods=["GET", "POST"])
@role_required("employer")
def edit_job(job_id):
    db = get_db()
    employer, _ = get_current_user()

    job = db.execute(
        "SELECT * FROM jobs WHERE id = ? AND employer_id = ?",
        (job_id, employer["id"]),
    ).fetchone()
    if not job:
        flash("Job not found or access denied.", "danger")
        return redirect(url_for("employer.dashboard"))

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        req_skills = [s.strip() for s in request.form.getlist("required_skills") if s.strip()]
        city = (request.form.get("city") or "Bengaluru").strip()
        locality = (request.form.get("locality") or "").strip()
        pincode = (request.form.get("pincode") or "").strip()
        working_hours = (request.form.get("working_hours") or job["working_hours"]).strip()
        job_date = (request.form.get("job_date") or job["job_date"]).strip()
        status = (request.form.get("status") or job["status"]).strip()
        if status not in ("active", "completed", "closed"):
            status = job["status"]

        try:
            daily_wage = max(100, int(request.form.get("daily_wage") or job["daily_wage"]))
            workers_required = max(1, int(request.form.get("workers_required") or job["workers_required"]))
            duration_days = max(1, int(request.form.get("duration_days") or job["duration_days"]))
        except ValueError:
            flash("Please provide valid numeric values for wage, workers, and duration.", "danger")
            return redirect(url_for("employer.edit_job", job_id=job_id))

        if not title or not description or not req_skills:
            flash("Title, description, and required skills are mandatory.", "danger")
            return redirect(url_for("employer.edit_job", job_id=job_id))

        lat, lng, matched_city, matched_loc, matched_pin = lookup_location_coords(city, locality, pincode)
        final_city = matched_city or city
        final_loc = matched_loc or locality
        final_pin = matched_pin or pincode
        location_display = ", ".join(p for p in [final_loc, final_city] if p)

        db.execute(
            """UPDATE jobs SET
                title = ?, category = ?, description = ?, required_skills = ?,
                workers_required = ?, location = ?, city = ?, locality = ?, pincode = ?,
                latitude = ?, longitude = ?, daily_wage = ?, working_hours = ?,
                job_date = ?, duration_days = ?, status = ?
               WHERE id = ? AND employer_id = ?""",
            (
                title, req_skills[0], description, ", ".join(req_skills),
                workers_required, location_display, final_city, final_loc, final_pin,
                lat, lng, daily_wage, working_hours, job_date, duration_days, status,
                job_id, employer["id"],
            ),
        )
        db.commit()
        flash("Job updated successfully.", "success")
        return redirect(url_for("employer.dashboard"))

    selected_skills = [s.strip() for s in (job["required_skills"] or "").split(",") if s.strip()]
    return render_template(
        "employer/edit_job.html",
        job=job,
        skills_list=SKILLS_LIST,
        localities=LOCALITY_DIRECTORY,
        selected_skills=selected_skills,
    )


@employer_bp.route("/jobs/<int:job_id>/status", methods=["POST"])
@role_required("employer")
def update_job_status(job_id):
    db = get_db()
    employer, _ = get_current_user()
    new_status = (request.form.get("status") or "").strip()
    if new_status not in ("active", "completed", "closed"):
        flash("Invalid status.", "danger")
        return redirect(url_for("employer.dashboard"))

    db.execute(
        "UPDATE jobs SET status = ? WHERE id = ? AND employer_id = ?",
        (new_status, job_id, employer["id"]),
    )
    db.commit()
    flash(f"Job status changed to '{new_status}'.", "success")
    return redirect(url_for("employer.dashboard"))


@employer_bp.route("/jobs/<int:job_id>/applicants")
@role_required("employer")
def job_applicants(job_id):
    db = get_db()
    employer, _ = get_current_user()

    job = db.execute(
        "SELECT * FROM jobs WHERE id = ? AND employer_id = ?",
        (job_id, employer["id"]),
    ).fetchone()
    if not job:
        flash("Job not found or access denied.", "danger")
        return redirect(url_for("employer.dashboard"))

    rows = db.execute(
        """SELECT a.*, w.name, w.phone, w.location, w.city, w.locality, w.pincode,
                  w.latitude, w.longitude, w.skills, w.experience_years,
                  w.daily_wage_expectation, w.availability, w.bio,
                  (SELECT AVG(rating) FROM reviews r WHERE r.reviewee_role='worker' AND r.reviewee_id=w.id) AS avg_rating
           FROM applications a
           JOIN workers w ON a.worker_id = w.id
           WHERE a.job_id = ?
           ORDER BY a.match_score DESC, a.applied_at DESC""",
        (job_id,),
    ).fetchall()

    reviewed_workers = {
        r["reviewee_id"]
        for r in db.execute(
            "SELECT reviewee_id FROM reviews WHERE job_id = ? AND reviewer_role = 'employer' AND reviewer_id = ?",
            (job_id, employer["id"]),
        ).fetchall()
    }

    applicants = []
    for row in rows:
        item = dict(row)
        item["match"] = calculate_match(row, job)
        applicants.append(item)

    return render_template(
        "employer/job_applicants.html",
        job=job,
        applicants=applicants,
        reviewed_workers=reviewed_workers,
    )


@employer_bp.route("/applications/<int:app_id>/decision", methods=["POST"])
@role_required("employer")
def decide_application(app_id):
    db = get_db()
    employer, _ = get_current_user()
    decision = (request.form.get("decision") or "").strip()
    if decision not in ("Accepted", "Rejected"):
        flash("Invalid decision.", "danger")
        return redirect(url_for("employer.dashboard"))

    app_row = db.execute(
        """SELECT a.*, j.employer_id, j.title, j.daily_wage
           FROM applications a JOIN jobs j ON a.job_id = j.id
           WHERE a.id = ?""",
        (app_id,),
    ).fetchone()
    if not app_row or app_row["employer_id"] != employer["id"]:
        flash("Application not found or access denied.", "danger")
        return redirect(url_for("employer.dashboard"))

    db.execute(
        "UPDATE applications SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (decision, app_id),
    )

    if decision == "Accepted":
        existing_wage = db.execute(
            "SELECT id FROM wage_records WHERE job_id = ? AND worker_id = ?",
            (app_row["job_id"], app_row["worker_id"]),
        ).fetchone()
        if not existing_wage:
            db.execute(
                """INSERT INTO wage_records (
                    job_id, worker_id, employer_id, agreed_daily_wage,
                    days_worked, total_earned, amount_paid, pending_amount, payment_status
                ) VALUES (?, ?, ?, ?, 0, 0, 0, 0, 'Pending')""",
                (app_row["job_id"], app_row["worker_id"], employer["id"], app_row["daily_wage"]),
            )

    db.execute(
        """INSERT INTO notifications (user_role, user_id, title, message, link)
           VALUES ('worker', ?, ?, ?, ?)""",
        (
            app_row["worker_id"],
            f"Application {decision}: {app_row['title']}",
            f"{employer['company_name'] or employer['name']} marked your application as {decision}.",
            "/worker/applications",
        ),
    )
    db.commit()
    flash(f"Application marked as {decision}.", "success")
    return redirect(url_for("employer.job_applicants", job_id=app_row["job_id"]))


@employer_bp.route("/reviews/worker", methods=["POST"])
@role_required("employer")
def review_worker():
    db = get_db()
    employer, _ = get_current_user()
    try:
        job_id = int(request.form.get("job_id") or 0)
        worker_id = int(request.form.get("worker_id") or 0)
        rating = max(1, min(5, int(request.form.get("rating") or 5)))
    except ValueError:
        flash("Invalid review input.", "danger")
        return redirect(url_for("employer.dashboard"))

    comment = (request.form.get("comment") or "").strip()

    valid = db.execute(
        """SELECT a.id FROM applications a JOIN jobs j ON a.job_id = j.id
           WHERE a.job_id = ? AND a.worker_id = ? AND j.employer_id = ?
             AND a.status = 'Accepted' AND j.status = 'completed'""",
        (job_id, worker_id, employer["id"]),
    ).fetchone()
    if not valid:
        flash("Reviews can be submitted for accepted workers once the job is marked completed.", "warning")
        return redirect(url_for("employer.job_applicants", job_id=job_id))

    db.execute(
        """INSERT OR REPLACE INTO reviews (job_id, reviewer_role, reviewer_id, reviewee_role, reviewee_id, rating, comment)
           VALUES (?, 'employer', ?, 'worker', ?, ?, ?)""",
        (job_id, employer["id"], worker_id, rating, comment),
    )
    db.commit()
    flash("Worker review submitted.", "success")
    return redirect(url_for("employer.job_applicants", job_id=job_id))


@employer_bp.route("/workers")
@role_required("employer")
def search_workers():
    db = get_db()
    employer, _ = get_current_user()

    skill = (request.args.get("skill") or "").strip()
    city = (request.args.get("city") or "").strip()
    locality = (request.args.get("locality") or "").strip()
    availability = (request.args.get("availability") or "").strip()
    max_wage_raw = (request.args.get("max_wage") or "").strip()

    sql = """SELECT w.*,
                    (SELECT AVG(rating) FROM reviews r WHERE r.reviewee_role='worker' AND r.reviewee_id=w.id) AS avg_rating,
                    (SELECT COUNT(*) FROM reviews r WHERE r.reviewee_role='worker' AND r.reviewee_id=w.id) AS reviews_count
             FROM workers w WHERE w.is_active = 1"""
    params = []
    if skill:
        sql += " AND LOWER(w.skills) LIKE ?"
        params.append(f"%{skill.lower()}%")
    if city:
        sql += " AND LOWER(w.city) LIKE ?"
        params.append(f"%{city.lower()}%")
    if locality:
        sql += " AND (LOWER(w.locality) LIKE ? OR LOWER(w.location) LIKE ? OR w.pincode LIKE ?)"
        ll = f"%{locality.lower()}%"
        params.extend([ll, ll, f"%{locality}%"])
    if availability:
        sql += " AND w.availability = ?"
        params.append(availability)
    if max_wage_raw:
        try:
            sql += " AND w.daily_wage_expectation <= ?"
            params.append(int(max_wage_raw))
        except ValueError:
            pass

    sql += " ORDER BY w.experience_years DESC, w.id DESC"
    workers = db.execute(sql, params).fetchall()

    return render_template(
        "employer/search_workers.html",
        workers=workers,
        skills_list=SKILLS_LIST,
        availability_options=AVAILABILITY_OPTIONS,
        filters={
            "skill": skill,
            "city": city,
            "locality": locality,
            "availability": availability,
            "max_wage": max_wage_raw,
        },
    )


@employer_bp.route("/workers/<int:worker_id>")
@role_required("employer")
def worker_profile(worker_id):
    db = get_db()
    employer, _ = get_current_user()

    worker = db.execute("SELECT * FROM workers WHERE id = ?", (worker_id,)).fetchone()
    if not worker:
        flash("Worker profile not found.", "warning")
        return redirect(url_for("employer.search_workers"))

    completed_jobs = db.execute(
        """SELECT j.title, j.location, j.job_date, e.company_name
           FROM applications a
           JOIN jobs j ON a.job_id = j.id
           JOIN employers e ON j.employer_id = e.id
           WHERE a.worker_id = ? AND a.status = 'Accepted' AND j.status = 'completed'
           ORDER BY j.job_date DESC""",
        (worker_id,),
    ).fetchall()

    reviews = db.execute(
        """SELECT r.*, e.company_name, j.title AS job_title
           FROM reviews r
           JOIN employers e ON r.reviewer_id = e.id
           JOIN jobs j ON r.job_id = j.id
           WHERE r.reviewee_role = 'worker' AND r.reviewee_id = ?
           ORDER BY r.created_at DESC""",
        (worker_id,),
    ).fetchall()

    active_jobs = db.execute(
        "SELECT id, title FROM jobs WHERE employer_id = ? AND status = 'active'",
        (employer["id"],),
    ).fetchall()

    contact_history = db.execute(
        """SELECT * FROM worker_contacts
           WHERE employer_id = ? AND worker_id = ?
           ORDER BY created_at DESC LIMIT 5""",
        (employer["id"], worker_id),
    ).fetchall()

    return render_template(
        "employer/worker_profile.html",
        worker=worker,
        completed_jobs=completed_jobs,
        reviews=reviews,
        active_jobs=active_jobs,
        contact_history=contact_history,
    )


@employer_bp.route("/workers/<int:worker_id>/contact", methods=["POST"])
@role_required("employer")
def contact_worker(worker_id):
    db = get_db()
    employer, _ = get_current_user()

    worker = db.execute("SELECT * FROM workers WHERE id = ?", (worker_id,)).fetchone()
    if not worker:
        flash("Worker not found.", "danger")
        return redirect(url_for("employer.search_workers"))

    message = (request.form.get("message") or "").strip()
    contact_method = (request.form.get("contact_method") or "In-App Message").strip()
    job_id_raw = (request.form.get("job_id") or "").strip()
    job_id = int(job_id_raw) if job_id_raw.isdigit() else None

    if not message:
        flash("Please enter a message to send to the worker.", "danger")
        return redirect(url_for("employer.worker_profile", worker_id=worker_id))

    db.execute(
        """INSERT INTO worker_contacts (employer_id, worker_id, job_id, contact_method, message)
           VALUES (?, ?, ?, ?, ?)""",
        (employer["id"], worker_id, job_id, contact_method, message),
    )
    emp_label = employer["company_name"] or employer["name"]
    db.execute(
        """INSERT INTO notifications (user_role, user_id, title, message, link)
           VALUES ('worker', ?, ?, ?, ?)""",
        (
            worker_id,
            f"Message from {emp_label}",
            f"{message} (Call: {employer['phone']})",
            f"/jobs/{job_id}" if job_id else "/worker/notifications",
        ),
    )
    db.commit()
    flash(f"Message sent to {worker['name']}!", "success")
    return redirect(url_for("employer.worker_profile", worker_id=worker_id))


@employer_bp.route("/attendance-wages", methods=["GET", "POST"])
@role_required("employer")
def attendance_wages():
    db = get_db()
    employer, _ = get_current_user()

    employer_jobs = db.execute(
        "SELECT * FROM jobs WHERE employer_id = ? AND status != 'removed' ORDER BY created_at DESC",
        (employer["id"],),
    ).fetchall()

    selected_job_id = request.values.get("job_id")
    if not selected_job_id and employer_jobs:
        selected_job_id = str(employer_jobs[0]["id"])

    if request.method == "POST":
        action = request.form.get("action")
        try:
            job_id = int(request.form.get("job_id") or 0)
            worker_id = int(request.form.get("worker_id") or 0)
        except ValueError:
            flash("Invalid job or worker selection.", "danger")
            return redirect(url_for("employer.attendance_wages"))

        job = db.execute("SELECT * FROM jobs WHERE id = ? AND employer_id = ?", (job_id, employer["id"])).fetchone()
        if not job:
            flash("Access denied for this job.", "danger")
            return redirect(url_for("employer.attendance_wages"))

        if action == "record_attendance":
            work_date = (request.form.get("work_date") or date.today().isoformat()).strip()
            att_status = (request.form.get("status") or "Present").strip()
            if att_status not in ("Present", "Half-Day", "Absent"):
                att_status = "Present"
            try:
                hours_worked = float(request.form.get("hours_worked") or (8.0 if att_status == "Present" else 4.0 if att_status == "Half-Day" else 0.0))
            except ValueError:
                hours_worked = 8.0
            notes = (request.form.get("notes") or "").strip()

            db.execute(
                """INSERT INTO attendance (job_id, worker_id, employer_id, work_date, status, hours_worked, notes)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(job_id, worker_id, work_date) DO UPDATE SET
                   status = excluded.status, hours_worked = excluded.hours_worked, notes = excluded.notes, recorded_at = CURRENT_TIMESTAMP""",
                (job_id, worker_id, employer["id"], work_date, att_status, hours_worked, notes),
            )

            # Recompute days_worked from attendance table
            att_rows = db.execute(
                "SELECT status FROM attendance WHERE job_id = ? AND worker_id = ?",
                (job_id, worker_id),
            ).fetchall()
            days_worked = sum(1.0 if r["status"] == "Present" else 0.5 if r["status"] == "Half-Day" else 0.0 for r in att_rows)

            wage_row = db.execute(
                "SELECT * FROM wage_records WHERE job_id = ? AND worker_id = ?",
                (job_id, worker_id),
            ).fetchone()
            agreed_wage = wage_row["agreed_daily_wage"] if wage_row else job["daily_wage"]
            amount_paid = wage_row["amount_paid"] if wage_row else 0.0
            total_earned = round(days_worked * agreed_wage, 2)
            pending_amount = round(max(0.0, total_earned - amount_paid), 2)
            p_status = "Paid" if total_earned > 0 and pending_amount == 0 else ("Partially Paid" if amount_paid > 0 else "Pending")

            if wage_row:
                db.execute(
                    """UPDATE wage_records SET
                        days_worked = ?, total_earned = ?, pending_amount = ?,
                        payment_status = ?, last_updated = CURRENT_TIMESTAMP
                       WHERE id = ?""",
                    (days_worked, total_earned, pending_amount, p_status, wage_row["id"]),
                )
            else:
                db.execute(
                    """INSERT INTO wage_records (
                        job_id, worker_id, employer_id, agreed_daily_wage,
                        days_worked, total_earned, amount_paid, pending_amount, payment_status
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)""",
                    (job_id, worker_id, employer["id"], agreed_wage, days_worked, total_earned, pending_amount, p_status),
                )
            db.commit()
            flash(f"Attendance recorded for {work_date} ({att_status}). Wage record updated.", "success")
            return redirect(url_for("employer.attendance_wages", job_id=job_id))

        elif action == "update_wage":
            try:
                agreed_wage = max(100, int(request.form.get("agreed_daily_wage") or job["daily_wage"]))
                amount_paid = max(0.0, float(request.form.get("amount_paid") or 0))
            except ValueError:
                flash("Please enter valid numeric wage and paid amounts.", "danger")
                return redirect(url_for("employer.attendance_wages", job_id=job_id))
            payment_note = (request.form.get("payment_note") or "").strip()

            wage_row = db.execute(
                "SELECT * FROM wage_records WHERE job_id = ? AND worker_id = ?",
                (job_id, worker_id),
            ).fetchone()
            days_worked = wage_row["days_worked"] if wage_row else 0.0
            total_earned = round(days_worked * agreed_wage, 2)
            pending_amount = round(max(0.0, total_earned - amount_paid), 2)
            p_status = "Paid" if total_earned > 0 and pending_amount == 0 else ("Partially Paid" if amount_paid > 0 else "Pending")

            if wage_row:
                db.execute(
                    """UPDATE wage_records SET
                        agreed_daily_wage = ?, total_earned = ?, amount_paid = ?,
                        pending_amount = ?, payment_status = ?, payment_note = ?,
                        last_updated = CURRENT_TIMESTAMP
                       WHERE id = ?""",
                    (agreed_wage, total_earned, amount_paid, pending_amount, p_status, payment_note, wage_row["id"]),
                )
            else:
                db.execute(
                    """INSERT INTO wage_records (
                        job_id, worker_id, employer_id, agreed_daily_wage,
                        days_worked, total_earned, amount_paid, pending_amount, payment_status, payment_note
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (job_id, worker_id, employer["id"], agreed_wage, days_worked, total_earned, amount_paid, pending_amount, p_status, payment_note),
                )
            db.commit()
            flash("Wage & payment record updated.", "success")
            return redirect(url_for("employer.attendance_wages", job_id=job_id))

    assigned_workers = []
    attendance_logs = []
    selected_job = None
    if selected_job_id and selected_job_id.isdigit():
        selected_job = db.execute(
            "SELECT * FROM jobs WHERE id = ? AND employer_id = ?",
            (int(selected_job_id), employer["id"]),
        ).fetchone()
        if selected_job:
            assigned_workers = db.execute(
                """SELECT a.worker_id, w.name, w.phone, w.skills,
                          COALESCE(wr.agreed_daily_wage, j.daily_wage) AS agreed_daily_wage,
                          COALESCE(wr.days_worked, 0) AS days_worked,
                          COALESCE(wr.total_earned, 0) AS total_earned,
                          COALESCE(wr.amount_paid, 0) AS amount_paid,
                          COALESCE(wr.pending_amount, 0) AS pending_amount,
                          COALESCE(wr.payment_status, 'Pending') AS payment_status,
                          COALESCE(wr.payment_note, '') AS payment_note
                   FROM applications a
                   JOIN workers w ON a.worker_id = w.id
                   JOIN jobs j ON a.job_id = j.id
                   LEFT JOIN wage_records wr ON wr.job_id = a.job_id AND wr.worker_id = a.worker_id
                   WHERE a.job_id = ? AND a.status = 'Accepted'""",
                (selected_job["id"],),
            ).fetchall()

            attendance_logs = db.execute(
                """SELECT att.*, w.name AS worker_name
                   FROM attendance att
                   JOIN workers w ON att.worker_id = w.id
                   WHERE att.job_id = ?
                   ORDER BY att.work_date DESC, att.id DESC""",
                (selected_job["id"],),
            ).fetchall()

    return render_template(
        "employer/attendance_wages.html",
        employer_jobs=employer_jobs,
        selected_job=selected_job,
        assigned_workers=assigned_workers,
        attendance_logs=attendance_logs,
        today=date.today().isoformat(),
    )
