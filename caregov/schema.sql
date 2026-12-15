-- CareSetu — Government Hospital Care Portal
-- SQLite schema. All timestamps are ISO-8601 local-time strings.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS departments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    slug        TEXT NOT NULL UNIQUE,
    description TEXT,
    keywords    TEXT NOT NULL DEFAULT '',
    icon        TEXT NOT NULL DEFAULT '🏥'
);

CREATE TABLE IF NOT EXISTS hospitals (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    short_name      TEXT NOT NULL,
    address         TEXT NOT NULL,
    district        TEXT NOT NULL,
    city            TEXT NOT NULL,
    phone           TEXT,
    emergency_phone TEXT,
    opd_hours       TEXT NOT NULL DEFAULT '8:00 AM – 2:00 PM (Mon–Sat)',
    description     TEXT,
    highlights      TEXT NOT NULL DEFAULT '[]',
    total_beds      INTEGER NOT NULL DEFAULT 0,
    available_beds  INTEGER NOT NULL DEFAULT 0,
    icu_total       INTEGER NOT NULL DEFAULT 0,
    icu_available   INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS doctors (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    department_id    INTEGER NOT NULL REFERENCES departments(id),
    hospital_id      INTEGER NOT NULL REFERENCES hospitals(id),
    qualification    TEXT NOT NULL,
    experience_years INTEGER NOT NULL DEFAULT 0,
    languages        TEXT NOT NULL DEFAULT 'Tamil, English',
    bio              TEXT,
    room_no          TEXT,
    phone            TEXT,
    email            TEXT,
    current_status   TEXT NOT NULL DEFAULT 'available'
                     CHECK (current_status IN ('available', 'busy', 'on_break', 'on_leave')),
    avg_minutes      INTEGER NOT NULL DEFAULT 8,
    is_active        INTEGER NOT NULL DEFAULT 1,
    created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS schedules (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id   INTEGER NOT NULL REFERENCES doctors(id) ON DELETE CASCADE,
    day_of_week INTEGER NOT NULL CHECK (day_of_week BETWEEN 0 AND 6), -- Monday = 0
    start_time  TEXT NOT NULL,
    end_time    TEXT NOT NULL,
    max_tokens  INTEGER NOT NULL DEFAULT 30,
    room_no     TEXT,
    UNIQUE (doctor_id, day_of_week, start_time)
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL DEFAULT 'patient'
                  CHECK (role IN ('patient', 'doctor', 'admin')),
    doctor_id     INTEGER REFERENCES doctors(id),
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS appointments (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id        INTEGER NOT NULL REFERENCES doctors(id),
    hospital_id      INTEGER NOT NULL REFERENCES hospitals(id),
    patient_id       INTEGER NOT NULL REFERENCES users(id),
    appointment_date TEXT NOT NULL, -- YYYY-MM-DD
    token_no         INTEGER NOT NULL,
    status           TEXT NOT NULL DEFAULT 'booked'
                     CHECK (status IN ('booked', 'checked_in', 'in_consultation',
                                       'completed', 'cancelled', 'no_show')),
    reason           TEXT NOT NULL DEFAULT '',
    created_at       TEXT NOT NULL,
    checked_in_at    TEXT,
    started_at       TEXT,
    completed_at     TEXT,
    cancelled_at     TEXT,
    UNIQUE (doctor_id, appointment_date, token_no)
);

CREATE INDEX IF NOT EXISTS idx_doctors_hospital   ON doctors (hospital_id);
CREATE INDEX IF NOT EXISTS idx_doctors_department ON doctors (department_id);
CREATE INDEX IF NOT EXISTS idx_schedules_doctor   ON schedules (doctor_id);
CREATE INDEX IF NOT EXISTS idx_appointments_date  ON appointments (appointment_date);
CREATE INDEX IF NOT EXISTS idx_appointments_doctor_date ON appointments (doctor_id, appointment_date);
CREATE INDEX IF NOT EXISTS idx_appointments_patient ON appointments (patient_id);
