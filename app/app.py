"""Clinic Appointments - CET322 course project.

A deliberately small Flask service with two pages (book a slot, daily list)
and one PostgreSQL table. All configuration comes from environment variables
so the same code runs on the VM, in Docker, on Kubernetes and in the hybrid.
"""
import os
import socket
import time
from datetime import date

import psycopg2
from psycopg2 import errors
from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)

DOCTORS = ["Dr. Amal (General)", "Dr. Karim (Dental)", "Dr. Sara (Pediatrics)"]
SLOTS = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "12:30"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS appointments (
    id      SERIAL PRIMARY KEY,
    patient TEXT NOT NULL,
    phone   TEXT,
    doctor  TEXT NOT NULL,
    day     DATE NOT NULL,
    slot    TEXT NOT NULL,
    status  TEXT NOT NULL DEFAULT 'booked',
    UNIQUE (doctor, day, slot)
)
"""


def connect():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ.get("DB_NAME", "clinic"),
        user=os.environ.get("DB_USER", "clinic"),
        password=os.environ["DB_PASSWORD"],
        connect_timeout=3,
    )


def query(sql, args=(), fetch=False):
    conn = connect()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall() if fetch else None
    finally:
        conn.close()


def init_db():
    """Create the table, waiting up to ~60 s for the database to come up."""
    for _ in range(30):
        try:
            query(SCHEMA)
            return
        except psycopg2.OperationalError:
            time.sleep(2)
    raise RuntimeError("Database not reachable - check DB_HOST and DB_PASSWORD")


PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Clinic Appointments</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;padding:0 1rem}
 table{border-collapse:collapse;width:100%} td,th{border:1px solid #ccc;padding:6px;text-align:left}
 .host{color:#777;font-size:.85rem} .msg{background:#eef6ee;padding:8px;border-radius:6px}
 form.inline{display:inline}
</style></head><body>
<h1>Clinic Appointments</h1>
<p class="host">Served by: {{ host }} (synthetic data only)</p>
{% if msg %}<p class="msg">{{ msg }}</p>{% endif %}

<h2>Book a slot</h2>
<form method="post" action="{{ url_for('book') }}">
  <p>Name <input name="patient" required> Phone <input name="phone"></p>
  <p>Doctor <select name="doctor">{% for d in doctors %}<option>{{ d }}</option>{% endfor %}</select>
     Day <input type="date" name="day" value="{{ day }}" required>
     Slot <select name="slot">{% for s in slots %}<option>{{ s }}</option>{% endfor %}</select>
     <button>Book</button></p>
</form>

<h2>Appointments on {{ day }}</h2>
<form method="get"><input type="date" name="day" value="{{ day }}"> <button>Show</button></form>
<table>
 <tr><th>Time</th><th>Doctor</th><th>Patient</th><th>Status</th><th></th></tr>
 {% for a in rows %}
 <tr><td>{{ a[3] }}</td><td>{{ a[2] }}</td><td>{{ a[1] }}</td><td>{{ a[4] }}</td>
  <td>
   <form class="inline" method="post" action="{{ url_for('set_status', appt_id=a[0]) }}">
    <input type="hidden" name="day" value="{{ day }}">
    <button name="s" value="attended">Attended</button>
    <button name="s" value="cancel">Cancel</button>
   </form>
  </td></tr>
 {% else %}
 <tr><td colspan="5">No appointments.</td></tr>
 {% endfor %}
</table>
</body></html>"""


@app.get("/")
def index():
    day = request.args.get("day") or date.today().isoformat()
    rows = query(
        "SELECT id, patient, doctor, slot, status FROM appointments "
        "WHERE day = %s ORDER BY slot, doctor",
        (day,),
        fetch=True,
    )
    return render_template_string(
        PAGE, rows=rows, day=day, doctors=DOCTORS, slots=SLOTS,
        host=socket.gethostname(), msg=request.args.get("msg"),
    )


@app.post("/book")
def book():
    f = request.form
    try:
        query(
            "INSERT INTO appointments (patient, phone, doctor, day, slot) "
            "VALUES (%s, %s, %s, %s, %s)",
            (f["patient"], f.get("phone"), f["doctor"], f["day"], f["slot"]),
        )
        msg = "Booked."
    except errors.UniqueViolation:
        msg = "That slot is already taken for this doctor."
    return redirect(url_for("index", day=f["day"], msg=msg))


@app.post("/appointments/<int:appt_id>")
def set_status(appt_id):
    if request.form.get("s") == "cancel":
        query("DELETE FROM appointments WHERE id = %s", (appt_id,))
    else:
        query("UPDATE appointments SET status = 'attended' WHERE id = %s", (appt_id,))
    return redirect(url_for("index", day=request.form.get("day")))


@app.get("/health")
def health():
    query("SELECT 1")
    return {"status": "ok", "host": socket.gethostname()}


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
