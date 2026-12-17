from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import get_db
from services.auth import role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    db = get_db()

    stats = {
        "total_workers": db.execute("SELECT COUNT(*) FROM workers").fetchone()[0],
        "active_workers": db.execute("SELECT COUNT(*) FROM workers WHERE is_active = 1").fetchone()[0],
        "total_employers": db.execute("SELECT COUNT(*) FROM employers").fetchone()[0],
        "verified_employers": db.execute("SELECT COUNT(*) FROM employers WHERE verification_status = 'verified'").fetchone()[0],
        "pending_verifications": db.execute("SELECT COUNT(*) FROM employers WHERE verification_status = 'pending'").fetchone()[0],
        "active_jobs": db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'active'").fetchone()[0],
        "completed_jobs": db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'completed'").fetchone()[0],
        "removed_jobs": db.execute("SELECT COUNT(*) FROM jobs WHERE status = 'removed'").fetchone()[0],
        "total_applications": db.execute("SELECT COUNT(*) FROM applications").fetchone()[0],
        "accepted_applications": db.execute("SELECT COUNT(*) FROM applications WHERE status = 'Accepted'").fetchone()[0],
        "open_reports": db.execute("SELECT COUNT(*) FROM reports WHERE status = 'Open'").fetchone()[0],
        "contact_messages": db.execute("SELECT COUNT(*) FROM contact_messages").fetchone()[0],
    }

    pending_employers = db.execute(
        "SELECT * FROM employers WHERE verification_status = 'pending' ORDER BY verification_requested_at DESC, id DESC"
    ).fetchall()

    open_reports = db.execute(
        "SELECT * FROM reports WHERE status = 'Open' ORDER BY created_at DESC LIMIT 10"
    ).fetchall()

    contact_messages = db.execute(
        "SELECT * FROM contact_messages ORDER BY created_at DESC LIMIT 10"
    ).fetchall()

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        pending_employers=pending_employers,
        open_reports=open_reports,
        contact_messages=contact_messages,
    )


@admin_bp.route("/workers")
@role_required("admin")
def workers():
    db = get_db()
    q = (request.args.get("q") or "").strip()
    sql = "SELECT * FROM workers"
    params = []
    if q:
        sql += " WHERE LOWER(name) LIKE ? OR phone LIKE ? OR LOWER(skills) LIKE ? OR LOWER(locality) LIKE ?"
        lq = f"%{q.lower()}%"
        params.extend([lq, f"%{q}%", lq, lq])
    sql += " ORDER BY created_at DESC"
    rows = db.execute(sql, params).fetchall()
    return render_template("admin/workers.html", workers=rows, q=q)


@admin_bp.route("/workers/<int:worker_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_worker(worker_id):
    db = get_db()
    worker = db.execute("SELECT * FROM workers WHERE id = ?", (worker_id,)).fetchone()
    if worker:
        new_state = 0 if worker["is_active"] else 1
        db.execute("UPDATE workers SET is_active = ? WHERE id = ?", (new_state, worker_id))
        db.commit()
        flash(f"Worker '{worker['name']}' status updated.", "success")
    return redirect(url_for("admin.workers"))


@admin_bp.route("/employers")
@role_required("admin")
def employers():
    db = get_db()
    status_filter = (request.args.get("verification") or "").strip()
    sql = "SELECT * FROM employers"
    params = []
    if status_filter:
        sql += " WHERE verification_status = ?"
        params.append(status_filter)
    sql += " ORDER BY CASE verification_status WHEN 'pending' THEN 0 ELSE 1 END, created_at DESC"
    rows = db.execute(sql, params).fetchall()
    return render_template("admin/employers.html", employers=rows, status_filter=status_filter)


@admin_bp.route("/employers/<int:employer_id>/verify", methods=["POST"])
@role_required("admin")
def verify_employer(employer_id):
    db = get_db()
    decision = (request.form.get("decision") or "").strip()
    if decision not in ("verified", "rejected", "pending", "unverified"):
        flash("Invalid verification decision.", "danger")
        return redirect(url_for("admin.employers"))

    employer = db.execute("SELECT * FROM employers WHERE id = ?", (employer_id,)).fetchone()
    if not employer:
        flash("Employer not found.", "warning")
        return redirect(url_for("admin.employers"))

    db.execute(
        "UPDATE employers SET verification_status = ? WHERE id = ?",
        (decision, employer_id),
    )
    db.execute(
        """INSERT INTO notifications (user_role, user_id, title, message, link)
           VALUES ('employer', ?, ?, ?, ?)""",
        (
            employer_id,
            f"Verification Status Updated: {decision.title()}",
            f"An administrator set your employer verification status to '{decision}'.",
            "/employer/profile",
        ),
    )
    db.commit()
    flash(f"Employer '{employer['company_name'] or employer['name']}' marked as {decision}.", "success")
    return redirect(request.referrer or url_for("admin.employers"))


@admin_bp.route("/jobs")
@role_required("admin")
def jobs():
    db = get_db()
    status_filter = (request.args.get("status") or "").strip()
    sql = """SELECT j.*, e.company_name, e.name AS employer_name, e.verification_status,
                    (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id) AS app_count
             FROM jobs j
             JOIN employers e ON j.employer_id = e.id"""
    params = []
    if status_filter:
        sql += " WHERE j.status = ?"
        params.append(status_filter)
    sql += " ORDER BY j.created_at DESC"
    rows = db.execute(sql, params).fetchall()
    return render_template("admin/jobs.html", jobs=rows, status_filter=status_filter)


@admin_bp.route("/jobs/<int:job_id>/status", methods=["POST"])
@role_required("admin")
def update_job_status(job_id):
    db = get_db()
    new_status = (request.form.get("status") or "").strip()
    if new_status not in ("active", "completed", "closed", "removed"):
        flash("Invalid job status.", "danger")
        return redirect(url_for("admin.jobs"))

    job = db.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if job:
        db.execute("UPDATE jobs SET status = ? WHERE id = ?", (new_status, job_id))
        if new_status == "removed":
            db.execute(
                """INSERT INTO notifications (user_role, user_id, title, message, link)
                   VALUES ('employer', ?, ?, ?, ?)""",
                (
                    job["employer_id"],
                    f"Job Listing Removed: {job['title']}",
                    "An administrator removed this job listing due to policy or report review.",
                    "/employer/dashboard",
                ),
            )
        db.commit()
        flash(f"Job '{job['title']}' status changed to {new_status}.", "success")
    return redirect(request.referrer or url_for("admin.jobs"))


@admin_bp.route("/applications")
@role_required("admin")
def applications():
    db = get_db()
    rows = db.execute(
        """SELECT a.*, j.title AS job_title, j.location AS job_location, j.daily_wage,
                  w.name AS worker_name, w.phone AS worker_phone,
                  e.company_name, e.name AS employer_name
           FROM applications a
           JOIN jobs j ON a.job_id = j.id
           JOIN workers w ON a.worker_id = w.id
           JOIN employers e ON j.employer_id = e.id
           ORDER BY a.applied_at DESC"""
    ).fetchall()
    return render_template("admin/applications.html", applications=rows)


@admin_bp.route("/reports")
@role_required("admin")
def reports():
    db = get_db()
    status_filter = (request.args.get("status") or "").strip()
    sql = "SELECT * FROM reports"
    params = []
    if status_filter:
        sql += " WHERE status = ?"
        params.append(status_filter)
    sql += " ORDER BY CASE status WHEN 'Open' THEN 0 ELSE 1 END, created_at DESC"
    rows = db.execute(sql, params).fetchall()
    return render_template("admin/reports.html", reports=rows, status_filter=status_filter)


@admin_bp.route("/reports/<int:report_id>/update", methods=["POST"])
@role_required("admin")
def update_report(report_id):
    db = get_db()
    new_status = (request.form.get("status") or "Reviewed").strip()
    admin_note = (request.form.get("admin_note") or "").strip()
    remove_target_job = request.form.get("remove_target_job") == "1"

    if new_status not in ("Open", "Reviewed", "Resolved", "Dismissed"):
        new_status = "Reviewed"

    report = db.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
    if not report:
        flash("Report not found.", "warning")
        return redirect(url_for("admin.reports"))

    db.execute(
        "UPDATE reports SET status = ?, admin_note = ? WHERE id = ?",
        (new_status, admin_note, report_id),
    )

    if remove_target_job and report["target_type"] == "job" and report["target_id"]:
        db.execute("UPDATE jobs SET status = 'removed' WHERE id = ?", (report["target_id"],))
        flash("Reported job listing has been removed.", "info")

    db.commit()
    flash(f"Report #{report_id} updated to '{new_status}'.", "success")
    return redirect(request.referrer or url_for("admin.reports"))
