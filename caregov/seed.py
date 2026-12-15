"""Seed data for the CareSetu demo.

The hospitals, doctors and contact details below are fictional sample data
created for demonstration purposes. They do not represent real facilities.
"""
import random
from datetime import date, datetime, timedelta

from werkzeug.security import generate_password_hash

from .db import insert_and_get_id

# ---------------------------------------------------------------------------
# Reference data
# ---------------------------------------------------------------------------

DEPARTMENTS = [
    {
        "name": "General Medicine",
        "slug": "general-medicine",
        "description": "First point of care for fever, infections, lifestyle conditions and general check-ups.",
        "keywords": "fever cough cold body ache weakness fatigue general checkup infection diabetes check blood pressure check",
        "icon": "🩺",
    },
    {
        "name": "Cardiology",
        "slug": "cardiology",
        "description": "Heart care including chest pain evaluation, blood pressure and rhythm disorders.",
        "keywords": "chest pain heart palpitations breathlessness high blood pressure heart attack cholesterol ecg",
        "icon": "❤️",
    },
    {
        "name": "Orthopaedics",
        "slug": "orthopaedics",
        "description": "Bone, joint and spine care, fractures, arthritis and sports injuries.",
        "keywords": "bone joint pain back pain knee pain fracture arthritis shoulder pain spine sports injury swelling",
        "icon": "🦴",
    },
    {
        "name": "Paediatrics",
        "slug": "paediatrics",
        "description": "Child health, newborn care, growth monitoring and immunisation.",
        "keywords": "child children baby infant fever in child vaccination immunization growth newborn cough in child",
        "icon": "👶",
    },
    {
        "name": "Obstetrics & Gynaecology",
        "slug": "obstetrics-gynaecology",
        "description": "Pregnancy care, safe delivery and women's reproductive health.",
        "keywords": "pregnancy antenatal womens health periods menstrual delivery infertility pcos white discharge",
        "icon": "🤰",
    },
    {
        "name": "Dermatology",
        "slug": "dermatology",
        "description": "Skin, hair and nail conditions including allergies and chronic rashes.",
        "keywords": "skin rash itching acne pimples allergy fungal infection hair fall pigmentation eczema",
        "icon": "✨",
    },
    {
        "name": "ENT",
        "slug": "ent",
        "description": "Ear, nose and throat care, hearing, sinus and voice problems.",
        "keywords": "ear nose throat ear pain hearing loss sinus tonsils snoring blocked nose vertigo",
        "icon": "👂",
    },
    {
        "name": "Ophthalmology",
        "slug": "ophthalmology",
        "description": "Eye screening, cataract surgery, vision correction and diabetic eye care.",
        "keywords": "eye vision cataract glasses redness watering eyes eye injury squint diabetic eye",
        "icon": "👁️",
    },
    {
        "name": "Neurology",
        "slug": "neurology",
        "description": "Brain and nerve care for headaches, seizures, stroke and memory concerns.",
        "keywords": "headache migraine seizure fits stroke numbness dizziness memory loss tremor nerve pain",
        "icon": "🧠",
    },
    {
        "name": "Pulmonology",
        "slug": "pulmonology",
        "description": "Respiratory care for asthma, chronic cough, TB and sleep-related breathing issues.",
        "keywords": "asthma breathing difficulty lung tuberculosis tb wheezing chronic cough sleep apnea copd",
        "icon": "🫁",
    },
    {
        "name": "Gastroenterology",
        "slug": "gastroenterology",
        "description": "Digestive and liver conditions, endoscopy and chronic abdominal complaints.",
        "keywords": "stomach pain digestion acidity gas liver jaundice vomiting constipation loose motion ulcer",
        "icon": "🍽️",
    },
    {
        "name": "Endocrinology",
        "slug": "endocrinology",
        "description": "Hormone, thyroid, diabetes and metabolic disorder management.",
        "keywords": "thyroid diabetes sugar hormone obesity weight gain hair loss pcos calcium",
        "icon": "⚖️",
    },
    {
        "name": "Psychiatry",
        "slug": "psychiatry",
        "description": "Confidential mental health support, counselling and de-addiction services.",
        "keywords": "mental health anxiety depression sleep problem stress panic attack addiction counselling",
        "icon": "🧘",
    },
    {
        "name": "Nephrology",
        "slug": "nephrology",
        "description": "Kidney disease management, dialysis and transplant follow-up.",
        "keywords": "kidney dialysis urine swelling in legs kidney failure protein in urine",
        "icon": "🫘",
    },
    {
        "name": "Urology",
        "slug": "urology",
        "description": "Urinary tract, prostate and kidney stone treatment.",
        "keywords": "urinary urination prostate kidney stone bladder burning urine blood in urine",
        "icon": "🚻",
    },
    {
        "name": "Oncology",
        "slug": "oncology",
        "description": "Cancer diagnosis, chemotherapy and supportive palliative care.",
        "keywords": "cancer tumour chemotherapy lump breast lump radiation palliative care",
        "icon": "🎗️",
    },
    {
        "name": "General Surgery",
        "slug": "general-surgery",
        "description": "Surgical evaluation for hernia, gallstones, appendicitis and lumps.",
        "keywords": "surgery hernia appendix lump piles fistula gallstone wound thyroid surgery",
        "icon": "🩹",
    },
    {
        "name": "Dentistry",
        "slug": "dentistry",
        "description": "Dental screening, fillings, extractions and oral health care.",
        "keywords": "tooth dental toothache gums cavity mouth ulcer braces jaw pain",
        "icon": "🦷",
    },
    {
        "name": "Physiotherapy",
        "slug": "physiotherapy",
        "description": "Rehabilitation, pain relief and recovery after injury or surgery.",
        "keywords": "physiotherapy rehabilitation muscle pain posture sprain post surgery recovery paralysis rehab",
        "icon": "🦵",
    },
    {
        "name": "Anaesthesiology",
        "slug": "anaesthesiology",
        "description": "Pre-surgical assessment and chronic pain management clinic.",
        "keywords": "anaesthesia pain management chronic pain pre surgical assessment nerve block",
        "icon": "💉",
    },
]

HOSPITALS = [
    {
        "name": "Government General Hospital, Chennai Central",
        "short_name": "GGH Chennai Central",
        "address": "Park Town, Chennai – 600003",
        "district": "Chennai",
        "city": "Chennai",
        "phone": "044-4000 1000",
        "emergency_phone": "044-4000 1080",
        "opd_hours": "8:00 AM – 2:00 PM (Mon–Sat)",
        "description": "A tertiary government hospital serving the Chennai metropolitan region with 24×7 emergency care, trauma services and specialist OPDs.",
        "highlights": ["24×7 Emergency", "Trauma Care", "Blood Bank", "CT & MRI", "Dialysis Unit", "Maternity Wing"],
        "total_beds": 1500,
        "available_beds": 412,
        "icu_total": 120,
        "icu_available": 23,
    },
    {
        "name": "Government Medical College Hospital, Coimbatore",
        "short_name": "GMC Coimbatore",
        "address": "Civil Aerodrome Post, Coimbatore – 641014",
        "district": "Coimbatore",
        "city": "Coimbatore",
        "phone": "0422-4000 2000",
        "emergency_phone": "0422-4000 2080",
        "opd_hours": "8:00 AM – 2:00 PM (Mon–Sat)",
        "description": "A government medical college hospital for the western districts, with teaching departments, critical care and advanced diagnostic services.",
        "highlights": ["24×7 Emergency", "Cardiac Cath Lab", "NICU", "Blood Bank", "MRI Scan"],
        "total_beds": 950,
        "available_beds": 287,
        "icu_total": 80,
        "icu_available": 14,
    },
    {
        "name": "Government Rajaji Medical College Hospital, Madurai",
        "short_name": "GRMCH Madurai",
        "address": "Panagal Road, Madurai – 625020",
        "district": "Madurai",
        "city": "Madurai",
        "phone": "0452-4000 3000",
        "emergency_phone": "0452-4000 3080",
        "opd_hours": "8:00 AM – 2:00 PM (Mon–Sat)",
        "description": "A major referral hospital for southern Tamil Nadu offering multi-specialty OPDs, emergency care and cancer treatment.",
        "highlights": ["24×7 Emergency", "Regional Cancer Centre", "Trauma Care", "Blood Bank", "Dialysis Unit"],
        "total_beds": 1100,
        "available_beds": 389,
        "icu_total": 90,
        "icu_available": 19,
    },
    {
        "name": "Government Headquarters Hospital, Salem",
        "short_name": "GHQ Salem",
        "address": "Fairlands, Salem – 636016",
        "district": "Salem",
        "city": "Salem",
        "phone": "0427-4000 4000",
        "emergency_phone": "0427-4000 4080",
        "opd_hours": "8:00 AM – 2:00 PM (Mon–Sat)",
        "description": "The district headquarters hospital serving Salem and neighbouring taluks with essential specialist and emergency services.",
        "highlights": ["24×7 Emergency", "Maternity Wing", "Blood Bank", "Dialysis Unit", "CT Scan"],
        "total_beds": 600,
        "available_beds": 176,
        "icu_total": 45,
        "icu_available": 8,
    },
    {
        "name": "Government District Hospital, Tiruchirappalli",
        "short_name": "GDH Tiruchirappalli",
        "address": "Cantonment, Tiruchirappalli – 620001",
        "district": "Tiruchirappalli",
        "city": "Tiruchirappalli",
        "phone": "0431-4000 5000",
        "emergency_phone": "0431-4000 5080",
        "opd_hours": "8:00 AM – 2:00 PM (Mon–Sat)",
        "description": "A busy district hospital providing accessible primary and specialist care for the central delta region.",
        "highlights": ["24×7 Emergency", "Maternity Wing", "Pharmacy", "Physiotherapy Unit"],
        "total_beds": 450,
        "available_beds": 132,
        "icu_total": 30,
        "icu_available": 6,
    },
]

# name, department, hospital index (0-4), qualification, years, room, avg minutes
DOCTORS = [
    ("Dr. Arjun Mehta", "General Medicine", 0, "MD (General Medicine)", 18, "OPD Block A · Room 104", 7),
    ("Dr. Kavitha Rao", "Cardiology", 0, "MD, DM (Cardiology)", 22, "OPD Block B · Room 210", 10),
    ("Dr. Suresh Balaji", "Orthopaedics", 0, "MS (Orthopaedics)", 15, "OPD Block C · Room 116", 9),
    ("Dr. Meera Krishnan", "Paediatrics", 0, "MD (Paediatrics)", 12, "OPD Block D · Room 105", 8),
    ("Dr. Lakshmi Narayanan", "Obstetrics & Gynaecology", 0, "MS (Obstetrics & Gynaecology)", 20, "Maternity Wing · Room 112", 9),
    ("Dr. Ramesh Iyer", "Neurology", 0, "MD, DM (Neurology)", 16, "OPD Block B · Room 218", 12),
    ("Dr. Divya Suresh", "Dermatology", 0, "MD (Dermatology)", 9, "OPD Block A · Room 126", 6),
    ("Dr. Karthik Subramani", "Pulmonology", 0, "MD (Respiratory Medicine)", 11, "OPD Block C · Room 204", 9),
    ("Dr. Priya Venkatesan", "Cardiology", 1, "MD, DM (Cardiology)", 14, "Cardiology Block · Room 12", 10),
    ("Dr. Senthil Kumar", "General Surgery", 1, "MS (General Surgery)", 19, "Surgical Block · Room 208", 9),
    ("Dr. Anitha Raj", "Endocrinology", 1, "MD, DM (Endocrinology)", 13, "OPD Block B · Room 214", 8),
    ("Dr. Vignesh Natarajan", "Gastroenterology", 1, "MD, DM (Gastroenterology)", 10, "OPD Block B · Room 220", 10),
    ("Dr. Nandhini Bala", "Ophthalmology", 1, "MS (Ophthalmology)", 12, "Eye Block · Room 103", 7),
    ("Dr. Mohan Das", "Nephrology", 1, "MD, DM (Nephrology)", 17, "Renal Block · Room 109", 12),
    ("Dr. Selvaraj Pandian", "General Medicine", 2, "MD (General Medicine)", 25, "OPD Block A · Room 101", 7),
    ("Dr. Janani Murugan", "Paediatrics", 2, "MD (Paediatrics)", 8, "OPD Block D · Room 102", 8),
    ("Dr. Anbazhagan Rajendran", "Orthopaedics", 2, "MS (Orthopaedics)", 21, "OPD Block C · Room 111", 9),
    ("Dr. Vasanthi Devi", "Psychiatry", 2, "MD (Psychiatry)", 14, "Mental Health Block · Room 4", 15),
    ("Dr. Prabhu Shankar", "ENT", 2, "MS (ENT)", 13, "OPD Block E · Room 106", 8),
    ("Dr. Revathi Chandran", "Oncology", 2, "MD, DM (Medical Oncology)", 11, "Regional Cancer Centre · Room 7", 12),
    ("Dr. Balamurugan Selvam", "General Medicine", 3, "MD (General Medicine)", 20, "OPD Block A · Room 108", 7),
    ("Dr. Suganya Devi", "Obstetrics & Gynaecology", 3, "MS (Obstetrics & Gynaecology)", 9, "Maternity Wing · Room 105", 9),
    ("Dr. Ashok Raja", "Urology", 3, "MS, MCh (Urology)", 15, "OPD Block B · Room 207", 10),
    ("Dr. Keerthana Mohan", "Dermatology", 3, "MD (Dermatology)", 7, "OPD Block A · Room 118", 6),
    ("Dr. Dinesh Kannan", "Dentistry", 3, "MDS (Conservative Dentistry)", 10, "Dental Wing · Room 3", 12),
    ("Dr. Ravi Chandran", "General Medicine", 4, "MD (General Medicine)", 17, "OPD Block A · Room 103", 7),
    ("Dr. Saranya Prakash", "Paediatrics", 4, "MD (Paediatrics)", 6, "OPD Block D · Room 101", 8),
    ("Dr. Manikandan Thangaraj", "Orthopaedics", 4, "MS (Orthopaedics)", 12, "OPD Block C · Room 108", 9),
    ("Dr. Abirami Selvam", "Ophthalmology", 4, "MS (Ophthalmology)", 8, "Eye Block · Room 102", 7),
    ("Dr. Ganesh Moorthy", "Physiotherapy", 4, "MPT (Orthopaedic Physiotherapy)", 9, "Physiotherapy Unit · Room 2", 15),
    ("Dr. Nithya Lakshmi", "Anaesthesiology", 4, "MD (Anaesthesiology)", 10, "Pain Clinic · Room 6", 12),
]

LANGUAGES = [
    "Tamil, English",
    "Tamil, English, Hindi",
    "Tamil, English, Telugu",
    "Tamil, English, Malayalam",
    "Tamil, English, Kannada",
]

DEMO_PATIENTS = [
    ("Asha Verma", "patient@caresetu.gov.in"),
    ("Rohan Kumar", "rohan.kumar@example.com"),
    ("Fatima Begum", "fatima.begum@example.com"),
    ("Arvind Raj", "arvind.raj@example.com"),
    ("Sneha Nair", "sneha.nair@example.com"),
    ("Imran Khan", "imran.khan@example.com"),
    ("Deepa Lakshmi", "deepa.lakshmi@example.com"),
    ("Vikram Singh", "vikram.singh@example.com"),
    ("Gayathri Mani", "gayathri.mani@example.com"),
    ("Prakash Reddy", "prakash.reddy@example.com"),
]

DOCTOR_LOGIN_DOCTORS = {
    "doctor@caresetu.gov.in": 0,          # Dr. Arjun Mehta, General Medicine
    "dr.kavitha@caresetu.gov.in": 1,      # Dr. Kavitha Rao, Cardiology
    "dr.meera@caresetu.gov.in": 3,        # Dr. Meera Krishnan, Paediatrics
    "dr.selvaraj@caresetu.gov.in": 14,    # Dr. Selvaraj Pandian, General Medicine
    "dr.priya@caresetu.gov.in": 8,        # Dr. Priya Venkatesan, Cardiology
}

REASONS = {
    "General Medicine": ["Fever and body ache for 3 days", "Persistent cough and weakness", "Routine BP and sugar check", "Cold, sore throat and fatigue", "General health check-up"],
    "Cardiology": ["Chest discomfort while walking", "Palpitations and breathlessness", "Follow-up for high blood pressure", "ECG review and medication advice"],
    "Orthopaedics": ["Lower back pain for two weeks", "Knee pain and difficulty climbing stairs", "Old fracture follow-up", "Shoulder pain after a fall"],
    "Paediatrics": ["Child has fever since yesterday", "Routine vaccination", "Poor appetite and cough", "Growth and nutrition check"],
    "Obstetrics & Gynaecology": ["Antenatal check-up", "Menstrual irregularity", "Follow-up after delivery", "Lower abdominal pain"],
    "Dermatology": ["Itchy skin rash", "Acne and pigmentation", "Hair fall", "Fungal infection on feet"],
    "ENT": ["Ear pain and blocked nose", "Hearing difficulty", "Recurrent throat infection", "Sinus congestion"],
    "Ophthalmology": ["Blurred vision", "Eye irritation and watering", "Cataract evaluation", "Diabetic eye screening"],
    "Neurology": ["Recurrent headaches", "Dizziness and numbness in hands", "Follow-up for seizure disorder", "Migraine review"],
    "Pulmonology": ["Wheezing and dry cough", "Breathlessness on exertion", "Tuberculosis treatment follow-up", "Asthma inhaler review"],
    "Gastroenterology": ["Acidity and stomach pain", "Loose motions for three days", "Jaundice evaluation", "Constipation and bloating"],
    "Endocrinology": ["Thyroid swelling", "Poor diabetes control", "Unexplained weight gain", "Hormone test review"],
    "Psychiatry": ["Anxiety and disturbed sleep", "Counselling follow-up", "Stress and low mood", "De-addiction support"],
    "Nephrology": ["Swelling in both legs", "Dialysis follow-up", "Protein in urine", "Kidney function review"],
    "Urology": ["Burning while passing urine", "Kidney stone follow-up", "Prostate check-up", "Blood in urine"],
    "Oncology": ["Chemotherapy cycle review", "Breast lump evaluation", "Follow-up after treatment", "Palliative pain review"],
    "General Surgery": ["Hernia evaluation", "Gallstone pain", "Piles follow-up", "Lump on the neck"],
    "Dentistry": ["Toothache", "Dental cleaning and check-up", "Gum bleeding", "Broken tooth"],
    "Physiotherapy": ["Post-fracture rehabilitation", "Neck and posture pain", "Knee strengthening", "Post-surgery mobility"],
    "Anaesthesiology": ["Chronic knee pain management", "Pre-surgical fitness review", "Nerve block follow-up", "Back pain clinic"],
}


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _email_for(name):
    clean = name.replace("Dr. ", "").replace(".", "").lower().split()
    return f"dr.{clean[0]}.{clean[-1]}@caresetu.gov.in"


def seed(db):
    """Insert all reference data. Assumes an empty database."""
    now = _now()
    rng = random.Random(20261215)

    dep_ids = {}
    for dep in DEPARTMENTS:
        dep_id = insert_and_get_id(
            db,
            """INSERT INTO departments (name, slug, description, keywords, icon)
               VALUES (?, ?, ?, ?, ?)""",
            (dep["name"], dep["slug"], dep["description"], dep["keywords"], dep["icon"]),
        )
        dep_ids[dep["name"]] = dep_id

    hospital_ids = []
    import json

    for h in HOSPITALS:
        hospital_id = insert_and_get_id(
            db,
            """INSERT INTO hospitals
               (name, short_name, address, district, city, phone, emergency_phone,
                opd_hours, description, highlights, total_beds, available_beds,
                icu_total, icu_available)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                h["name"], h["short_name"], h["address"], h["district"], h["city"],
                h["phone"], h["emergency_phone"], h["opd_hours"], h["description"],
                json.dumps(h["highlights"]), h["total_beds"], h["available_beds"],
                h["icu_total"], h["icu_available"],
            ),
        )
        hospital_ids.append(hospital_id)

    doctor_ids = []
    for i, (name, dep_name, h_index, qualification, years, room, avg_minutes) in enumerate(DOCTORS):
        languages = LANGUAGES[i % len(LANGUAGES)]
        bio = (
            f"{name} is a senior {dep_name} specialist with {years} years of experience "
            f"in government healthcare. They focus on accessible, evidence-based care and "
            f"see patients at {HOSPITALS[h_index]['short_name']}."
        )
        doctor_id = insert_and_get_id(
            db,
            """INSERT INTO doctors
               (name, department_id, hospital_id, qualification, experience_years,
                languages, bio, room_no, phone, email, current_status, avg_minutes,
                is_active, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'available', ?, 1, ?)""",
            (
                name, dep_ids[dep_name], hospital_ids[h_index], qualification, years,
                languages, bio, room, f"044-4000 {2100 + i}", _email_for(name),
                avg_minutes, now,
            ),
        )
        doctor_ids.append(doctor_id)

        # Standard OPD: Monday–Friday. Some doctors also run a Saturday clinic.
        days = [0, 1, 2, 3, 4]
        if i % 2 == 0:
            days.append(5)
        start, end, max_tokens = "09:00", "13:00", 30 + (i % 4) * 5
        for day in days:
            db.execute(
                """INSERT INTO schedules (doctor_id, day_of_week, start_time, end_time, max_tokens, room_no)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (doctor_id, day, start, end, max_tokens, room),
            )

        # A few doctors run a Sunday emergency OPD so the demo stays lively.
        if i in {0, 1, 3, 8, 14, 20, 25, 28}:
            db.execute(
                """INSERT INTO schedules (doctor_id, day_of_week, start_time, end_time, max_tokens, room_no)
                   VALUES (?, 6, '09:00', '12:00', 20, ?)""",
                (doctor_id, room),
            )

    # Demo staff accounts -----------------------------------------------------
    db.execute(
        """INSERT INTO users (name, email, phone, password_hash, role, doctor_id, created_at)
           VALUES (?, ?, ?, ?, 'admin', NULL, ?)""",
        ("State Health Administrator", "admin@caresetu.gov.in", "90000 10001",
         generate_password_hash("Admin@123"), now),
    )

    for email, doctor_index in DOCTOR_LOGIN_DOCTORS.items():
        doc_id = doctor_ids[doctor_index]
        doc = db.execute("SELECT name FROM doctors WHERE id = ?", (doc_id,)).fetchone()
        db.execute(
            """INSERT INTO users (name, email, phone, password_hash, role, doctor_id, created_at)
               VALUES (?, ?, ?, ?, 'doctor', ?, ?)""",
            (doc["name"], email, f"90000 {20000 + doctor_index}",
             generate_password_hash("Doctor@123"), doc_id, now),
        )

    patient_ids = []
    for idx, (name, email) in enumerate(DEMO_PATIENTS):
        patient_id = insert_and_get_id(
            db,
            """INSERT INTO users (name, email, phone, password_hash, role, doctor_id, created_at)
               VALUES (?, ?, ?, ?, 'patient', NULL, ?)""",
            (name, email, f"90000 {30000 + idx}", generate_password_hash("Patient@123"), now),
        )
        patient_ids.append(patient_id)

    # Profile refinements for the showcase doctor account --------------------
    db.execute(
        """UPDATE doctors SET current_status = 'on_break' WHERE id = ?""",
        (doctor_ids[29],),
    )
    db.execute(
        """UPDATE doctors SET current_status = 'on_leave' WHERE id = ?""",
        (doctor_ids[30],),
    )

    # Past visit history for the demo patient --------------------------------
    today = date.today()
    demo_patient = patient_ids[0]
    past_visits = [
        (doctor_ids[1], today - timedelta(days=9), "Follow-up for high blood pressure", 4),
        (doctor_ids[4], today - timedelta(days=24), "Antenatal check-up", 7),
        (doctor_ids[0], today - timedelta(days=46), "Fever and body ache", 3),
    ]
    for doc_id, when, reason, token in past_visits:
        hospital_id = db.execute(
            "SELECT hospital_id FROM doctors WHERE id = ?", (doc_id,)
        ).fetchone()["hospital_id"]
        db.execute(
            """INSERT INTO appointments
               (doctor_id, hospital_id, patient_id, appointment_date, token_no, status,
                reason, created_at, checked_in_at, started_at, completed_at)
               VALUES (?, ?, ?, ?, ?, 'completed', ?, ?, ?, ?, ?)""",
            (doc_id, hospital_id, demo_patient, str(when), token, reason, now,
             f"{when}T09:20:00", f"{when}T09:35:00", f"{when}T09:48:00"),
        )

    # One upcoming appointment for the demo patient --------------------------
    future_date = today + timedelta(days=2)
    for _ in range(7):
        if future_date.weekday() in (0, 1, 2, 3, 4):
            break
        future_date += timedelta(days=1)
    future_doc = doctor_ids[0]
    hospital_id = db.execute(
        "SELECT hospital_id FROM doctors WHERE id = ?", (future_doc,)
    ).fetchone()["hospital_id"]
    # Make sure the chosen doctor is scheduled that weekday.
    if not db.execute(
        "SELECT 1 FROM schedules WHERE doctor_id = ? AND day_of_week = ?",
        (future_doc, future_date.weekday()),
    ).fetchone():
        future_doc = doctor_ids[1]
        hospital_id = db.execute(
            "SELECT hospital_id FROM doctors WHERE id = ?", (future_doc,)
        ).fetchone()["hospital_id"]
    db.execute(
        """INSERT INTO appointments
           (doctor_id, hospital_id, patient_id, appointment_date, token_no, status,
            reason, created_at)
           VALUES (?, ?, ?, ?, 1, 'booked', ?, ?)""",
        (future_doc, hospital_id, demo_patient, str(future_date),
         "Routine follow-up and BP review", now),
    )

    populate_today(db, rng)
    db.commit()


def populate_today(db, rng=None):
    """Create a lively simulated OPD queue for today when none exists."""
    rng = rng or random.Random()
    today = date.today()
    today_str = str(today)
    existing = db.execute(
        "SELECT COUNT(*) AS c FROM appointments WHERE appointment_date = ?", (today_str,)
    ).fetchone()["c"]
    if existing:
        return

    patients = db.execute("SELECT id, name FROM users WHERE role = 'patient'").fetchall()
    if not patients:
        return
    demo_patient = db.execute(
        "SELECT id FROM users WHERE email = 'patient@caresetu.gov.in'"
    ).fetchone()

    doctors = db.execute(
        """SELECT d.id, d.name, d.department_id, d.hospital_id, d.avg_minutes,
                  dep.name AS department, MIN(s.start_time) AS start_time,
                  MIN(s.max_tokens) AS max_tokens
           FROM doctors d
           JOIN departments dep ON dep.id = d.department_id
           JOIN schedules s ON s.doctor_id = d.id AND s.day_of_week = ?
           WHERE d.is_active = 1 AND d.current_status != 'on_leave'
           GROUP BY d.id, dep.name
           ORDER BY d.id""",
        (today.weekday(),),
    ).fetchall()

    now = _now()
    for doc in doctors:
        capacity = doc["max_tokens"] or 30
        n = min(capacity, rng.randint(5, 11))
        completed_count = rng.randint(1, max(1, n - 4))
        statuses = ["completed"] * completed_count
        if n - completed_count >= 3 and rng.random() < 0.35:
            statuses[-1] = "no_show"
        statuses.append("in_consultation")
        if n - completed_count > 1:
            statuses.append("checked_in")
        while len(statuses) < n:
            statuses.append("booked")
        statuses = statuses[:n]

        reasons = REASONS.get(doc["department"], ["General consultation"])
        eligible = [p for p in patients if not demo_patient or p["id"] != demo_patient["id"]]
        for token, status in enumerate(statuses, start=1):
            patient = rng.choice(eligible)
            reason = rng.choice(reasons)
            created = f"{today_str}T08:{10 + token:02d}:00"
            checked = started = completed = None
            if status in ("checked_in", "in_consultation", "completed"):
                checked = f"{today_str}T09:{min(59, 5 + token * 3):02d}:00"
            if status in ("in_consultation", "completed"):
                started = f"{today_str}T09:{min(59, 12 + token * 3):02d}:00"
            if status == "completed":
                completed = f"{today_str}T09:{min(59, 22 + token * 3):02d}:00"
            db.execute(
                """INSERT INTO appointments
                   (doctor_id, hospital_id, patient_id, appointment_date, token_no,
                    status, reason, created_at, checked_in_at, started_at, completed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (doc["id"], doc["hospital_id"], patient["id"], today_str, token,
                 status, reason, created, checked, started, completed),
            )

        if any(s == "in_consultation" for s in statuses):
            db.execute(
                "UPDATE doctors SET current_status = 'busy' WHERE id = ?", (doc["id"],)
            )

    # Give the demo patient a live visit so "My visits" has something to show.
    if demo_patient:
        already = db.execute(
            """SELECT 1 FROM appointments
               WHERE patient_id = ? AND appointment_date = ?""",
            (demo_patient["id"], today_str),
        ).fetchone()
        if not already:
            slot = db.execute(
                """SELECT id FROM appointments
                   WHERE appointment_date = ? AND status = 'booked'
                   ORDER BY doctor_id, token_no LIMIT 1""",
                (today_str,),
            ).fetchone()
            if slot:
                db.execute(
                    """UPDATE appointments
                       SET patient_id = ?, reason = 'Recurring fever and fatigue'
                       WHERE id = ?""",
                    (demo_patient["id"], slot["id"]),
                )

    db.commit()
