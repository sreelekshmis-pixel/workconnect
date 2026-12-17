from flask import Blueprint, render_template, request, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db
from config import SKILLS_LIST, AVAILABILITY_OPTIONS, LOCALITY_DIRECTORY, lookup_location_coords
from services.auth import login_user_session, logout_user_session, validate_phone, get_current_user

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/worker/register", methods=["GET", "POST"])
def worker_register():
    user, role = get_current_user()
    if user and role == "worker":
        return redirect(url_for("worker.dashboard"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        phone_raw = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        city = (request.form.get("city") or "Bengaluru").strip()
        locality = (request.form.get("locality") or "").strip()
        pincode = (request.form.get("pincode") or "").strip()
        skills = [s.strip() for s in request.form.getlist("skills") if s.strip()]
        exp_raw = request.form.get("experience_years") or "0"
        wage_raw = request.form.get("daily_wage_expectation") or "700"
        availability = (request.form.get("availability") or "Immediate (Today)").strip()
        lat_raw = (request.form.get("latitude") or "").strip()
        lng_raw = (request.form.get("longitude") or "").strip()

        phone = validate_phone(phone_raw)
        errors = []
        if not name or len(name) < 2:
            errors.append("Please enter your full name.")
        if not phone:
            errors.append("Please enter a valid 10-digit mobile number.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if confirm_password and password != confirm_password:
            errors.append("Passwords do not match.")
        if not locality and not city:
            errors.append("Please specify your city or locality.")

        try:
            experience_years = max(0, min(60, int(exp_raw)))
        except ValueError:
            experience_years = 0
        try:
            daily_wage = max(100, min(10000, int(wage_raw)))
        except ValueError:
            daily_wage = 700

        db = get_db()
        if phone and db.execute("SELECT id FROM workers WHERE phone = ?", (phone,)).fetchone():
            errors.append("A worker account with this phone number already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "auth/worker_register.html",
                skills_list=SKILLS_LIST,
                availability_options=AVAILABILITY_OPTIONS,
                localities=LOCALITY_DIRECTORY,
                form_data=request.form,
                selected_skills=skills,
            )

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

        cur = db.execute(
            """INSERT INTO workers (
                name, phone, email, password_hash, location, city, locality, pincode,
                latitude, longitude, skills, experience_years, daily_wage_expectation, availability
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                name, phone, email, generate_password_hash(password), location_display,
                final_city, final_loc, final_pin, lat, lng,
                ", ".join(skills) if skills else "Other daily-wage jobs",
                experience_years, daily_wage, availability,
            ),
        )
        db.commit()
        login_user_session("worker", cur.lastrowid, name)
        flash("Welcome to WorkConnect! Your worker profile is ready.", "success")
        return redirect(url_for("worker.dashboard"))

    return render_template(
        "auth/worker_register.html",
        skills_list=SKILLS_LIST,
        availability_options=AVAILABILITY_OPTIONS,
        localities=LOCALITY_DIRECTORY,
        form_data={},
        selected_skills=[],
    )


@auth_bp.route("/worker/login", methods=["GET", "POST"])
def worker_login():
    user, role = get_current_user()
    if user and role == "worker":
        return redirect(url_for("worker.dashboard"))

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""

        if not identifier or not password:
            flash("Please enter your phone number (or email) and password.", "danger")
            return render_template("auth/worker_login.html", identifier=identifier)

        db = get_db()
        phone = validate_phone(identifier)
        worker = db.execute(
            "SELECT * FROM workers WHERE phone = ? OR LOWER(email) = ?",
            (phone or identifier, identifier.lower()),
        ).fetchone()

        if not worker or not check_password_hash(worker["password_hash"], password):
            flash("Invalid phone/email or password.", "danger")
            return render_template("auth/worker_login.html", identifier=identifier)

        if not worker["is_active"]:
            flash("This worker account has been deactivated by an administrator.", "danger")
            return render_template("auth/worker_login.html", identifier=identifier)

        login_user_session("worker", worker["id"], worker["name"])
        flash(f"Welcome back, {worker['name']}!", "success")
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("worker.dashboard"))

    return render_template("auth/worker_login.html", identifier="")


@auth_bp.route("/employer/register", methods=["GET", "POST"])
def employer_register():
    user, role = get_current_user()
    if user and role == "employer":
        return redirect(url_for("employer.dashboard"))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        phone_raw = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        company_name = (request.form.get("company_name") or "").strip()
        business_type = (request.form.get("business_type") or "Contractor").strip()
        company_details = (request.form.get("company_details") or "").strip()
        city = (request.form.get("city") or "Bengaluru").strip()
        locality = (request.form.get("locality") or "").strip()
        pincode = (request.form.get("pincode") or "").strip()
        verification_doc_note = (request.form.get("verification_doc_note") or "").strip()

        phone = validate_phone(phone_raw)
        errors = []
        if not name or len(name) < 2:
            errors.append("Please enter your full name.")
        if not company_name:
            errors.append("Please enter your company or contractor name.")
        if not phone:
            errors.append("Please enter a valid 10-digit mobile number.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if confirm_password and password != confirm_password:
            errors.append("Passwords do not match.")
        if not locality and not city:
            errors.append("Please enter your city and locality.")

        db = get_db()
        if phone and db.execute("SELECT id FROM employers WHERE phone = ?", (phone,)).fetchone():
            errors.append("An employer account with this phone number already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "auth/employer_register.html",
                localities=LOCALITY_DIRECTORY,
                form_data=request.form,
            )

        lat, lng, matched_city, matched_loc, matched_pin = lookup_location_coords(city, locality, pincode)
        final_city = matched_city or city or "Bengaluru"
        final_loc = matched_loc or locality
        final_pin = matched_pin or pincode
        location_display = ", ".join(p for p in [final_loc, final_city] if p)

        ver_status = "pending" if verification_doc_note else "unverified"

        cur = db.execute(
            """INSERT INTO employers (
                name, phone, email, password_hash, company_name, business_type, company_details,
                location, city, locality, pincode, latitude, longitude,
                verification_status, verification_doc_note, verification_requested_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CASE WHEN ? = 'pending' THEN CURRENT_TIMESTAMP ELSE NULL END)""",
            (
                name, phone, email, generate_password_hash(password), company_name, business_type,
                company_details, location_display, final_city, final_loc, final_pin, lat, lng,
                ver_status, verification_doc_note, ver_status,
            ),
        )
        db.commit()
        login_user_session("employer", cur.lastrowid, company_name or name)
        flash("Employer account created! You can now post jobs and hire workers.", "success")
        return redirect(url_for("employer.dashboard"))

    return render_template("auth/employer_register.html", localities=LOCALITY_DIRECTORY, form_data={})


@auth_bp.route("/employer/login", methods=["GET", "POST"])
def employer_login():
    user, role = get_current_user()
    if user and role == "employer":
        return redirect(url_for("employer.dashboard"))

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""

        if not identifier or not password:
            flash("Please enter your phone number (or email) and password.", "danger")
            return render_template("auth/employer_login.html", identifier=identifier)

        db = get_db()
        phone = validate_phone(identifier)
        employer = db.execute(
            "SELECT * FROM employers WHERE phone = ? OR LOWER(email) = ?",
            (phone or identifier, identifier.lower()),
        ).fetchone()

        if not employer or not check_password_hash(employer["password_hash"], password):
            flash("Invalid phone/email or password.", "danger")
            return render_template("auth/employer_login.html", identifier=identifier)

        if not employer["is_active"]:
            flash("This employer account has been deactivated by an administrator.", "danger")
            return render_template("auth/employer_login.html", identifier=identifier)

        login_user_session("employer", employer["id"], employer["company_name"] or employer["name"])
        flash(f"Welcome back, {employer['name']}!", "success")
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("employer.dashboard"))

    return render_template("auth/employer_login.html", identifier="")


@auth_bp.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    user, role = get_current_user()
    if user and role == "admin":
        return redirect(url_for("admin.dashboard"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        if not username or not password:
            flash("Please enter username and password.", "danger")
            return render_template("auth/admin_login.html", username=username)

        db = get_db()
        admin = db.execute(
            "SELECT * FROM admin_accounts WHERE username = ?",
            (username,),
        ).fetchone()

        if not admin or not check_password_hash(admin["password_hash"], password):
            flash("Invalid admin credentials.", "danger")
            return render_template("auth/admin_login.html", username=username)

        login_user_session("admin", admin["id"], admin["name"])
        flash("Logged in as Administrator.", "success")
        return redirect(url_for("admin.dashboard"))

    return render_template("auth/admin_login.html", username="")


@auth_bp.route("/logout")
def logout():
    logout_user_session()
    flash("You have been logged out.", "info")
    return redirect(url_for("public.index"))
