"""Public pages and role dashboards."""
import json
from datetime import date, datetime

from flask import (
    Blueprint, g, redirect, render_template, request, url_for, abort
)

from . import services
from .auth import dashboard_url, login_required, role_required
from .db import get_db

bp = Blueprint("pages", __name__)


def _departments_with_counts(db):
    return db.execute(
        """SELECT dep.*, COUNT(d.id) AS doctor_count
           FROM departments dep
           LEFT JOIN doctors d ON d.department_id = dep.id AND d.is_active = 1
           GROUP BY dep.id
           ORDER BY doctor_count DESC, dep.name"""
    ).fetchall()


def _all_districts(db):
    return [row["district"] for row in db.execute(
        "SELECT DISTINCT district FROM hospitals ORDER BY district"
    ).fetchall()]


def _active_today_doctors(db, limit=4):
    return db.execute(
        """SELECT d.*, dep.name AS department, dep.icon AS department_icon,
                  h.short_name AS hospital_short, h.district
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = d.hospital_id
           JOIN schedules s ON s.doctor_id = d.id AND s.day_of_week = ?
           WHERE d.is_active = 1 AND d.current_status != 'on_leave'
           GROUP BY d.id, dep.name, dep.icon, h.short_name, h.district
           ORDER BY CASE d.current_status WHEN 'available' THEN 0 ELSE 1 END, d.name
           LIMIT ?""",
        (date.today().weekday(), limit),
    ).fetchall()


@bp.route("/")
def home():
    db = get_db()
    departments = _departments_with_counts(db)
    hospitals = db.execute(
        """SELECT h.*, COUNT(DISTINCT d.id) AS doctor_count,
                  COUNT(DISTINCT d.department_id) AS dept_count
           FROM hospitals h
           LEFT JOIN doctors d ON d.hospital_id = h.id AND d.is_active = 1
           GROUP BY h.id ORDER BY h.name"""
    ).fetchall()
    overview = services.overview(db)
    live_by_id = {h["id"]: h for h in overview["hospitals"]}
    featured_hospitals = hospitals[:3]
    stats = overview["stats"]
    stats["doctor_count"] = db.execute(
        "SELECT COUNT(*) AS c FROM doctors WHERE is_active = 1"
    ).fetchone()["c"]
    stats["patient_count"] = db.execute(
        "SELECT COUNT(*) AS c FROM users WHERE role = 'patient'"
    ).fetchone()["c"]
    today_doctors = []
    for doc in _active_today_doctors(db):
        today_doctors.append({"doctor": doc, "slot": services.next_available(db, doc["id"])})

    return render_template(
        "index.html",
        departments=departments,
        hospitals=featured_hospitals,
        live_by_id=live_by_id,
        overview=overview,
        stats=stats,
        today_doctors=today_doctors,
        today_human=services.human_date(date.today()),
        districts=_all_districts(db),
    )


@bp.route("/find")
def find():
    db = get_db()
    q = request.args.get("q", "").strip()
    dept_slug = request.args.get("dept", "").strip()
    hospital_id = request.args.get("hospital", type=int)
    district = request.args.get("district", "").strip()
    day = request.args.get("day", type=int)
    if day is not None and not (0 <= day <= 6):
        day = None

    clauses = ["d.is_active = 1"]
    params = []
    if q:
        for term in q.split()[:6]:
            like = f"%{term}%"
            clauses.append(
                """(d.name LIKE ? OR dep.name LIKE ? OR dep.keywords LIKE ?
                    OR d.qualification LIKE ? OR h.name LIKE ? OR h.district LIKE ?
                    OR d.languages LIKE ?)"""
            )
            params.extend([like] * 7)
    if dept_slug:
        clauses.append("dep.slug = ?")
        params.append(dept_slug)
    if hospital_id:
        clauses.append("d.hospital_id = ?")
        params.append(hospital_id)
    if district:
        clauses.append("h.district = ?")
        params.append(district)
    if day is not None:
        clauses.append(
            "EXISTS (SELECT 1 FROM schedules s WHERE s.doctor_id = d.id AND s.day_of_week = ?)"
        )
        params.append(day)

    where = " AND ".join(clauses)
    rows = db.execute(
        f"""SELECT d.*, dep.name AS department, dep.slug AS department_slug,
                   dep.icon AS department_icon, dep.keywords AS department_keywords,
                   h.name AS hospital_name, h.short_name AS hospital_short,
                   h.district, h.id AS hospital_ref
            FROM doctors d
            JOIN departments dep ON dep.id = d.department_id
            JOIN hospitals h ON h.id = d.hospital_id
            WHERE {where}
            ORDER BY CASE d.current_status WHEN 'available' THEN 0
                                           WHEN 'busy' THEN 1
                                           WHEN 'on_break' THEN 2 ELSE 3 END,
                     d.name""",
        params,
    ).fetchall()

    doctors = []
    for row in rows:
        doctors.append({"doctor": row, "next_slot": services.next_available(db, row["id"])})

    hospitals = db.execute(
        "SELECT id, name, short_name, district FROM hospitals ORDER BY name"
    ).fetchall()
    departments = _departments_with_counts(db)
    active_dept = next((d for d in departments if d["slug"] == dept_slug), None)
    day_labels = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

    return render_template(
        "find.html",
        doctors=doctors,
        q=q,
        dept_slug=dept_slug,
        active_dept=active_dept,
        hospital_id=hospital_id,
        district=district,
        day=day,
        day_labels=day_labels,
        hospitals=hospitals,
        departments=departments,
        districts=_all_districts(db),
        total=len(doctors),
    )


@bp.route("/doctors/<int:doctor_id>")
def doctor_detail(doctor_id):
    db = get_db()
    doctor = services.get_doctor(db, doctor_id)
    if doctor is None or not doctor["is_active"]:
        abort(404)
    slots = services.upcoming_slots(db, doctor_id, days=14)
    weekly = services.weekly_hours(db, doctor_id)
    today_queue = services.queue_state(db, doctor_id, str(date.today()))
    existing = None
    if g.user is not None and g.user["role"] == "patient":
        existing = db.execute(
            """SELECT a.*, d.name AS doctor_name
               FROM appointments a JOIN doctors d ON d.id = a.doctor_id
               WHERE a.patient_id = ? AND a.doctor_id = ?
                 AND a.appointment_date >= ?
                 AND a.status IN ('booked','checked_in','in_consultation')
               ORDER BY a.appointment_date, a.token_no LIMIT 1""",
            (g.user["id"], doctor_id, str(date.today())),
        ).fetchone()
    related = db.execute(
        """SELECT d.id, d.name, d.qualification, d.experience_years, d.current_status,
                  dep.name AS department, h.short_name AS hospital_short
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = d.hospital_id
           WHERE d.department_id = ? AND d.id != ? AND d.is_active = 1
           ORDER BY d.experience_years DESC LIMIT 3""",
        (doctor["department_id"], doctor_id),
    ).fetchall()

    return render_template(
        "doctor_detail.html",
        doctor=doctor,
        slots=slots,
        weekly=weekly,
        today_queue=today_queue,
        existing=existing,
        related=related,
        today_human=services.human_date(date.today()),
        login_next=url_for("pages.doctor_detail", doctor_id=doctor_id),
    )


@bp.route("/hospitals")
def hospitals():
    db = get_db()
    q = request.args.get("q", "").strip()
    district = request.args.get("district", "").strip()
    clauses = ["1 = 1"]
    params = []
    if q:
        like = f"%{q}%"
        clauses.append("(h.name LIKE ? OR h.address LIKE ? OR h.description LIKE ?)")
        params.extend([like, like, like])
    if district:
        clauses.append("h.district = ?")
        params.append(district)
    rows = db.execute(
        f"""SELECT h.*, COUNT(DISTINCT d.id) AS doctor_count,
                   COUNT(DISTINCT d.department_id) AS dept_count
            FROM hospitals h
            LEFT JOIN doctors d ON d.hospital_id = h.id AND d.is_active = 1
            WHERE {' AND '.join(clauses)}
            GROUP BY h.id ORDER BY h.name""",
        params,
    ).fetchall()
    live = {row["id"]: row for row in services.hospital_live(db)}
    return render_template(
        "hospitals.html",
        hospitals=rows,
        live=live,
        q=q,
        district=district,
        districts=_all_districts(db),
    )


@bp.route("/hospitals/<int:hospital_id>")
def hospital_detail(hospital_id):
    db = get_db()
    hospital = db.execute("SELECT * FROM hospitals WHERE id = ?", (hospital_id,)).fetchone()
    if hospital is None:
        abort(404)
    live = services.hospital_live(db, hospital_id)[0]
    doctor_rows = db.execute(
        """SELECT d.*, dep.name AS department, dep.icon AS department_icon
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           WHERE d.hospital_id = ? AND d.is_active = 1
           ORDER BY dep.name, d.name""",
        (hospital_id,),
    ).fetchall()
    groups = {}
    for row in doctor_rows:
        groups.setdefault(row["department"], {"icon": row["department_icon"], "doctors": []})
        groups[row["department"]]["doctors"].append(row)
    queue_rows = services.hospital_queue_rows(db, hospital_id)
    highlights = json.loads(hospital["highlights"] or "[]")

    return render_template(
        "hospital_detail.html",
        hospital=hospital,
        live=live,
        groups=groups,
        queue_rows=queue_rows,
        highlights=highlights,
        today_human=services.human_date(date.today()),
    )


@bp.route("/monitor")
def monitor():
    db = get_db()
    data = services.overview(db)
    department_rows = db.execute(
        """SELECT dep.name, dep.icon, COUNT(DISTINCT d.id) AS doctor_count
           FROM departments dep
           JOIN doctors d ON d.department_id = dep.id AND d.is_active = 1
           GROUP BY dep.id ORDER BY doctor_count DESC LIMIT 8"""
    ).fetchall()
    return render_template(
        "monitor.html",
        overview=data,
        stats=data["stats"],
        today_human=services.human_date(date.today()),
        departments=department_rows,
    )


@bp.route("/dashboard")
@login_required
def patient_dashboard():
    if g.user["role"] != "patient":
        return redirect(dashboard_url(g.user["role"]))
    db = get_db()
    rows = services.patient_appointments(db, g.user["id"])
    today = str(date.today())
    upcoming, past = [], []
    for row in rows:
        if row["status"] in ("booked", "checked_in", "in_consultation") and row["appointment_date"] >= today:
            item = dict(row)
            item["live"] = services.appointment_queue_info(db, row)
            upcoming.append(item)
        else:
            past.append(dict(row))
    upcoming.sort(key=lambda r: (r["appointment_date"], r["token_no"]))
    completed = sum(1 for r in past if r["status"] == "completed")
    return render_template(
        "patient_dashboard.html",
        upcoming=upcoming,
        past=past,
        completed=completed,
        hospitals_visited=len({r["hospital_name"] for r in rows}),
        cancelled_count=sum(1 for r in rows if r["status"] == "cancelled"),
        today_human=services.human_date(date.today()),
        today_iso=str(date.today()),
    )


@bp.route("/doctor")
@login_required
def doctor_dashboard():
    if g.user["role"] != "doctor":
        return redirect(dashboard_url(g.user["role"]))
    db = get_db()
    doctor = services.get_doctor(db, g.user["doctor_id"]) if g.user["doctor_id"] else None
    if doctor is None:
        return render_template("doctor_dashboard.html", doctor=None)
    today = str(date.today())
    rows = db.execute(
        """SELECT a.*, u.name AS patient_name, u.phone AS patient_phone,
                  u.email AS patient_email
           FROM appointments a
           JOIN users u ON u.id = a.patient_id
           WHERE a.doctor_id = ? AND a.appointment_date = ?
           ORDER BY a.token_no""",
        (doctor["id"], today),
    ).fetchall()
    queue = services.queue_state(db, doctor["id"], today)
    current = next((r for r in rows if r["status"] == "in_consultation"), None)
    stats = {
        "total": len([r for r in rows if r["status"] != "cancelled"]),
        "completed": sum(1 for r in rows if r["status"] == "completed"),
        "waiting": sum(1 for r in rows if r["status"] in ("booked", "checked_in")),
        "no_show": sum(1 for r in rows if r["status"] == "no_show"),
    }
    weekly = services.weekly_hours(db, doctor["id"])
    return render_template(
        "doctor_dashboard.html",
        doctor=doctor,
        appointments=rows,
        queue=queue,
        current=current,
        stats=stats,
        weekly=weekly,
        today_human=services.human_date(date.today()),
        today_iso=today,
    )


@bp.route("/admin")
@role_required("admin")
def admin_dashboard():
    db = get_db()
    hospitals = db.execute(
        """SELECT h.*, COUNT(DISTINCT d.id) AS doctor_count
           FROM hospitals h LEFT JOIN doctors d ON d.hospital_id = h.id AND d.is_active = 1
           GROUP BY h.id ORDER BY h.name"""
    ).fetchall()
    departments = db.execute("SELECT * FROM departments ORDER BY name").fetchall()
    boot = {
        "hospitals": [
            {"id": h["id"], "name": h["name"], "short_name": h["short_name"]}
            for h in hospitals
        ],
        "departments": [
            {"id": d["id"], "name": d["name"], "icon": d["icon"]}
            for d in departments
        ],
    }
    return render_template(
        "admin_dashboard.html",
        hospitals=hospitals,
        departments=departments,
        boot=boot,
        today_human=services.human_date(date.today()),
        today_iso=str(date.today()),
    )
