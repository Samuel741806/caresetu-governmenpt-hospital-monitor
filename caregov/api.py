"""JSON APIs used by the interactive pages."""
import re
from datetime import date, datetime, timedelta

from flask import Blueprint, g, jsonify, request

from . import services
from .db import get_db, insert_and_get_id

bp = Blueprint("api", __name__, url_prefix="/api")

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
VALID_DOCTOR_STATUSES = {"available", "busy", "on_break", "on_leave"}
DOCTOR_TRANSITIONS = {
    "booked": {"checked_in", "in_consultation", "completed", "no_show", "cancelled"},
    "checked_in": {"in_consultation", "completed", "no_show", "cancelled"},
    "in_consultation": {"completed", "no_show"},
    "completed": set(),
    "cancelled": set(),
    "no_show": set(),
}


def _now():
    return datetime.now().isoformat(timespec="seconds")


def error(message, code=400):
    return jsonify(ok=False, error=message), code


def payload():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _appointment_json(row, live=None):
    data = {
        "id": row["id"],
        "token_no": row["token_no"],
        "date": row["appointment_date"],
        "date_human": services.human_date(row["appointment_date"]),
        "status": row["status"],
        "reason": row["reason"],
        "doctor_id": row["doctor_id"],
        "hospital_id": row["hospital_id"],
        "patient_id": row["patient_id"],
        "created_at": row["created_at"],
    }
    keys = row.keys()
    for key, out in (
        ("doctor_name", "doctor_name"),
        ("department", "department"),
        ("hospital_name", "hospital_name"),
        ("hospital_short", "hospital_short"),
        ("patient_name", "patient_name"),
        ("patient_phone", "patient_phone"),
        ("room_no", "room_no"),
        ("qualification", "qualification"),
    ):
        if key in keys:
            data[out] = row[key]
    if live is not None:
        data["queue"] = live
    return data


def _slot_json(slot):
    return {
        "date": slot["iso"],
        "date_human": slot["human"],
        "weekday": slot["weekday"],
        "short_day": slot["short_day"],
        "day_num": slot["day_num"],
        "month": slot["month"],
        "start": slot["start_label"],
        "end": slot["end_label"],
        "capacity": slot["capacity"],
        "booked": slot["booked"],
        "remaining": slot["remaining"],
        "is_today": slot["is_today"],
        "is_full": slot["is_full"],
        "est_wait": slot["est_wait"],
    }


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------

@bp.get("/overview")
def overview():
    db = get_db()
    data = services.overview(db)
    return jsonify(
        ok=True,
        generated_at=_now(),
        date=services.human_date(date.today()),
        stats=data["stats"],
        hospitals=data["hospitals"],
    )


@bp.get("/doctors/<int:doctor_id>/slots")
def doctor_slots(doctor_id):
    db = get_db()
    doctor = services.get_doctor(db, doctor_id)
    if doctor is None:
        return error("Doctor not found.", 404)
    slots = services.upcoming_slots(db, doctor_id, days=14)
    return jsonify(
        ok=True,
        doctor={
            "id": doctor["id"],
            "name": doctor["name"],
            "status": doctor["current_status"],
            "status_meta": services.status_meta(doctor["current_status"]),
        },
        slots=[_slot_json(s) for s in slots],
    )


@bp.get("/hospitals/<int:hospital_id>/queue")
def hospital_queue(hospital_id):
    db = get_db()
    live = services.hospital_live(db, hospital_id)
    if not live:
        return error("Hospital not found.", 404)
    rows = services.hospital_queue_rows(db, hospital_id)
    return jsonify(
        ok=True,
        generated_at=_now(),
        hospital=live[0],
        doctors=[
            {
                "id": r["id"],
                "name": r["name"],
                "department": r["department"],
                "room_no": r["room_no"],
                "status": r["current_status"],
                "status_meta": services.status_meta(r["current_status"]),
                "waiting": r["queue"]["waiting"],
                "completed": r["queue"]["completed"],
                "current_token": r["queue"]["current_token"],
                "last_token": r["queue"]["last_token"],
                "est_wait": r["queue"]["est_wait"],
            }
            for r in rows
        ],
    )


# ---------------------------------------------------------------------------
# Patient
# ---------------------------------------------------------------------------

@bp.post("/appointments")
def book_appointment():
    if g.user is None:
        return error("Please sign in to book a token.", 401)
    if g.user["role"] != "patient":
        return error("Only patient accounts can book OPD tokens.", 403)

    data = payload()
    try:
        doctor_id = int(data.get("doctor_id"))
    except (TypeError, ValueError):
        return error("A valid doctor is required.")
    appointment_date = services.parse_date(data.get("date"))
    if appointment_date is None:
        return error("Please choose a valid appointment date.")
    reason = str(data.get("reason") or "").strip()[:500] or "General consultation"
    today = date.today()
    if appointment_date < today or appointment_date > today + timedelta(days=30):
        return error("Appointments can be booked up to 30 days in advance.")

    db = get_db()
    doctor = services.get_doctor(db, doctor_id)
    if doctor is None or not doctor["is_active"]:
        return error("This doctor is not available for booking.", 404)
    if doctor["current_status"] == "on_leave":
        return error("This doctor is currently on leave. Please pick another specialist.", 409)

    schedules = services.schedules_for_day(db, doctor_id, appointment_date.weekday())
    if not schedules:
        return error("This doctor has no OPD on the selected date.", 409)

    existing = db.execute(
        """SELECT id FROM appointments
           WHERE patient_id = ? AND doctor_id = ? AND appointment_date = ?
             AND status IN ('booked','checked_in','in_consultation')""",
        (g.user["id"], doctor_id, str(appointment_date)),
    ).fetchone()
    if existing:
        return error("You already hold a token with this doctor for this date.", 409)

    capacity = sum(row["max_tokens"] for row in schedules)
    booked = services.appointments_count(db, doctor_id, str(appointment_date))
    if booked >= capacity:
        return error("All tokens for this date are booked. Please try another date.", 409)

    token = db.execute(
        """SELECT COALESCE(MAX(token_no), 0) + 1 AS next FROM appointments
           WHERE doctor_id = ? AND appointment_date = ?""",
        (doctor_id, str(appointment_date)),
    ).fetchone()["next"]
    appointment_id = insert_and_get_id(
        db,
        """INSERT INTO appointments
           (doctor_id, hospital_id, patient_id, appointment_date, token_no, status,
            reason, created_at)
           VALUES (?, ?, ?, ?, ?, 'booked', ?, ?)""",
        (doctor_id, doctor["hospital_id"], g.user["id"], str(appointment_date),
         token, reason, _now()),
    )
    db.commit()

    appt = db.execute(
        """SELECT a.*, d.name AS doctor_name, dep.name AS department,
                  h.name AS hospital_name, h.short_name AS hospital_short,
                  h.address AS hospital_address, h.phone AS hospital_phone,
                  d.room_no, d.qualification
           FROM appointments a
           JOIN doctors d ON d.id = a.doctor_id
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = a.hospital_id
           WHERE a.id = ?""",
        (appointment_id,),
    ).fetchone()
    live = services.appointment_queue_info(db, appt)
    return jsonify(
        ok=True,
        message=f"Token {token} booked with {doctor['name']}.",
        appointment=_appointment_json(appt, live),
    ), 201


@bp.get("/appointments/mine")
def my_appointments():
    if g.user is None:
        return error("Please sign in.", 401)
    if g.user["role"] != "patient":
        return error("Patient account required.", 403)
    db = get_db()
    rows = services.patient_appointments(db, g.user["id"])
    today = str(date.today())
    upcoming, past = [], []
    for row in rows:
        item = _appointment_json(row, services.appointment_queue_info(db, row))
        if row["status"] in ("booked", "checked_in", "in_consultation") and row["appointment_date"] >= today:
            upcoming.append(item)
        else:
            past.append(item)
    upcoming.sort(key=lambda r: (r["date"], r["token_no"]))
    return jsonify(ok=True, upcoming=upcoming, past=past[:10])


@bp.post("/appointments/<int:appointment_id>/cancel")
def cancel_appointment(appointment_id):
    if g.user is None:
        return error("Please sign in.", 401)
    db = get_db()
    appt = db.execute(
        "SELECT * FROM appointments WHERE id = ?", (appointment_id,)
    ).fetchone()
    if appt is None:
        return error("Appointment not found.", 404)
    if g.user["role"] == "patient" and appt["patient_id"] != g.user["id"]:
        return error("You can only cancel your own appointment.", 403)
    if g.user["role"] == "doctor":
        return error("Use the doctor console to manage your queue.", 403)
    if appt["status"] not in ("booked", "checked_in"):
        return error("This appointment can no longer be cancelled online.", 409)
    if appt["appointment_date"] < str(date.today()):
        return error("Past appointments cannot be cancelled.", 409)
    db.execute(
        "UPDATE appointments SET status = 'cancelled', cancelled_at = ? WHERE id = ?",
        (_now(), appointment_id),
    )
    db.commit()
    return jsonify(ok=True, message="Appointment cancelled. The token has been released.")


# ---------------------------------------------------------------------------
# Doctor console
# ---------------------------------------------------------------------------

def _doctor_or_error():
    if g.user is None:
        return None, error("Please sign in.", 401)
    if g.user["role"] != "doctor":
        return None, error("Doctor account required.", 403)
    if not g.user["doctor_id"]:
        return None, error("This account is not linked to a doctor profile.", 403)
    return g.user["doctor_id"], None


def _doctor_today(db, doctor_id):
    return db.execute(
        """SELECT a.*, u.name AS patient_name, u.phone AS patient_phone,
                  u.email AS patient_email
           FROM appointments a JOIN users u ON u.id = a.patient_id
           WHERE a.doctor_id = ? AND a.appointment_date = ?
           ORDER BY a.token_no""",
        (doctor_id, str(date.today())),
    ).fetchall()


def _doctor_summary(db, doctor_id):
    doctor = services.get_doctor(db, doctor_id)
    rows = _doctor_today(db, doctor_id)
    today = str(date.today())
    queue = services.queue_state(db, doctor_id, today)
    current = next((r for r in rows if r["status"] == "in_consultation"), None)
    stats = {
        "total": len([r for r in rows if r["status"] != "cancelled"]),
        "waiting": sum(1 for r in rows if r["status"] in ("booked", "checked_in")),
        "checked_in": sum(1 for r in rows if r["status"] == "checked_in"),
        "completed": sum(1 for r in rows if r["status"] == "completed"),
        "no_show": sum(1 for r in rows if r["status"] == "no_show"),
        "est_wait": queue["est_wait"],
    }
    return {
        "doctor": {
            "id": doctor["id"],
            "name": doctor["name"],
            "department": doctor["department"],
            "hospital": doctor["hospital_short"],
            "room_no": doctor["room_no"],
            "status": doctor["current_status"],
            "status_meta": services.status_meta(doctor["current_status"]),
        },
        "date": today,
        "date_human": services.human_date(date.today()),
        "stats": stats,
        "queue": {
            "current_token": queue["current_token"],
            "last_token": queue["last_token"],
            "waiting": queue["waiting"],
            "est_wait": queue["est_wait"],
            "completed": queue["completed"],
        },
        "current": _appointment_json(current) if current else None,
        "appointments": [_appointment_json(r) for r in rows],
    }


@bp.get("/doctor/summary")
def doctor_summary():
    doctor_id, err = _doctor_or_error()
    if err:
        return err
    db = get_db()
    return jsonify(ok=True, **_doctor_summary(db, doctor_id))


@bp.post("/doctor/call-next")
def call_next():
    doctor_id, err = _doctor_or_error()
    if err:
        return err
    db = get_db()
    today = str(date.today())
    now = _now()

    current = db.execute(
        """SELECT id, token_no FROM appointments
           WHERE doctor_id = ? AND appointment_date = ? AND status = 'in_consultation'
           ORDER BY token_no LIMIT 1""",
        (doctor_id, today),
    ).fetchone()
    if current:
        db.execute(
            "UPDATE appointments SET status = 'completed', completed_at = ? WHERE id = ?",
            (now, current["id"]),
        )

    nxt = db.execute(
        """SELECT id, token_no, patient_id FROM appointments
           WHERE doctor_id = ? AND appointment_date = ?
             AND status IN ('booked', 'checked_in')
           ORDER BY CASE status WHEN 'checked_in' THEN 0 ELSE 1 END, token_no
           LIMIT 1""",
        (doctor_id, today),
    ).fetchone()
    if nxt is None:
        db.execute(
            "UPDATE doctors SET current_status = 'available' WHERE id = ?", (doctor_id,)
        )
        db.commit()
        return jsonify(
            ok=True,
            message="Queue is clear — no patients waiting.",
            summary=_doctor_summary(db, doctor_id),
        )

    db.execute(
        """UPDATE appointments
           SET status = 'in_consultation', checked_in_at = COALESCE(checked_in_at, ?),
               started_at = ?
           WHERE id = ?""",
        (now, now, nxt["id"]),
    )
    db.execute(
        "UPDATE doctors SET current_status = 'busy' WHERE id = ?", (doctor_id,)
    )
    db.commit()
    return jsonify(
        ok=True,
        message=f"Now serving token {nxt['token_no']}.",
        summary=_doctor_summary(db, doctor_id),
    )


@bp.post("/doctor/appointments/<int:appointment_id>/status")
def doctor_update_status(appointment_id):
    doctor_id, err = _doctor_or_error()
    if err:
        return err
    data = payload()
    new_status = data.get("status")
    if new_status not in {"checked_in", "in_consultation", "completed", "no_show", "cancelled"}:
        return error("Invalid status update.")

    db = get_db()
    appt = db.execute(
        "SELECT * FROM appointments WHERE id = ?", (appointment_id,)
    ).fetchone()
    if appt is None:
        return error("Appointment not found.", 404)
    if appt["doctor_id"] != doctor_id:
        return error("This appointment belongs to another doctor.", 403)
    if appt["appointment_date"] != str(date.today()):
        return error("Only today's appointments can be updated from the console.", 409)
    if new_status not in DOCTOR_TRANSITIONS.get(appt["status"], set()):
        return error(f"Cannot change a {appt['status'].replace('_', ' ')} appointment to {new_status.replace('_', ' ')}.", 409)

    now = _now()
    fields, params = ["status = ?"], [new_status]
    if new_status == "checked_in":
        fields.append("checked_in_at = COALESCE(checked_in_at, ?)")
        params.append(now)
    elif new_status == "in_consultation":
        # Only one patient in the consulting room at a time.
        db.execute(
            """UPDATE appointments SET status = 'completed', completed_at = ?
               WHERE doctor_id = ? AND appointment_date = ? AND status = 'in_consultation'
                 AND id != ?""",
            (now, doctor_id, appt["appointment_date"], appointment_id),
        )
        fields.extend(["checked_in_at = COALESCE(checked_in_at, ?)", "started_at = ?"])
        params.extend([now, now])
        db.execute("UPDATE doctors SET current_status = 'busy' WHERE id = ?", (doctor_id,))
    elif new_status in ("completed", "no_show"):
        fields.append("completed_at = ?")
        params.append(now)
        still_current = db.execute(
            """SELECT 1 FROM appointments WHERE doctor_id = ? AND appointment_date = ?
               AND status = 'in_consultation' AND id != ?""",
            (doctor_id, appt["appointment_date"], appointment_id),
        ).fetchone()
        if appt["status"] == "in_consultation" and not still_current:
            db.execute(
                "UPDATE doctors SET current_status = 'available' WHERE id = ?", (doctor_id,)
            )
    elif new_status == "cancelled":
        fields.append("cancelled_at = ?")
        params.append(now)

    params.append(appointment_id)
    db.execute(f"UPDATE appointments SET {', '.join(fields)} WHERE id = ?", params)
    db.commit()
    return jsonify(
        ok=True,
        message=f"Token {appt['token_no']} marked {new_status.replace('_', ' ')}.",
        summary=_doctor_summary(db, doctor_id),
    )


@bp.post("/doctor/status")
def doctor_set_status():
    doctor_id, err = _doctor_or_error()
    if err:
        return err
    data = payload()
    status = data.get("status")
    if status not in VALID_DOCTOR_STATUSES:
        return error("Invalid availability status.")
    db = get_db()
    db.execute("UPDATE doctors SET current_status = ? WHERE id = ?", (status, doctor_id))
    db.commit()
    label = services.status_meta(status)["label"]
    return jsonify(
        ok=True,
        message=f"Your status is now “{label}”.",
        status=status,
        status_meta=services.status_meta(status),
    )


# ---------------------------------------------------------------------------
# Admin console
# ---------------------------------------------------------------------------

def _admin_or_error():
    if g.user is None:
        return error("Please sign in.", 401)
    if g.user["role"] != "admin":
        return error("Administrator access required.", 403)
    return None


def _schedule_label(schedules):
    if not schedules:
        return "No OPD scheduled"
    days = sorted({s["day_of_week"] for s in schedules})
    if len(days) > 1 and days == list(range(days[0], days[-1] + 1)):
        day_text = f"{services.SHORT_DAYS[days[0]]}–{services.SHORT_DAYS[days[-1]]}"
    else:
        day_text = ", ".join(services.SHORT_DAYS[d] for d in days)
    starts = sorted(s["start_time"] for s in schedules)
    ends = sorted(s["end_time"] for s in schedules)
    return f"{day_text} · {services.time_label(starts[0])}–{services.time_label(ends[-1])}"


@bp.get("/admin/summary")
def admin_summary():
    err = _admin_or_error()
    if err:
        return err
    db = get_db()
    data = services.overview(db)
    today = str(date.today())
    counts = db.execute(
        """SELECT
             (SELECT COUNT(*) FROM users WHERE role = 'patient') AS patients,
             (SELECT COUNT(*) FROM doctors WHERE is_active = 1) AS doctors,
             (SELECT COUNT(*) FROM appointments WHERE appointment_date = ?) AS appointments_today,
             (SELECT COUNT(*) FROM appointments WHERE appointment_date = ?
                AND status IN ('booked','checked_in')) AS waiting
        """,
        (today, today),
    ).fetchone()
    recent = db.execute(
        """SELECT a.*, u.name AS patient_name, d.name AS doctor_name,
                  dep.name AS department, h.short_name AS hospital_short
           FROM appointments a
           JOIN users u ON u.id = a.patient_id
           JOIN doctors d ON d.id = a.doctor_id
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = a.hospital_id
           WHERE a.appointment_date = ?
           ORDER BY a.created_at DESC LIMIT 10""",
        (today,),
    ).fetchall()
    on_leave = db.execute(
        """SELECT d.id, d.name, dep.name AS department, h.short_name AS hospital_short
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = d.hospital_id
           WHERE d.current_status = 'on_leave' AND d.is_active = 1"""
    ).fetchall()
    return jsonify(
        ok=True,
        generated_at=_now(),
        stats={
            "patients": counts["patients"],
            "doctors": counts["doctors"],
            "appointments_today": counts["appointments_today"],
            "waiting": counts["waiting"],
            "beds_available": data["stats"]["beds_available"],
            "beds_total": data["stats"]["beds_total"],
            "beds_occupancy": data["stats"]["beds_occupancy"],
            "doctors_on_duty": data["stats"]["doctors_on_duty"],
        },
        hospitals=data["hospitals"],
        recent=[_appointment_json(r) for r in recent],
        on_leave=[dict(r) for r in on_leave],
    )


@bp.get("/admin/doctors")
def admin_doctors():
    err = _admin_or_error()
    if err:
        return err
    db = get_db()
    today = str(date.today())
    rows = db.execute(
        """SELECT d.*, dep.name AS department, h.short_name AS hospital_short,
                  h.name AS hospital_name,
                  (SELECT COUNT(*) FROM appointments a
                    WHERE a.doctor_id = d.id AND a.appointment_date = ?
                      AND a.status != 'cancelled') AS today_total,
                  (SELECT COUNT(*) FROM appointments a
                    WHERE a.doctor_id = d.id AND a.appointment_date = ?
                      AND a.status IN ('booked','checked_in')) AS today_waiting
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = d.hospital_id
           ORDER BY d.is_active DESC, d.name""",
        (today, today),
    ).fetchall()
    schedule_rows = db.execute(
        "SELECT * FROM schedules ORDER BY day_of_week, start_time"
    ).fetchall()
    grouped = {}
    for s in schedule_rows:
        grouped.setdefault(s["doctor_id"], []).append(s)
    doctors = []
    for row in rows:
        item = dict(row)
        item["status_meta"] = services.status_meta(row["current_status"])
        item["schedule_label"] = _schedule_label(grouped.get(row["id"], []))
        doctors.append(item)
    return jsonify(ok=True, doctors=doctors)


@bp.post("/admin/doctors")
def admin_create_doctor():
    err = _admin_or_error()
    if err:
        return err
    data = payload()
    db = get_db()

    name = str(data.get("name") or "").strip()
    qualification = str(data.get("qualification") or "").strip()
    try:
        department_id = int(data.get("department_id"))
        hospital_id = int(data.get("hospital_id"))
        experience = int(data.get("experience_years", 0))
        avg_minutes = int(data.get("avg_minutes", 8))
        max_tokens = int(data.get("max_tokens", 30))
    except (TypeError, ValueError):
        return error("Please check the numeric fields.")
    start = str(data.get("start_time") or "09:00")
    end = str(data.get("end_time") or "13:00")
    days = data.get("days") or []
    try:
        days = sorted({int(d) for d in days})
    except (TypeError, ValueError):
        return error("Invalid OPD days selected.")
    room_no = str(data.get("room_no") or "").strip()[:80]
    languages = str(data.get("languages") or "Tamil, English").strip()[:120]
    phone = str(data.get("phone") or "").strip()[:30]
    email = str(data.get("email") or "").strip().lower()[:120]
    bio = str(data.get("bio") or "").strip()[:600]

    if not name.startswith("Dr. "):
        name = "Dr. " + name.replace("Dr.", "").strip()
    if len(name) < 4:
        return error("Please enter the doctor's full name.")
    if not qualification:
        return error("Qualification is required.")
    if not db.execute("SELECT 1 FROM departments WHERE id = ?", (department_id,)).fetchone():
        return error("Choose a valid department.")
    if not db.execute("SELECT 1 FROM hospitals WHERE id = ?", (hospital_id,)).fetchone():
        return error("Choose a valid hospital.")
    if not days or any(d < 0 or d > 6 for d in days):
        return error("Select at least one valid OPD day.")
    if not TIME_RE.match(start) or not TIME_RE.match(end) or start >= end:
        return error("OPD start and end times are invalid.")
    if not (0 <= experience <= 60):
        return error("Experience must be between 0 and 60 years.")
    if not (3 <= avg_minutes <= 30):
        return error("Average consultation time must be 3–30 minutes.")
    if not (5 <= max_tokens <= 100):
        return error("Daily token limit must be 5–100.")

    now = _now()
    doctor_id = insert_and_get_id(
        db,
        """INSERT INTO doctors
           (name, department_id, hospital_id, qualification, experience_years,
            languages, bio, room_no, phone, email, current_status, avg_minutes,
            is_active, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'available', ?, 1, ?)""",
        (name, department_id, hospital_id, qualification, experience, languages,
         bio or f"{name} is a {qualification} specialist at this government hospital.",
         room_no or "OPD Block · Room TBA", phone or None, email or None,
         avg_minutes, now),
    )
    for day in days:
        db.execute(
            """INSERT INTO schedules
               (doctor_id, day_of_week, start_time, end_time, max_tokens, room_no)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (doctor_id, day, start, end, max_tokens, room_no),
        )
    db.commit()
    return jsonify(
        ok=True,
        message=f"{name} added to the specialist roster.",
        doctor={"id": doctor_id, "name": name},
    ), 201


@bp.patch("/admin/doctors/<int:doctor_id>")
def admin_update_doctor(doctor_id):
    err = _admin_or_error()
    if err:
        return err
    db = get_db()
    doctor = db.execute("SELECT * FROM doctors WHERE id = ?", (doctor_id,)).fetchone()
    if doctor is None:
        return error("Doctor not found.", 404)
    data = payload()
    fields, params = [], []
    if "is_active" in data:
        fields.append("is_active = ?")
        params.append(1 if data.get("is_active") else 0)
    if "current_status" in data:
        if data["current_status"] not in VALID_DOCTOR_STATUSES:
            return error("Invalid availability status.")
        fields.append("current_status = ?")
        params.append(data["current_status"])
    if "room_no" in data:
        fields.append("room_no = ?")
        params.append(str(data.get("room_no") or "").strip()[:80])
    if "phone" in data:
        fields.append("phone = ?")
        params.append(str(data.get("phone") or "").strip()[:30] or None)
    if "email" in data:
        fields.append("email = ?")
        params.append(str(data.get("email") or "").strip().lower()[:120] or None)
    if "experience_years" in data:
        try:
            experience = int(data["experience_years"])
        except (TypeError, ValueError):
            return error("Invalid experience value.")
        if not (0 <= experience <= 60):
            return error("Experience must be between 0 and 60 years.")
        fields.append("experience_years = ?")
        params.append(experience)
    if "avg_minutes" in data:
        try:
            avg_minutes = int(data["avg_minutes"])
        except (TypeError, ValueError):
            return error("Invalid consultation time.")
        if not (3 <= avg_minutes <= 30):
            return error("Average consultation time must be 3–30 minutes.")
        fields.append("avg_minutes = ?")
        params.append(avg_minutes)
    if not fields:
        return error("No changes submitted.")
    params.append(doctor_id)
    db.execute(f"UPDATE doctors SET {', '.join(fields)} WHERE id = ?", params)
    db.commit()
    return jsonify(ok=True, message="Doctor profile updated.")


@bp.patch("/admin/hospitals/<int:hospital_id>")
def admin_update_hospital(hospital_id):
    err = _admin_or_error()
    if err:
        return err
    db = get_db()
    hospital = db.execute("SELECT * FROM hospitals WHERE id = ?", (hospital_id,)).fetchone()
    if hospital is None:
        return error("Hospital not found.", 404)
    data = payload()
    total = hospital["total_beds"]
    icu_total = hospital["icu_total"]
    available = hospital["available_beds"]
    icu_available = hospital["icu_available"]
    try:
        if "total_beds" in data:
            total = int(data["total_beds"])
        if "icu_total" in data:
            icu_total = int(data["icu_total"])
        if "available_beds" in data:
            available = int(data["available_beds"])
        if "icu_available" in data:
            icu_available = int(data["icu_available"])
    except (TypeError, ValueError):
        return error("Bed counts must be whole numbers.")
    if total < 0 or icu_total < 0:
        return error("Total bed counts cannot be negative.")
    if not (0 <= available <= total):
        return error("Available beds must be between 0 and total beds.")
    if not (0 <= icu_available <= icu_total):
        return error("Available ICU beds must be between 0 and total ICU beds.")
    db.execute(
        """UPDATE hospitals SET total_beds = ?, available_beds = ?,
                  icu_total = ?, icu_available = ? WHERE id = ?""",
        (total, available, icu_total, icu_available, hospital_id),
    )
    db.commit()
    live = services.hospital_live(db, hospital_id)[0]
    return jsonify(ok=True, message="Bed availability updated.", hospital=live)


@bp.get("/admin/appointments")
def admin_appointments():
    err = _admin_or_error()
    if err:
        return err
    db = get_db()
    filter_date = request.args.get("date") or str(date.today())
    if services.parse_date(filter_date) is None:
        return error("Invalid date filter.")
    status = request.args.get("status", "").strip()
    hospital_id = request.args.get("hospital", type=int)
    clauses = ["a.appointment_date = ?"]
    params = [filter_date]
    if status:
        clauses.append("a.status = ?")
        params.append(status)
    if hospital_id:
        clauses.append("a.hospital_id = ?")
        params.append(hospital_id)
    rows = db.execute(
        f"""SELECT a.*, u.name AS patient_name, u.phone AS patient_phone,
                   d.name AS doctor_name, dep.name AS department,
                   h.short_name AS hospital_short
            FROM appointments a
            JOIN users u ON u.id = a.patient_id
            JOIN doctors d ON d.id = a.doctor_id
            JOIN departments dep ON dep.id = d.department_id
            JOIN hospitals h ON h.id = a.hospital_id
            WHERE {' AND '.join(clauses)}
            ORDER BY h.short_name, d.name, a.token_no, a.created_at DESC
            LIMIT 200""",
        params,
    ).fetchall()
    total = db.execute(
        f"""SELECT COUNT(*) AS c FROM appointments a
            WHERE {' AND '.join(clauses)}""",
        params,
    ).fetchone()["c"]
    return jsonify(
        ok=True,
        date=filter_date,
        total=total,
        returned=len(rows),
        appointments=[_appointment_json(r) for r in rows],
    )
