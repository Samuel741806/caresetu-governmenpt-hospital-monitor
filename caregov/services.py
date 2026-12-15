"""Shared read helpers for pages and JSON APIs."""
import math
from datetime import date, datetime, timedelta

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SHORT_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

STATUS_META = {
    "available": {"label": "Available", "tone": "success"},
    "busy": {"label": "Consulting", "tone": "warning"},
    "on_break": {"label": "On break", "tone": "warning"},
    "on_leave": {"label": "On leave", "tone": "muted"},
    "booked": {"label": "Booked", "tone": "info"},
    "checked_in": {"label": "Checked in", "tone": "info"},
    "in_consultation": {"label": "In consultation", "tone": "warning"},
    "completed": {"label": "Completed", "tone": "success"},
    "cancelled": {"label": "Cancelled", "tone": "muted"},
    "no_show": {"label": "No show", "tone": "danger"},
}

WAITING_STATUSES = ("booked", "checked_in")
ACTIVE_STATUSES = ("booked", "checked_in", "in_consultation")


def status_meta(key):
    return STATUS_META.get(key, {"label": (key or "").replace("_", " ").title(), "tone": "muted"})


def human_date(value, with_year=False):
    if value is None:
        return ""
    if isinstance(value, str):
        try:
            value = datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            return value
    fmt = "%a, %d %b %Y" if with_year else "%a, %d %b"
    return value.strftime(fmt)


def time_label(value):
    if not value:
        return ""
    try:
        parsed = datetime.strptime(value, "%H:%M")
    except (TypeError, ValueError):
        return value
    hour = parsed.hour % 12 or 12
    meridiem = "AM" if parsed.hour < 12 else "PM"
    return f"{hour}:{parsed.minute:02d} {meridiem}"


def initials(name):
    if not name:
        return "?"
    clean = name.replace("Dr.", "").replace(".", "").strip()
    parts = [p for p in clean.split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return (parts[0][0] + parts[-1][0]).upper()


def parse_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def date_iso(value):
    return value.isoformat() if isinstance(value, date) else str(value)


def get_doctor(db, doctor_id):
    return db.execute(
        """SELECT d.*, dep.name AS department, dep.slug AS department_slug,
                  dep.icon AS department_icon, h.name AS hospital_name,
                  h.short_name AS hospital_short, h.district, h.address,
                  h.phone AS hospital_phone, h.emergency_phone, h.opd_hours
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = d.hospital_id
           WHERE d.id = ?""",
        (doctor_id,),
    ).fetchone()


def schedules_for_day(db, doctor_id, day_of_week):
    return db.execute(
        """SELECT * FROM schedules
           WHERE doctor_id = ? AND day_of_week = ?
           ORDER BY start_time""",
        (doctor_id, day_of_week),
    ).fetchall()


def appointments_count(db, doctor_id, date_str):
    return db.execute(
        """SELECT COUNT(*) AS c FROM appointments
           WHERE doctor_id = ? AND appointment_date = ?
             AND status NOT IN ('cancelled', 'no_show')""",
        (doctor_id, date_str),
    ).fetchone()["c"]


def upcoming_slots(db, doctor_id, days=8):
    """Return the doctor's bookable OPD days starting today."""
    doc = get_doctor(db, doctor_id)
    if not doc:
        return []
    today = date.today()
    slots = []
    for offset in range(days):
        d = today + timedelta(days=offset)
        of_day = schedules_for_day(db, doctor_id, d.weekday())
        if not of_day:
            continue
        capacity = sum(row["max_tokens"] for row in of_day)
        booked = appointments_count(db, doctor_id, str(d))
        remaining = max(0, capacity - booked)
        start = min(row["start_time"] for row in of_day)
        end = max(row["end_time"] for row in of_day)
        queue = queue_state(db, doctor_id, str(d))
        slots.append(
            {
                "date": d,
                "iso": str(d),
                "human": human_date(d),
                "weekday": WEEKDAYS[d.weekday()],
                "short_day": SHORT_DAYS[d.weekday()],
                "day_num": d.strftime("%d"),
                "month": d.strftime("%b"),
                "start": start,
                "end": end,
                "start_label": time_label(start),
                "end_label": time_label(end),
                "capacity": capacity,
                "booked": booked,
                "remaining": remaining,
                "is_today": offset == 0,
                "is_full": remaining <= 0,
                "queue": queue,
                "est_wait": queue["est_wait"] if offset == 0 else 0,
            }
        )
    return slots


def next_available(db, doctor_id):
    slots = upcoming_slots(db, doctor_id, days=9)
    for slot in slots:
        if slot["remaining"] > 0 and slot["iso"] >= str(date.today()):
            return slot
    return slots[0] if slots else None


def weekly_hours(db, doctor_id):
    rows = db.execute(
        "SELECT * FROM schedules WHERE doctor_id = ? ORDER BY day_of_week, start_time",
        (doctor_id,),
    ).fetchall()
    grouped = {}
    for row in rows:
        grouped.setdefault(row["day_of_week"], []).append(row)
    result = []
    for day in range(7):
        items = grouped.get(day, [])
        if not items:
            label = "No OPD"
        elif len(items) == 1:
            label = f"{time_label(items[0]['start_time'])} – {time_label(items[0]['end_time'])}"
        else:
            label = " & ".join(
                f"{time_label(i['start_time'])} – {time_label(i['end_time'])}" for i in items
            )
        result.append(
            {
                "day": WEEKDAYS[day],
                "short": SHORT_DAYS[day],
                "closed": not items,
                "hours": label,
                "tokens": sum(i["max_tokens"] for i in items),
                "is_today": day == date.today().weekday(),
            }
        )
    return result


def queue_state(db, doctor_id, date_str):
    doc = db.execute(
        "SELECT avg_minutes FROM doctors WHERE id = ?", (doctor_id,)
    ).fetchone()
    avg_minutes = doc["avg_minutes"] if doc else 8

    counts = {key: 0 for key in ("waiting", "checked_in", "completed", "no_show", "in_consultation")}
    rows = db.execute(
        """SELECT status, COUNT(*) AS c FROM appointments
           WHERE doctor_id = ? AND appointment_date = ?
           GROUP BY status""",
        (doctor_id, date_str),
    ).fetchall()
    for row in rows:
        status = row["status"]
        if status == "booked":
            counts["waiting"] += row["c"]
        elif status == "checked_in":
            counts["waiting"] += row["c"]
            counts["checked_in"] += row["c"]
        elif status in counts:
            counts[status] += row["c"]

    current = db.execute(
        """SELECT id, token_no, status FROM appointments
           WHERE doctor_id = ? AND appointment_date = ?
             AND status = 'in_consultation'
           ORDER BY token_no LIMIT 1""",
        (doctor_id, date_str),
    ).fetchone()
    total = db.execute(
        """SELECT COUNT(*) AS c, MAX(token_no) AS last_token FROM appointments
           WHERE doctor_id = ? AND appointment_date = ?
             AND status != 'cancelled'""",
        (doctor_id, date_str),
    ).fetchone()
    est_wait = int(math.ceil(counts["waiting"] * avg_minutes))

    return {
        "waiting": counts["waiting"],
        "checked_in": counts["checked_in"],
        "completed": counts["completed"],
        "no_show": counts["no_show"],
        "in_consultation": 1 if current else 0,
        "current": current,
        "current_token": current["token_no"] if current else None,
        "next_token": None,
        "last_token": total["last_token"],
        "total": total["c"],
        "est_wait": est_wait,
        "avg_minutes": avg_minutes,
    }


def appointment_queue_info(db, appt):
    """Live position / wait for one appointment (expects row with doctor fields)."""
    if appt["appointment_date"] != str(date.today()):
        return {"position": None, "est_wait": None, "now_serving": None, "is_today": False}
    if appt["status"] not in WAITING_STATUSES:
        serving = None
        if appt["status"] == "in_consultation":
            serving = appt["token_no"]
        return {
            "position": 0 if appt["status"] == "in_consultation" else None,
            "est_wait": 0,
            "now_serving": serving,
            "is_today": True,
        }
    q = queue_state(db, appt["doctor_id"], appt["appointment_date"])
    ahead = db.execute(
        """SELECT COUNT(*) AS c FROM appointments
           WHERE doctor_id = ? AND appointment_date = ?
             AND status IN ('booked', 'checked_in') AND token_no < ?""",
        (appt["doctor_id"], appt["appointment_date"], appt["token_no"]),
    ).fetchone()["c"]
    position = ahead + 1
    est_wait = int(math.ceil(position * q["avg_minutes"]))
    return {
        "position": position,
        "est_wait": est_wait,
        "now_serving": q["current_token"],
        "is_today": True,
    }


def patient_appointments(db, patient_id):
    return db.execute(
        """SELECT a.*, d.name AS doctor_name, d.qualification, d.room_no,
                  d.avg_minutes, dep.name AS department,
                  h.name AS hospital_name, h.short_name AS hospital_short,
                  h.address AS hospital_address, h.phone AS hospital_phone,
                  h.district AS hospital_district
           FROM appointments a
           JOIN doctors d ON d.id = a.doctor_id
           JOIN departments dep ON dep.id = d.department_id
           JOIN hospitals h ON h.id = a.hospital_id
           WHERE a.patient_id = ?
           ORDER BY a.appointment_date DESC, a.token_no DESC""",
        (patient_id,),
    ).fetchall()


def hospital_live(db, hospital_id=None):
    today = str(date.today())
    where = "WHERE h.id = ?" if hospital_id else ""
    params = (hospital_id,) if hospital_id else ()
    hospitals = db.execute(
        f"""SELECT h.*,
                  (SELECT COUNT(*) FROM doctors d
                    WHERE d.hospital_id = h.id AND d.is_active = 1) AS doctor_count
           FROM hospitals h {where}
           ORDER BY h.name""",
        params,
    ).fetchall()
    result = []
    for h in hospitals:
        on_duty = db.execute(
            """SELECT COUNT(DISTINCT d.id) AS c FROM doctors d
               JOIN schedules s ON s.doctor_id = d.id AND s.day_of_week = ?
               WHERE d.hospital_id = ? AND d.is_active = 1
                 AND d.current_status != 'on_leave'""",
            (date.today().weekday(), h["id"]),
        ).fetchone()["c"]
        counts = {k: 0 for k in ("waiting", "checked_in", "completed", "no_show", "in_consultation")}
        rows = db.execute(
            """SELECT a.status, COUNT(*) AS c FROM appointments a
               WHERE a.hospital_id = ? AND a.appointment_date = ?
               GROUP BY a.status""",
            (h["id"], today),
        ).fetchall()
        for row in rows:
            if row["status"] in ("booked", "checked_in"):
                counts["waiting"] += row["c"]
            if row["status"] == "checked_in":
                counts["checked_in"] += row["c"]
            if row["status"] in counts:
                counts[row["status"]] += row["c"]
        est_wait = 0
        if on_duty:
            avg_row = db.execute(
                "SELECT AVG(avg_minutes) AS a FROM doctors WHERE hospital_id = ? AND is_active = 1",
                (h["id"],),
            ).fetchone()
            avg = float(avg_row["a"] or 8)
            est_wait = int(math.ceil(counts["waiting"] / on_duty * avg))
        occupied = max(0, h["total_beds"] - h["available_beds"])
        occupancy = round(occupied / h["total_beds"] * 100) if h["total_beds"] else 0
        icu_occupied = max(0, h["icu_total"] - h["icu_available"])
        icu_occupancy = round(icu_occupied / h["icu_total"] * 100) if h["icu_total"] else 0
        result.append(
            {
                "id": h["id"],
                "name": h["name"],
                "short_name": h["short_name"],
                "district": h["district"],
                "address": h["address"],
                "phone": h["phone"],
                "emergency_phone": h["emergency_phone"],
                "opd_hours": h["opd_hours"],
                "total_beds": h["total_beds"],
                "available_beds": h["available_beds"],
                "icu_total": h["icu_total"],
                "icu_available": h["icu_available"],
                "occupancy": occupancy,
                "icu_occupancy": icu_occupancy,
                "doctor_count": h["doctor_count"],
                "on_duty": on_duty,
                "queue": {
                    "waiting": counts["waiting"],
                    "checked_in": counts["checked_in"],
                    "completed": counts["completed"],
                    "no_show": counts["no_show"],
                    "in_consultation": counts["in_consultation"],
                    "est_wait": est_wait,
                },
            }
        )
    return result


def overview(db):
    today = str(date.today())
    hospitals = hospital_live(db)
    appointments = db.execute(
        """SELECT
             SUM(CASE WHEN status IN ('booked','checked_in') THEN 1 ELSE 0 END) AS waiting,
             SUM(CASE WHEN status = 'in_consultation' THEN 1 ELSE 0 END) AS consulting,
             SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed,
             COUNT(*) AS total
           FROM appointments WHERE appointment_date = ?""",
        (today,),
    ).fetchone()
    tokens = db.execute(
        """SELECT COUNT(*) AS c FROM appointments
           WHERE appointment_date = ? AND status IN ('completed','in_consultation')""",
        (today,),
    ).fetchone()["c"]
    beds_available = sum(h["available_beds"] for h in hospitals)
    beds_total = sum(h["total_beds"] for h in hospitals)
    waiting = appointments["waiting"] or 0
    on_duty = sum(h["on_duty"] for h in hospitals)

    return {
        "hospitals": hospitals,
        "stats": {
            "hospital_count": len(hospitals),
            "beds_available": beds_available,
            "beds_total": beds_total,
            "beds_occupancy": round((beds_total - beds_available) / beds_total * 100) if beds_total else 0,
            "waiting": waiting,
            "consulting": appointments["consulting"] or 0,
            "completed": appointments["completed"] or 0,
            "appointments_total": appointments["total"] or 0,
            "tokens_served": tokens,
            "doctors_on_duty": on_duty,
            "est_wait": int(math.ceil(waiting / on_duty * 8)) if on_duty else 0,
        },
    }


def hospital_queue_rows(db, hospital_id):
    """Per-doctor queue rows for a hospital's live board."""
    rows = db.execute(
        """SELECT d.id, d.name, d.current_status, d.avg_minutes, d.room_no,
                  dep.name AS department
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           JOIN schedules s ON s.doctor_id = d.id AND s.day_of_week = ?
           WHERE d.hospital_id = ? AND d.is_active = 1
           GROUP BY d.id, dep.name
           ORDER BY dep.name, d.name""",
        (date.today().weekday(), hospital_id),
    ).fetchall()
    result = []
    for row in rows:
        q = queue_state(db, row["id"], str(date.today()))
        result.append(dict(row) | {"queue": q})
    return result
