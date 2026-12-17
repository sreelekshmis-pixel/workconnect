import os
import tempfile
import unittest
from datetime import date, timedelta

from app import create_app


class WorkConnectEndToEndTest(unittest.TestCase):
    def setUp(self):
        self.db_fd, self.db_path = tempfile.mkstemp(suffix=".db")
        self.app = create_app({"TESTING": True, "DATABASE_PATH": self.db_path, "SEED_DB": True})
        self.client = self.app.test_client()

    def tearDown(self):
        os.close(self.db_fd)
        if os.path.exists(self.db_path):
            os.remove(self.db_path)

    def login_worker(self, phone="9876543210", password="worker123"):
        return self.client.post(
            "/worker/login",
            data={"identifier": phone, "password": password},
            follow_redirects=True,
        )

    def login_employer(self, phone="9988776655", password="employer123"):
        return self.client.post(
            "/employer/login",
            data={"identifier": phone, "password": password},
            follow_redirects=True,
        )

    def login_admin(self, username="admin", password="admin123"):
        return self.client.post(
            "/admin/login",
            data={"username": username, "password": password},
            follow_redirects=True,
        )

    def test_homepage_and_multilingual_switch(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Find Work. Build Your Future.", res.data)
        self.assertIn(b"House Painting", res.data)

        # Switch to Kannada
        res_kn = self.client.get("/set-lang/kn?next=/", follow_redirects=True)
        self.assertEqual(res_kn.status_code, 200)
        self.assertIn("ಕೆಲಸ ಹುಡುಕಿ".encode("utf-8"), res_kn.data)

        # Switch back to English
        res_en = self.client.get("/set-lang/en?next=/", follow_redirects=True)
        self.assertIn(b"Find Work. Build Your Future.", res_en.data)

    def test_rbac_protects_dashboards(self):
        # Unauthenticated redirects
        for path in ("/worker/dashboard", "/employer/dashboard", "/admin/dashboard"):
            res = self.client.get(path)
            self.assertEqual(res.status_code, 302)

        # Worker cannot access employer or admin dashboards
        self.login_worker()
        res_emp = self.client.get("/employer/dashboard", follow_redirects=True)
        self.assertIn(b"do not have permission", res_emp.data)
        res_adm = self.client.get("/admin/dashboard", follow_redirects=True)
        self.assertIn(b"do not have permission", res_adm.data)

    def test_worker_registration_validation_and_login(self):
        # Invalid phone rejected
        res_bad = self.client.post(
            "/worker/register",
            data={
                "name": "Test Worker",
                "phone": "123",
                "password": "secret123",
                "confirm_password": "secret123",
                "locality": "Peenya",
                "city": "Bengaluru",
            },
            follow_redirects=True,
        )
        self.assertIn(b"valid 10-digit mobile number", res_bad.data)

        # Valid registration
        res_ok = self.client.post(
            "/worker/register",
            data={
                "name": "Arun Gowda",
                "phone": "9123456789",
                "email": "arun@example.com",
                "password": "password123",
                "confirm_password": "password123",
                "locality": "Dasarahalli",
                "city": "Bengaluru",
                "pincode": "560057",
                "skills": ["Painter", "Plumber"],
                "experience_years": "4",
                "daily_wage_expectation": "850",
                "availability": "Tomorrow",
            },
            follow_redirects=True,
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertIn(b"Worker Portal", res_ok.data)
        self.assertIn(b"Arun Gowda", res_ok.data)

    def test_smart_matching_prompt_example_and_location_filters(self):
        # Demo worker Ramesh has Painter, Plumber in Dasarahalli (560057), Tomorrow
        # Seeded Job #1 is House Painting in Jalahalli (560013), Painter, tomorrow
        self.login_worker()
        res = self.client.get("/worker/jobs")
        self.assertEqual(res.status_code, 200)
        html = res.data.decode("utf-8")
        self.assertIn("House Painting", html)
        self.assertIn("% Match", html)
        self.assertIn("Estimated suitability score", html)

        # Location filter by PIN code 560013 (Jalahalli)
        res_pin = self.client.get("/jobs?pincode=560013&ref_locality=Dasarahalli&max_distance=10")
        self.assertEqual(res_pin.status_code, 200)
        self.assertIn(b"House Painting", res_pin.data)
        self.assertIn(b"km away", res_pin.data)

    def test_full_hiring_attendance_wage_and_review_workflow(self):
        # 1. Employer posts a new job
        self.login_employer()
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        res_post = self.client.post(
            "/employer/jobs/new",
            data={
                "title": "Kitchen Pipe & Tap Upgrade",
                "description": "Replace 4 kitchen taps and check sink drainage line.",
                "required_skills": ["Plumber"],
                "workers_required": "1",
                "locality": "Dasarahalli",
                "city": "Bengaluru",
                "pincode": "560057",
                "daily_wage": "950",
                "working_hours": "9:00 AM - 5:30 PM",
                "job_date": tomorrow,
                "duration_days": "2",
                "min_experience_years": "1",
            },
            follow_redirects=True,
        )
        self.assertEqual(res_post.status_code, 200)
        self.assertIn(b"Kitchen Pipe &amp; Tap Upgrade", res_post.data)

        # Get newly created job id from DB
        with self.app.app_context():
            from database import get_db
            job = get_db().execute(
                "SELECT id FROM jobs WHERE title = ?", ("Kitchen Pipe & Tap Upgrade",)
            ).fetchone()
            new_job_id = job["id"]

        self.client.get("/logout")

        # 2. Worker receives notification, saves favourite, and applies
        self.login_worker()
        res_notif = self.client.get("/worker/notifications")
        self.assertIn(b"Kitchen Pipe &amp; Tap Upgrade", res_notif.data)

        res_fav = self.client.post(f"/worker/jobs/{new_job_id}/favourite", follow_redirects=True)
        self.assertIn(b"saved to your favourites", res_fav.data)

        res_apply = self.client.post(
            f"/worker/jobs/{new_job_id}/apply",
            data={"cover_note": "I live in Dasarahalli and have 5 years plumbing experience."},
            follow_redirects=True,
        )
        self.assertIn(b"Application submitted", res_apply.data)
        self.client.get("/logout")

        # 3. Employer views applicants, accepts worker, records attendance & wage payment
        self.login_employer()
        with self.app.app_context():
            from database import get_db
            app_row = get_db().execute(
                "SELECT id FROM applications WHERE job_id = ?", (new_job_id,)
            ).fetchone()
            app_id = app_row["id"]

        res_accept = self.client.post(
            f"/employer/applications/{app_id}/decision",
            data={"decision": "Accepted"},
            follow_redirects=True,
        )
        self.assertIn(b"Accepted", res_accept.data)

        # Record 1 Present + 1 Half-Day -> 1.5 days * 950 = 1425 earned
        self.client.post(
            "/employer/attendance-wages",
            data={
                "action": "record_attendance",
                "job_id": str(new_job_id),
                "worker_id": "1",
                "work_date": date.today().isoformat(),
                "status": "Present",
                "hours_worked": "8",
                "notes": "Completed tap fittings",
            },
            follow_redirects=True,
        )
        self.client.post(
            "/employer/attendance-wages",
            data={
                "action": "record_attendance",
                "job_id": str(new_job_id),
                "worker_id": "1",
                "work_date": (date.today() + timedelta(days=1)).isoformat(),
                "status": "Half-Day",
                "hours_worked": "4",
                "notes": "Final testing",
            },
            follow_redirects=True,
        )
        res_wage = self.client.post(
            "/employer/attendance-wages",
            data={
                "action": "update_wage",
                "job_id": str(new_job_id),
                "worker_id": "1",
                "agreed_daily_wage": "950",
                "amount_paid": "1000",
                "payment_note": "Paid Rs 1000 in cash",
            },
            follow_redirects=True,
        )
        self.assertIn(b"1425", res_wage.data)
        self.assertIn(b"425", res_wage.data)

        # Mark job completed & review worker
        self.client.post(
            f"/employer/jobs/{new_job_id}/status",
            data={"status": "completed"},
            follow_redirects=True,
        )
        res_rev_w = self.client.post(
            "/employer/reviews/worker",
            data={"job_id": str(new_job_id), "worker_id": "1", "rating": "5", "comment": "Very punctual plumber"},
            follow_redirects=True,
        )
        self.assertIn(b"Worker review submitted", res_rev_w.data)

        # Search workers & contact worker
        res_search = self.client.get("/employer/workers?skill=Plumber&locality=Dasarahalli")
        self.assertIn(b"Ramesh Kumar", res_search.data)

        res_contact = self.client.post(
            "/employer/workers/1/contact",
            data={"message": "Need help next week in Jalahalli.", "contact_method": "In-App Message"},
            follow_redirects=True,
        )
        self.assertIn(b"Message sent to Ramesh Kumar", res_contact.data)
        self.client.get("/logout")

        # 4. Worker checks attendance & wages + reviews employer
        self.login_worker()
        res_aw = self.client.get("/worker/attendance-wages")
        self.assertIn(b"Kitchen Pipe &amp; Tap Upgrade", res_aw.data)
        self.assertIn(b"1425", res_aw.data)

        res_rev_e = self.client.post(
            "/worker/reviews/employer",
            data={"job_id": str(new_job_id), "rating": "5", "comment": "Great site and fair pay"},
            follow_redirects=True,
        )
        self.assertIn(b"employer review has been saved", res_rev_e.data)

    def test_report_contact_and_admin_moderation(self):
        # Submit contact form
        res_c = self.client.post(
            "/contact",
            data={"name": "Meena", "phone": "9000011111", "subject": "Help", "message": "How to verify?"},
            follow_redirects=True,
        )
        self.assertIn(b"received your message", res_c.data)

        # Submit report on job #2
        res_r = self.client.post(
            "/report",
            data={
                "reporter_name": "Guest Tester",
                "target_type": "job",
                "target_id": "2",
                "reason": "Fake job listing",
                "details": "Test report for moderation check",
            },
            follow_redirects=True,
        )
        self.assertIn(b"submitted to the WorkConnect moderation team", res_r.data)

        # Admin logs in, approves pending employer #3, and resolves report removing job #2
        self.login_admin()
        res_dash = self.client.get("/admin/dashboard")
        self.assertIn(b"GreenHome Interior Works", res_dash.data)

        res_verify = self.client.post(
            "/admin/employers/3/verify",
            data={"decision": "verified"},
            follow_redirects=True,
        )
        self.assertIn(b"marked as verified", res_verify.data)

        with self.app.app_context():
            from database import get_db
            rep = get_db().execute(
                "SELECT id FROM reports WHERE target_id = 2 AND reason = 'Fake job listing'"
            ).fetchone()
            rep_id = rep["id"]

        res_rep_upd = self.client.post(
            f"/admin/reports/{rep_id}/update",
            data={"status": "Resolved", "admin_note": "Removed invalid listing", "remove_target_job": "1"},
            follow_redirects=True,
        )
        self.assertIn(b"Reported job listing has been removed", res_rep_upd.data)


if __name__ == "__main__":
    unittest.main()
