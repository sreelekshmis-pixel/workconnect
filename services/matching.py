import math
from datetime import date, datetime


def haversine_km(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in kilometers between two GPS points."""
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return None
    r = 6371.0
    phi1 = math.radians(float(lat1))
    phi2 = math.radians(float(lat2))
    d_phi = math.radians(float(lat2) - float(lat1))
    d_lam = math.radians(float(lon2) - float(lon1))

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(r * c, 1)


def parse_skills(skills_str):
    """Return normalized lowercase set and list of non-empty skills."""
    items = [s.strip() for s in (skills_str or "").split(",") if s.strip()]
    return items, {s.lower() for s in items}


def calculate_match(worker, job):
    """
    Calculate an estimated suitability score (0-100%) between a worker and a job.

    Returns a dict with:
    - score: int (0-100)
    - badge_class: 'high' | 'medium' | 'low'
    - distance_km: float | None
    - matched_skills: list[str]
    - reasons: list[str]
    - breakdown: dict
    """
    # 1. Skill Match (45 points)
    w_items, w_set = parse_skills(worker["skills"] if worker else "")
    j_items, j_set = parse_skills(job["required_skills"] or job["category"] or "")

    matched_skills = [s for s in j_items if s.lower() in w_set]
    if j_set:
        ratio = len(matched_skills) / len(j_set)
        if ratio > 0:
            skill_pts = round(45 * ratio)
        elif "other daily-wage jobs" in w_set or "construction helper" in w_set:
            skill_pts = 12
        else:
            skill_pts = 0
    else:
        skill_pts = 20

    # 2. Location Proximity (30 points)
    distance_km = haversine_km(
        worker["latitude"] if worker else None,
        worker["longitude"] if worker else None,
        job["latitude"],
        job["longitude"],
    )

    if distance_km is not None:
        if distance_km <= 3.0:
            loc_pts = 30
        elif distance_km <= 7.0:
            loc_pts = 27
        elif distance_km <= 12.0:
            loc_pts = 22
        elif distance_km <= 20.0:
            loc_pts = 15
        elif distance_km <= 35.0:
            loc_pts = 8
        else:
            loc_pts = 2
    else:
        w_pin = (worker["pincode"] or "").strip() if worker else ""
        j_pin = (job["pincode"] or "").strip()
        w_loc = (worker["locality"] or worker["location"] or "").strip().lower() if worker else ""
        j_loc = (job["locality"] or job["location"] or "").strip().lower()
        w_city = (worker["city"] or "").strip().lower() if worker else ""
        j_city = (job["city"] or "").strip().lower()

        if w_pin and j_pin and w_pin == j_pin:
            loc_pts = 28
        elif w_loc and j_loc and (w_loc == j_loc or w_loc in j_loc or j_loc in w_loc):
            loc_pts = 26
        elif w_city and j_city and w_city == j_city:
            loc_pts = 16
        else:
            loc_pts = 4

    # 3. Availability Match (15 points)
    avail = (worker["availability"] or "Immediate (Today)") if worker else "Immediate (Today)"
    avail_pts = 8
    try:
        j_date = datetime.strptime(job["job_date"], "%Y-%m-%d").date()
        days_until = (j_date - date.today()).days
    except (ValueError, TypeError):
        j_date = None
        days_until = 1

    if avail == "Unavailable":
        avail_pts = 0
    elif avail == "Immediate (Today)":
        avail_pts = 15 if days_until >= 0 else 10
    elif avail == "Tomorrow":
        avail_pts = 15 if days_until >= 1 else 8
    elif avail == "Within 3 Days":
        if days_until >= 2:
            avail_pts = 15
        elif days_until == 1:
            avail_pts = 11
        else:
            avail_pts = 7
    elif avail == "This Week":
        avail_pts = 13 if days_until <= 7 else 9
    elif avail == "Weekends Only":
        if j_date and j_date.weekday() in (5, 6):
            avail_pts = 15
        else:
            avail_pts = 6

    # 4. Experience & Wage Alignment (10 points)
    w_exp = int(worker["experience_years"] or 0) if worker else 0
    j_min_exp = int(job["min_experience_years"] or 0)
    if w_exp >= j_min_exp:
        exp_pts = 6
    elif j_min_exp - w_exp == 1:
        exp_pts = 4
    else:
        exp_pts = 2

    w_wage = int(worker["daily_wage_expectation"] or 0) if worker else 0
    j_wage = int(job["daily_wage"] or 0)
    if w_wage <= 0 or j_wage >= w_wage:
        wage_pts = 4
    elif j_wage >= w_wage * 0.85:
        wage_pts = 2
    else:
        wage_pts = 1

    score = min(100, max(5, int(round(skill_pts + loc_pts + avail_pts + exp_pts + wage_pts))))

    if score >= 80:
        badge_class = "high"
    elif score >= 60:
        badge_class = "medium"
    else:
        badge_class = "low"

    reasons = []
    if matched_skills:
        reasons.append(f"Skills match: {', '.join(matched_skills)}")
    else:
        reasons.append("Different primary skill")

    if distance_km is not None:
        reasons.append(f"Approx. {distance_km} km away")
    elif loc_pts >= 24:
        reasons.append("Same locality / PIN area")
    elif loc_pts >= 15:
        reasons.append("Same city")

    if avail == "Unavailable":
        reasons.append("Worker marked unavailable")
    elif avail_pts >= 13:
        reasons.append(f"Available ({avail})")

    return {
        "score": score,
        "badge_class": badge_class,
        "distance_km": distance_km,
        "matched_skills": matched_skills,
        "reasons": reasons,
        "breakdown": {
            "skills": skill_pts,
            "location": loc_pts,
            "availability": avail_pts,
            "experience_wage": exp_pts + wage_pts,
        },
    }


def notify_matching_workers(db, job_id):
    """Send notifications to active workers whose skills & locality match a newly posted job."""
    job = db.execute(
        """SELECT j.*, e.company_name, e.name AS employer_name
           FROM jobs j JOIN employers e ON j.employer_id = e.id
           WHERE j.id = ?""",
        (job_id,),
    ).fetchone()
    if not job:
        return 0

    workers = db.execute("SELECT * FROM workers WHERE is_active = 1").fetchall()
    notified = 0
    for worker in workers:
        match = calculate_match(worker, job)
        # Notify if skills match or score >= 70
        if match["matched_skills"] and match["score"] >= 65 and worker["availability"] != "Unavailable":
            emp_label = job["company_name"] or job["employer_name"]
            loc_label = job["locality"] or job["location"]
            db.execute(
                """INSERT INTO notifications (user_role, user_id, title, message, link)
                   VALUES ('worker', ?, ?, ?, ?)""",
                (
                    worker["id"],
                    f"{match['score']}% Match: {job['title']} in {loc_label}",
                    f"{emp_label} posted '{job['title']}' at ₹{job['daily_wage']}/day starting {job['job_date']}.",
                    f"/jobs/{job['id']}",
                ),
            )
            notified += 1
    return notified
