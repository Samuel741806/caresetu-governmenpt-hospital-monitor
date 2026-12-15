# CareSetu

CareSetu is a demonstration government-hospital care portal. Patients can search
for doctors by symptom, specialty, hospital or district; compare live OPD queues
and bed availability; and book a free OPD token. Doctors and hospital
administrators get dedicated consoles for running queues, managing rosters and
updating bed counts.

All hospitals, doctors, patients and figures in this project are fictional demo
data. The project is not affiliated with the Government of India or any state
government.

## Features

**For patients**

- Symptom-aware search across 31 specialists in 20 departments
- Hospital directory with OPD timings, facilities, contact details and bed status
- Doctor profiles with weekly OPD schedules, live queue and next available dates
- Free token booking with a confirmation dialog, queue position and estimated wait
- Patient dashboard with upcoming visits, live queue tracking and visit history
- Self-service cancellation of active tokens

**For doctors**

- Live console showing the patient in consultation and today's token queue
- Call-next flow that completes the current consultation and prioritises checked-in patients
- Per-token status controls (check in, start, complete, no-show)
- Availability status (available, consulting, on break, on leave)
- Weekly schedule and clinic details

**For administrators**

- Statewide overview of OPD load, tokens, beds and staffing
- Doctor roster with search/filter, status updates, activation toggle and add-doctor form
- Bed management across all hospitals
- Appointment browser filtered by date, status and hospital
- Public live monitoring board with 15-second auto-refresh

## Tech stack

- Python 3.10+ and Flask 3.1
- SQLite (Python standard library) with a seeded demo database
- Server-rendered Jinja templates
- Vanilla JavaScript and CSS, no npm build step and no external CDNs
- Werkzeug password hashing and Flask session authentication

## Getting started

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open <http://127.0.0.1:5000>.

On first run CareSetu creates `instance/caresetu.sqlite`, loads the demo data and
generates a persistent Flask secret key in `instance/secret_key`.

To reset the demo, stop the server and delete the database:

```powershell
Remove-Item instance\caresetu.sqlite
python run.py
```

Queues for a new day are generated automatically on startup. Disable that
behaviour with `CARESETU_DEMO=0`.

## Demo accounts

| Role    | Email                       | Password    |
| ------- | --------------------------- | ----------- |
| Patient | `patient@caresetu.gov.in`   | `Patient@123` |
| Doctor  | `doctor@caresetu.gov.in`    | `Doctor@123`  |
| Admin   | `admin@caresetu.gov.in`     | `Admin@123`   |

Other doctor logins (`Doctor@123`): `dr.kavitha@caresetu.gov.in`,
`dr.meera@caresetu.gov.in`, `dr.selvaraj@caresetu.gov.in`,
`dr.priya@caresetu.gov.in`.

## Key routes

| Route | Description |
| ----- | ----------- |
| `/` | Home page and live service snapshot |
| `/find` | Doctor search by symptom, specialty, district, hospital or day |
| `/doctors/<id>` | Doctor profile, schedule and token booking |
| `/hospitals` | Government hospital directory |
| `/hospitals/<id>` | Hospital departments, live OPD board and beds |
| `/monitor` | Public statewide live monitoring board |
| `/dashboard` | Patient visits and tokens |
| `/doctor` | Doctor console |
| `/admin` | Administration console |
| `/login`, `/register` | Authentication |

JSON endpoints are under `/api` (for example `/api/overview`,
`/api/doctors/<id>/slots`, `/api/appointments`, `/api/doctor/summary` and
`/api/admin/summary`).

## Tests

The test suite uses Python's standard library `unittest` and a temporary
database, so it never touches your demo data:

```powershell
python -m unittest discover -s tests -v
```

## Configuration

| Environment variable | Default | Purpose |
| -------------------- | ------- | ------- |
| `CARESETU_SECRET_KEY` | generated file | Override the Flask session secret |
| `DATABASE_URL` / `POSTGRES_URL` | unset | Use PostgreSQL instead of the local SQLite database |
| `CARESETU_DEMO` | `1` | Set to `0` to stop generating a demo queue for new days |
| `CARESETU_HOST` | `127.0.0.1` | Development server host |
| `CARESETU_PORT` | `5000` | Development server port |
| `CARESETU_DEBUG` | unset | Set to `1` to enable the Flask debugger |

## Deploying to Vercel

CareSetu runs as a Flask Python Function and uses Neon Postgres for persistent
data. Import this repository into Vercel, add the Neon Postgres integration on
its free plan, and connect it to the project so Vercel supplies `POSTGRES_URL`
(or configure `DATABASE_URL` yourself).
Set `CARESETU_SECRET_KEY` as a Vercel environment variable; do not commit it.
The app creates the PostgreSQL schema and fictional demo records when it starts.
Static files are copied into Vercel's `public/` directory during the build.

This is a fictional demonstration only. Do not enter real patient or health
records.

## Project structure

```
caregov/
  __init__.py       app factory, filters, security headers, error pages
  db.py             SQLite connection handling and demo-day refresh
  schema.sql        database schema
  seed.py           fictional hospital, doctor and queue data
  services.py       shared queries and view helpers
  auth.py           login, registration and role guards
  pages.py          public pages and role dashboards
  api.py            JSON APIs for booking, queues, doctor and admin consoles
  templates/        Jinja templates
  static/css/       base, pages, monitor and dashboard styles
  static/js/        page scripts
  static/img/       logo mark
instance/           generated database and secret key (git-ignored)
tests/              unittest suite
run.py              development server entry point
app.py              Vercel Flask entry point
build.py            prepares Vercel static assets
vercel.json         Vercel build configuration
```
