"""Insert synthetic (fake) appointments for today. No real patient data."""
from datetime import date

import app as clinic

FAKE = [
    ("Patient A", "0100-000-0001", clinic.DOCTORS[0], "09:00"),
    ("Patient B", "0100-000-0002", clinic.DOCTORS[0], "09:30"),
    ("Patient C", "0100-000-0003", clinic.DOCTORS[1], "10:00"),
    ("Patient D", "0100-000-0004", clinic.DOCTORS[2], "10:30"),
    ("Patient E", "0100-000-0005", clinic.DOCTORS[1], "11:00"),
]

today = date.today().isoformat()
for patient, phone, doctor, slot in FAKE:
    clinic.query(
        "INSERT INTO appointments (patient, phone, doctor, day, slot) "
        "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
        (patient, phone, doctor, today, slot),
    )
print(f"Seeded {len(FAKE)} synthetic appointments for {today}")
