# WorkConnect – Local Job & Skill Matching Portal

A complete, full-stack web application connecting daily-wage workers with local employers and contractors based on skills, location proximity, experience, and availability.

## Key Features

- **Two Dedicated Portals**:
  - **Worker Portal**: Register/login, manage skills/experience/wage expectation/availability, smart job discovery with suitability %, save favourites, apply and track status (`Pending`, `Accepted`, `Rejected`), digital work card, attendance & wage tracker, notifications, and employer reviews.
  - **Employer Portal**: Register/login, company profile & verification request, post/edit/complete jobs, review applicants sorted by match %, search workers by skill/location, contact workers, record daily attendance, maintain wage & payment status records, and review workers.
- **Smart Job Matching System**: Scores jobs (0–100%) using skill overlap, Haversine locality/PIN proximity, availability alignment, and experience/wage fit, displaying an explicit suitability disclaimer.
- **Location-Based Discovery**: Filter by city, locality, PIN code, max distance (km), or optional browser GPS with manual fallback.
- **Admin Dashboard**: Real-time platform statistics, worker account moderation, employer verification review, job listing moderation, application overview, and report resolution.
- **Multilingual & Accessible UI**: English and Kannada (`EN` / `ಕನ್ನಡ`) language switcher plus a Large Text (`Aa+`) accessibility toggle.

## Project Structure

- `app.py` – Flask application factory and entry point
- `config.py` – Configuration, skills list, availability options, and locality coordinate directory
- `database.py` – SQLite schema (13 tables) and realistic sample data seeding
- `services/` – Authentication/RBAC (`auth.py`), Smart Matching (`matching.py`), English/Kannada i18n (`i18n.py`)
- `routes/` – Modular Blueprints (`public.py`, `auth_routes.py`, `worker.py`, `employer.py`, `admin.py`)
- `templates/` – Responsive Jinja2 HTML templates for public, auth, worker, employer, and admin portals
- `static/` – Custom CSS, JavaScript helpers, and locally hosted imagery
- `tests/` – Automated end-to-end test suite (`test_app.py`)

## Setup & Run Locally

1. Open a terminal inside the project directory:
   ```bash
   cd C:\Users\Administrator\.gemini\antigravity\scratch\workconnect
   ```
2. Install dependencies (if not already installed):
   ```bash
   python -m pip install -r requirements.txt
   ```
3. Run the application:
   ```bash
   python app.py
   ```
4. Open your browser to: `http://127.0.0.1:5000`

## Demo Credentials (Pre-seeded Sample Data)

- **Worker**: Phone `9876543210` | Password `worker123` *(Ramesh Kumar – Painter & Plumber, Dasarahalli)*
- **Employer**: Phone `9988776655` | Password `employer123` *(Sri Sai Builders & Renovations, Jalahalli)*
- **Admin**: Username `admin` | Password `admin123`

## Running Automated Tests

```bash
python -m unittest discover -s tests -v
```
