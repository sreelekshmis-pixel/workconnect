import sqlite3
from datetime import date, timedelta
from flask import current_app, g
from werkzeug.security import generate_password_hash
from config import DATABASE_PATH, lookup_location_coords


def get_db(db_path=None):
    """Get a SQLite connection for the current request or explicit path."""
    if db_path is not None:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    if "db" not in g:
        path = current_app.config.get("DATABASE_PATH", DATABASE_PATH)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(e=None):
    """Close the per-request database connection."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    email TEXT,
    password_hash TEXT NOT NULL,
    location TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'Bengaluru',
    locality TEXT NOT NULL DEFAULT '',
    pincode TEXT DEFAULT '',
    latitude REAL,
    longitude REAL,
    skills TEXT NOT NULL DEFAULT '',
    experience_years INTEGER NOT NULL DEFAULT 0,
    experience_summary TEXT DEFAULT '',
    daily_wage_expectation INTEGER NOT NULL DEFAULT 600,
    availability TEXT NOT NULL DEFAULT 'Immediate (Today)',
    bio TEXT DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS employers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE,
    email TEXT,
    password_hash TEXT NOT NULL,
    company_name TEXT NOT NULL DEFAULT '',
    business_type TEXT NOT NULL DEFAULT 'Contractor',
    company_details TEXT DEFAULT '',
    location TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'Bengaluru',
    locality TEXT NOT NULL DEFAULT '',
    pincode TEXT DEFAULT '',
    latitude REAL,
    longitude REAL,
    verification_status TEXT NOT NULL DEFAULT 'unverified',
    verification_doc_note TEXT DEFAULT '',
    verification_requested_at TIMESTAMP,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employer_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'Other daily-wage jobs',
    description TEXT NOT NULL,
    required_skills TEXT NOT NULL,
    workers_required INTEGER NOT NULL DEFAULT 1,
    location TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'Bengaluru',
    locality TEXT NOT NULL DEFAULT '',
    pincode TEXT DEFAULT '',
    latitude REAL,
    longitude REAL,
    daily_wage INTEGER NOT NULL,
    working_hours TEXT NOT NULL DEFAULT '9:00 AM - 6:00 PM (8 hrs)',
    job_date TEXT NOT NULL,
    duration_days INTEGER NOT NULL DEFAULT 1,
    min_experience_years INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employer_id) REFERENCES employers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    worker_id INTEGER NOT NULL,
    cover_note TEXT DEFAULT '',
    match_score INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'Pending',
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id, worker_id),
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    worker_id INTEGER NOT NULL,
    employer_id INTEGER NOT NULL,
    work_date TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Present',
    hours_worked REAL NOT NULL DEFAULT 8.0,
    notes TEXT DEFAULT '',
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id, worker_id, work_date),
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
    FOREIGN KEY (employer_id) REFERENCES employers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS wage_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    worker_id INTEGER NOT NULL,
    employer_id INTEGER NOT NULL,
    agreed_daily_wage INTEGER NOT NULL,
    days_worked REAL NOT NULL DEFAULT 0,
    total_earned REAL NOT NULL DEFAULT 0,
    amount_paid REAL NOT NULL DEFAULT 0,
    pending_amount REAL NOT NULL DEFAULT 0,
    payment_status TEXT NOT NULL DEFAULT 'Pending',
    payment_note TEXT DEFAULT '',
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id, worker_id),
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
    FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
    FOREIGN KEY (employer_id) REFERENCES employers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    reviewer_role TEXT NOT NULL,
    reviewer_id INTEGER NOT NULL,
    reviewee_role TEXT NOT NULL,
    reviewee_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
    comment TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id, reviewer_role, reviewer_id, reviewee_role, reviewee_id),
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_role TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    link TEXT DEFAULT '',
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_role TEXT NOT NULL,
    reporter_id INTEGER DEFAULT 0,
    reporter_name TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id INTEGER DEFAULT 0,
    reason TEXT NOT NULL,
    details TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open',
    admin_note TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS admin_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    email TEXT DEFAULT '',
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS favourites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER NOT NULL,
    job_id INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(worker_id, job_id),
    FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
    FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS contact_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT DEFAULT '',
    email TEXT DEFAULT '',
    subject TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS worker_contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employer_id INTEGER NOT NULL,
    worker_id INTEGER NOT NULL,
    job_id INTEGER,
    contact_method TEXT NOT NULL DEFAULT 'In-App Message',
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employer_id) REFERENCES employers(id) ON DELETE CASCADE,
    FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE
);
"""


def init_db(db_path=None, seed=True):
    """Initialize all database tables and populate realistic demo data if empty."""
    conn = get_db(db_path or DATABASE_PATH)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
        if seed:
            seed_sample_data(conn)
    finally:
        conn.close()


def seed_sample_data(conn):
    """Insert realistic sample data for demonstration if the database is unseeded."""
    existing_admin = conn.execute("SELECT COUNT(*) FROM admin_accounts").fetchone()[0]
    if existing_admin > 0:
        return

    today = date.today()
    tomorrow = (today + timedelta(days=1)).isoformat()
    in_two_days = (today + timedelta(days=2)).isoformat()
    in_three_days = (today + timedelta(days=3)).isoformat()
    past_start = (today - timedelta(days=6)).isoformat()

    # 1. Admin Account
    conn.execute(
        """INSERT INTO admin_accounts (username, name, email, password_hash)
           VALUES (?, ?, ?, ?)""",
        ("admin", "WorkConnect Administrator", "admin@workconnect.in", generate_password_hash("admin123")),
    )

    # 2. Sample Workers
    workers_seed = [
        (
            "Ramesh Kumar", "9876543210", "ramesh.k@example.com", "worker123",
            "Dasarahalli, Bengaluru", "Bengaluru", "Dasarahalli", "560057",
            "Painter, Plumber", 5,
            "Interior/exterior house painting, waterproofing, and residential pipe & tap fitting.",
            850, "Tomorrow",
            "Hardworking and punctual painter & plumber with 5 years of residential site experience in North Bengaluru."
        ),
        (
            "Suresh Gowda", "9876543211", "suresh.g@example.com", "worker123",
            "Jalahalli, Bengaluru", "Bengaluru", "Jalahalli", "560013",
            "Mason, Construction helper", 7,
            "Brickwork, plastering, concrete mixing, and foundation work.",
            950, "Immediate (Today)",
            "Experienced mason leading small residential construction teams safely and on schedule."
        ),
        (
            "Lakshmi Devi", "9876543212", "", "worker123",
            "Peenya, Bengaluru", "Bengaluru", "Peenya", "560058",
            "Cleaning worker, Construction helper", 3,
            "Post-construction site cleaning, warehouse housekeeping, and helper duties.",
            650, "Immediate (Today)",
            "Reliable worker available for daily housekeeping, factory cleaning, and site support."
        ),
        (
            "Imran Pasha", "9876543213", "imran.elec@example.com", "worker123",
            "Yeshwanthpur, Bengaluru", "Bengaluru", "Yeshwanthpur", "560022",
            "Electrician, Welder", 6,
            "House wiring, MCB panel setup, inverter fitting, and gate arc welding.",
            1000, "Tomorrow",
            "Certified ITI electrician & fabricator serving Yeshwanthpur, Peenya, and Rajajinagar."
        ),
        (
            "Manjunath Naik", "9876543214", "manju.carpenter@example.com", "worker123",
            "Rajajinagar, Bengaluru", "Bengaluru", "Rajajinagar", "560010",
            "Carpenter, Painter", 8,
            "Door/window frames, modular kitchen assembly, plywood wardrobes, and wood polishing.",
            1100, "Within 3 Days",
            "Precision carpenter with own toolkit, specializing in home interiors and repairs."
        ),
    ]

    worker_ids = []
    for w in workers_seed:
        lat, lng, city, locality, pin = lookup_location_coords(w[5], w[6], w[7])
        cur = conn.execute(
            """INSERT INTO workers (
                name, phone, email, password_hash, location, city, locality, pincode,
                latitude, longitude, skills, experience_years, experience_summary,
                daily_wage_expectation, availability, bio
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                w[0], w[1], w[2], generate_password_hash(w[3]), w[4], city, locality, pin,
                lat, lng, w[8], w[9], w[10], w[11], w[12], w[13]
            ),
        )
        worker_ids.append(cur.lastrowid)

    # 3. Sample Employers
    employers_seed = [
        (
            "Kiran Rao", "9988776655", "kiran@srisaibuilders.in", "employer123",
            "Sri Sai Builders & Renovations", "Civil Contractor",
            "Trusted residential renovation, painting, and masonry contractor operating across North Bengaluru since 2016.",
            "Jalahalli, Bengaluru", "Bengaluru", "Jalahalli", "560013",
            "verified", "GSTIN & Labour License verified (KA-BLR-2016-8841)"
        ),
        (
            "Anitha Shetty", "9988776656", "anitha@peenyafacilities.in", "employer123",
            "Peenya Industrial Facility Services", "Facility & Maintenance Contractor",
            "Industrial electrical maintenance, welding, and commercial housekeeping services.",
            "Peenya, Bengaluru", "Bengaluru", "Peenya", "560058",
            "verified", "MSME Udyam Registration & Shop Establishment Certificate verified"
        ),
        (
            "Prakash Verma", "9988776657", "prakash@greenhomeinteriors.in", "employer123",
            "GreenHome Interior Works", "Interior Contractor",
            "Home carpentry, modular fittings, and painting services across West Bengaluru.",
            "Malleswaram, Bengaluru", "Bengaluru", "Malleswaram", "560003",
            "pending", "Submitted Aadhaar + Shop Act license for review"
        ),
    ]

    employer_ids = []
    for emp in employers_seed:
        lat, lng, city, locality, pin = lookup_location_coords(emp[8], emp[9], emp[10])
        cur = conn.execute(
            """INSERT INTO employers (
                name, phone, email, password_hash, company_name, business_type, company_details,
                location, city, locality, pincode, latitude, longitude,
                verification_status, verification_doc_note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                emp[0], emp[1], emp[2], generate_password_hash(emp[3]),
                emp[4], emp[5], emp[6], emp[7], city, locality, pin,
                lat, lng, emp[11], emp[12]
            ),
        )
        employer_ids.append(cur.lastrowid)

    # 4. Sample Jobs
    jobs_seed = [
        # Job 1: Matches the exact prompt example!
        (
            employer_ids[0], "House Painting", "Painter",
            "Need skilled house painters for 2BHK apartment interior walls and ceiling emulsion painting. Paint & rollers provided on site.",
            "Painter", 2, "Jalahalli, Bengaluru", "Bengaluru", "Jalahalli", "560013",
            900, "9:00 AM - 5:30 PM (8 hrs)", tomorrow, 4, 2, "active"
        ),
        # Job 2: Plumbing near Dasarahalli
        (
            employer_ids[0], "Bathroom & Kitchen Plumbing Repair", "Plumber",
            "Replace leaking PVC joints, install 3 mixer taps, and test water tank outlet line at a residential duplex.",
            "Plumber", 1, "Dasarahalli, Bengaluru", "Bengaluru", "Dasarahalli", "560057",
            850, "9:30 AM - 5:30 PM (8 hrs)", tomorrow, 2, 2, "active"
        ),
        # Job 3: Masonry in Yeshwanthpur
        (
            employer_ids[0], "Compound Wall Brick Masonry", "Mason",
            "Construct 40ft compound brick wall with cement plastering. Helper support already arranged.",
            "Mason, Construction helper", 3, "Yeshwanthpur, Bengaluru", "Bengaluru", "Yeshwanthpur", "560022",
            1000, "8:30 AM - 5:30 PM (8.5 hrs)", today.isoformat(), 6, 3, "active"
        ),
        # Job 4: Electrician in Peenya
        (
            employer_ids[1], "Workshop Three-Phase Wiring & Lighting", "Electrician",
            "Install LED bay lights, distribution board MCBs, and conduit wiring in a small machine shop.",
            "Electrician", 2, "Peenya, Bengaluru", "Bengaluru", "Peenya", "560058",
            1050, "9:00 AM - 6:00 PM (8 hrs)", tomorrow, 3, 2, "active"
        ),
        # Job 5: Cleaning in Peenya
        (
            employer_ids[1], "Post-Renovation Office Deep Cleaning", "Cleaning worker",
            "Floor scrubbing, window cleaning, and debris clearing for a 2,500 sq ft commercial office.",
            "Cleaning worker, Construction helper", 4, "Peenya, Bengaluru", "Bengaluru", "Peenya", "560058",
            700, "8:00 AM - 4:30 PM (8 hrs)", today.isoformat(), 2, 0, "active"
        ),
        # Job 6: Carpentry in Malleswaram
        (
            employer_ids[2], "Bedroom Wardrobe & Door Alignment", "Carpenter",
            "Install sliding wardrobe channels, fix 4 wooden door hinges, and apply melamine polish.",
            "Carpenter, Painter", 2, "Malleswaram, Bengaluru", "Bengaluru", "Malleswaram", "560003",
            1100, "9:30 AM - 6:00 PM (8 hrs)", in_three_days, 5, 3, "active"
        ),
        # Job 7: Completed job for realistic history, attendance, wages & reviews
        (
            employer_ids[0], "Exterior Wall Waterproofing & Primer", "Painter",
            "Completed residential exterior primer and weather-coat painting project in Jalahalli East.",
            "Painter", 2, "Jalahalli, Bengaluru", "Bengaluru", "Jalahalli", "560013",
            850, "9:00 AM - 5:30 PM (8 hrs)", past_start, 4, 2, "completed"
        ),
        # Job 8: Welder in Hebbal
        (
            employer_ids[1], "Steel Staircase Railing Welding", "Welder",
            "Fabricate and arc-weld MS steel safety railings on two residential floors.",
            "Welder", 2, "Hebbal, Bengaluru", "Bengaluru", "Hebbal", "560024",
            1050, "9:00 AM - 6:00 PM (8 hrs)", in_two_days, 3, 2, "active"
        ),
    ]

    job_ids = []
    for j in jobs_seed:
        lat, lng, city, locality, pin = lookup_location_coords(j[7], j[8], j[9])
        cur = conn.execute(
            """INSERT INTO jobs (
                employer_id, title, category, description, required_skills, workers_required,
                location, city, locality, pincode, latitude, longitude,
                daily_wage, working_hours, job_date, duration_days, min_experience_years, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                j[0], j[1], j[2], j[3], j[4], j[5], j[6], city, locality, pin,
                lat, lng, j[10], j[11], j[12], j[13], j[14], j[15]
            ),
        )
        job_ids.append(cur.lastrowid)

    # 5. Applications (Completed + Active)
    # Ramesh (worker_ids[0]) completed Job 7
    conn.execute(
        """INSERT INTO applications (job_id, worker_id, cover_note, match_score, status)
           VALUES (?, ?, ?, ?, ?)""",
        (job_ids[6], worker_ids[0], "I have 5 years of exterior painting & waterproofing experience.", 95, "Accepted"),
    )
    # Ramesh applied to Job 2 (Plumbing in Dasarahalli) -> Pending
    conn.execute(
        """INSERT INTO applications (job_id, worker_id, cover_note, match_score, status)
           VALUES (?, ?, ?, ?, ?)""",
        (job_ids[1], worker_ids[0], "Available tomorrow morning and located right in Dasarahalli.", 96, "Pending"),
    )
    # Suresh (worker_ids[1]) accepted on Job 3 (Compound Wall Brick Masonry)
    conn.execute(
        """INSERT INTO applications (job_id, worker_id, cover_note, match_score, status)
           VALUES (?, ?, ?, ?, ?)""",
        (job_ids[2], worker_ids[1], "Can bring 2 helpers if needed and start today.", 92, "Accepted"),
    )
    # Lakshmi (worker_ids[2]) applied to Job 5 (Office Deep Cleaning) -> Pending
    conn.execute(
        """INSERT INTO applications (job_id, worker_id, cover_note, match_score, status)
           VALUES (?, ?, ?, ?, ?)""",
        (job_ids[4], worker_ids[2], "Available immediately in Peenya.", 98, "Pending"),
    )

    # 6. Attendance for Completed Job 7 (Ramesh Kumar, 4 days) & Active Job 3 (Suresh Gowda, 1 day)
    for d_offset in range(4):
        work_d = (today - timedelta(days=6 - d_offset)).isoformat()
        conn.execute(
            """INSERT INTO attendance (job_id, worker_id, employer_id, work_date, status, hours_worked, notes)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (job_ids[6], worker_ids[0], employer_ids[0], work_d, "Present", 8.0, "On time, neat primer coat"),
        )
    conn.execute(
        """INSERT INTO attendance (job_id, worker_id, employer_id, work_date, status, hours_worked, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (job_ids[2], worker_ids[1], employer_ids[0], today.isoformat(), "Present", 8.5, "Started foundation layout"),
    )

    # 7. Wage Records
    conn.execute(
        """INSERT INTO wage_records (
            job_id, worker_id, employer_id, agreed_daily_wage, days_worked,
            total_earned, amount_paid, pending_amount, payment_status, payment_note
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (job_ids[6], worker_ids[0], employer_ids[0], 850, 4.0, 3400.0, 2500.0, 900.0, "Partially Paid", "₹2,500 paid in cash on site; ₹900 balance scheduled"),
    )
    conn.execute(
        """INSERT INTO wage_records (
            job_id, worker_id, employer_id, agreed_daily_wage, days_worked,
            total_earned, amount_paid, pending_amount, payment_status, payment_note
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (job_ids[2], worker_ids[1], employer_ids[0], 1000, 1.0, 1000.0, 0.0, 1000.0, "Pending", "Day 1 completed, weekly settlement on Saturday"),
    )

    # 8. Mutual Reviews for Completed Job 7
    conn.execute(
        """INSERT INTO reviews (job_id, reviewer_role, reviewer_id, reviewee_role, reviewee_id, rating, comment)
           VALUES (?, 'employer', ?, 'worker', ?, 5, ?)""",
        (job_ids[6], employer_ids[0], worker_ids[0], "Ramesh arrived on time every day and finished the waterproofing neatly."),
    )
    conn.execute(
        """INSERT INTO reviews (job_id, reviewer_role, reviewer_id, reviewee_role, reviewee_id, rating, comment)
           VALUES (?, 'worker', ?, 'employer', ?, 5, ?)""",
        (job_ids[6], worker_ids[0], employer_ids[0], "Clear work instructions, safety gear provided, and fair daily wage."),
    )

    # 9. Notifications
    conn.execute(
        """INSERT INTO notifications (user_role, user_id, title, message, link)
           VALUES ('worker', ?, ?, ?, ?)""",
        (
            worker_ids[0],
            "New Matching Job: House Painting in Jalahalli",
            "Sri Sai Builders & Renovations posted 'House Painting' (₹900/day) near Dasarahalli.",
            f"/jobs/{job_ids[0]}",
        ),
    )
    conn.execute(
        """INSERT INTO notifications (user_role, user_id, title, message, link)
           VALUES ('employer', ?, ?, ?, ?)""",
        (
            employer_ids[0],
            "New Application Received",
            "Ramesh Kumar applied for 'Bathroom & Kitchen Plumbing Repair'.",
            f"/employer/jobs/{job_ids[1]}/applicants",
        ),
    )

    # 10. Sample Favourite & Sample Report
    conn.execute(
        "INSERT INTO favourites (worker_id, job_id) VALUES (?, ?)",
        (worker_ids[0], job_ids[0]),
    )
    conn.execute(
        """INSERT INTO reports (reporter_role, reporter_id, reporter_name, target_type, target_id, reason, details, status)
           VALUES ('worker', ?, 'Ramesh Kumar', 'job', ?, 'Unclear wage breakdown',
                   'Sample flagged listing for admin verification demo: please confirm overtime policy.', 'Open')""",
        (worker_ids[0], job_ids[5]),
    )

    conn.commit()
