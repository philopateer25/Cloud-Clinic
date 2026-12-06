import hmac
import os
import socket
from datetime import date
from functools import wraps
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, jsonify, redirect, render_template, request, session, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "careslot-demo-session-key")

ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "cloud")

TIME_SLOTS = [
    "09:00", "09:30", "10:00", "10:30",
    "11:00", "11:30", "12:00", "13:00",
    "13:30", "14:00", "14:30", "15:00",
]

DEPARTMENTS = [
    "General Medicine - Dr. Karim",
    "Pediatrics - Dr. Mona",
    "Cardiology - Dr. Tarek",
    "Dermatology - Dr. Salma",
]

STATUSES = ["Scheduled", "Checked-In", "Completed"]


def get_db_config():
    """Read PostgreSQL connection settings from environment variables."""
    return {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": int(os.environ.get("DB_PORT", "5432")),
        "dbname": os.environ.get("DB_NAME", "clinic_db"),
        "user": os.environ.get("DB_USER", "clinic_user"),
        "password": os.environ.get("DB_PASSWORD", "clinic_pass"),
        "connect_timeout": 5,
    }


def get_connection():
    """Open a new PostgreSQL connection."""
    return psycopg2.connect(**get_db_config(), cursor_factory=RealDictCursor)


def init_db():
    """Create appointments table if missing and seed synthetic demo records once."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS appointments (
                    id SERIAL PRIMARY KEY,
                    patient_name VARCHAR(120) NOT NULL,
                    department VARCHAR(120) NOT NULL,
                    appointment_date DATE NOT NULL,
                    time_slot VARCHAR(10) NOT NULL,
                    reason VARCHAR(200) DEFAULT '',
                    status VARCHAR(20) NOT NULL DEFAULT 'Scheduled',
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (department, appointment_date, time_slot)
                );
                """
            )
            cur.execute("SELECT COUNT(*) AS cnt FROM appointments;")
            if cur.fetchone()["cnt"] == 0:
                today = date.today().isoformat()
                seed_rows = [
                    ("Demo Patient A-01", "General Medicine - Dr. Karim", today, "09:00", "Routine annual checkup", "Checked-In"),
                    ("Demo Patient B-02", "Pediatrics - Dr. Mona", today, "09:30", "Follow-up consultation", "Scheduled"),
                    ("Demo Patient C-03", "Cardiology - Dr. Tarek", today, "10:30", "Blood pressure review", "Scheduled"),
                    ("Demo Patient D-04", "Dermatology - Dr. Salma", today, "11:00", "Skin allergy screening", "Completed"),
                ]
                cur.executemany(
                    """
                    INSERT INTO appointments
                        (patient_name, department, appointment_date, time_slot, reason, status)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT DO NOTHING;
                    """,
                    seed_rows,
                )
        conn.commit()


def admin_required(view):
    """Redirect unauthenticated visitors to the Clinic Admin login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("login", err="Please sign in as Clinic Admin to view the daily list."))
        return view(*args, **kwargs)
    return wrapped


@app.route("/health")
def health():
    """Return service and database connectivity status for health probes."""
    hostname = socket.gethostname()
    db_host = get_db_config()["host"]
    try:
        init_db()
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS total FROM appointments;")
                total = cur.fetchone()["total"]
        return jsonify({
            "status": "healthy",
            "hostname": hostname,
            "db_host": db_host,
            "total_appointments": total,
        }), 200
    except Exception as exc:
        return jsonify({
            "status": "unhealthy",
            "hostname": hostname,
            "db_host": db_host,
            "error": str(exc),
        }), 503


@app.route("/", methods=["GET"])
def index():
    """Render public patient time-slot booking page."""
    selected_date = request.args.get("date") or date.today().isoformat()
    message = request.args.get("msg", "")
    error = request.args.get("err", "")
    db_error = None

    try:
        init_db()
    except Exception as exc:
        db_error = str(exc)

    return render_template(
        "index.html",
        selected_date=selected_date,
        departments=DEPARTMENTS,
        time_slots=TIME_SLOTS,
        message=message,
        error=error,
        db_error=db_error,
        db_host=get_db_config()["host"],
        is_admin=bool(session.get("is_admin")),
    )


@app.route("/book", methods=["POST"])
def book():
    """Public endpoint for patients to book a synthetic clinic time slot."""
    patient_name = (request.form.get("patient_name") or "").strip()
    department = (request.form.get("department") or "").strip()
    appointment_date = (request.form.get("appointment_date") or date.today().isoformat()).strip()
    time_slot = (request.form.get("time_slot") or "").strip()
    reason = (request.form.get("reason") or "").strip()

    if not patient_name or department not in DEPARTMENTS or time_slot not in TIME_SLOTS:
        return redirect(url_for("index", date=appointment_date, err="Please provide a valid name, department, and time slot."))

    try:
        init_db()
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO appointments (patient_name, department, appointment_date, time_slot, reason)
                    VALUES (%s, %s, %s, %s, %s);
                    """,
                    (patient_name, department, appointment_date, time_slot, reason),
                )
            conn.commit()
        return redirect(url_for("index", date=appointment_date, msg=f"Booked {time_slot} ({department}) for {patient_name}."))
    except psycopg2.IntegrityError:
        return redirect(url_for("index", date=appointment_date, err=f"Slot {time_slot} in {department} is already booked on {appointment_date}."))
    except Exception as exc:
        return redirect(url_for("index", date=appointment_date, err=f"Database error: {exc}"))


@app.route("/login", methods=["GET", "POST"])
def login():
    """Clinic Admin login page and session authentication."""
    if session.get("is_admin"):
        return redirect(url_for("admin_dashboard"))

    error = request.args.get("err", "")
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if hmac.compare_digest(username, ADMIN_USER) and hmac.compare_digest(password, ADMIN_PASSWORD):
            session["is_admin"] = True
            session["admin_user"] = username
            return redirect(url_for("admin_dashboard"))
        error = "Invalid Clinic Admin username or password."

    return render_template("login.html", error=error)


@app.route("/logout", methods=["POST"])
def logout():
    """Sign out of the Clinic Admin session."""
    session.clear()
    return redirect(url_for("index", msg="Signed out of Clinic Admin."))


@app.route("/admin", methods=["GET"])
@admin_required
def admin_dashboard():
    """Render Clinic Admin daily appointment list and controls."""
    selected_date = request.args.get("date") or date.today().isoformat()
    message = request.args.get("msg", "")
    error = request.args.get("err", "")
    appointments = []
    db_error = None

    try:
        init_db()
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, patient_name, department,
                           TO_CHAR(appointment_date, 'YYYY-MM-DD') AS appointment_date,
                           time_slot, reason, status
                    FROM appointments
                    WHERE appointment_date = %s
                    ORDER BY time_slot ASC, department ASC;
                    """,
                    (selected_date,),
                )
                appointments = cur.fetchall()
    except Exception as exc:
        db_error = str(exc)

    counts = {
        "total": len(appointments),
        "scheduled": sum(1 for a in appointments if a["status"] == "Scheduled"),
        "checked_in": sum(1 for a in appointments if a["status"] == "Checked-In"),
        "completed": sum(1 for a in appointments if a["status"] == "Completed"),
    }

    return render_template(
        "admin.html",
        selected_date=selected_date,
        appointments=appointments,
        statuses=STATUSES,
        counts=counts,
        message=message,
        error=error,
        db_error=db_error,
        db_host=get_db_config()["host"],
        admin_user=session.get("admin_user", ADMIN_USER),
    )


@app.route("/appointments/<int:appt_id>/status", methods=["POST"])
@admin_required
def update_status(appt_id):
    """Update appointment status from the Clinic Admin daily list."""
    new_status = request.form.get("status", "Scheduled")
    selected_date = request.form.get("date") or date.today().isoformat()
    if new_status not in STATUSES:
        return redirect(url_for("admin_dashboard", date=selected_date, err="Invalid status value."))

    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE appointments SET status = %s WHERE id = %s;",
                    (new_status, appt_id),
                )
            conn.commit()
        return redirect(url_for("admin_dashboard", date=selected_date, msg="Appointment status updated."))
    except Exception as exc:
        return redirect(url_for("admin_dashboard", date=selected_date, err=f"Database error: {exc}"))


@app.route("/appointments/<int:appt_id>/delete", methods=["POST"])
@admin_required
def delete_appointment(appt_id):
    """Cancel and remove an appointment from the Clinic Admin daily list."""
    selected_date = request.form.get("date") or date.today().isoformat()
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM appointments WHERE id = %s;", (appt_id,))
            conn.commit()
        return redirect(url_for("admin_dashboard", date=selected_date, msg="Appointment cancelled."))
    except Exception as exc:
        return redirect(url_for("admin_dashboard", date=selected_date, err=f"Database error: {exc}"))


@app.route("/api/appointments", methods=["GET"])
def api_list():
    """Protected JSON endpoint returning the daily clinic appointments list."""
    if not session.get("is_admin"):
        return jsonify({"error": "Clinic Admin authentication required"}), 401

    selected_date = request.args.get("date") or date.today().isoformat()
    try:
        init_db()
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, patient_name, department,
                           TO_CHAR(appointment_date, 'YYYY-MM-DD') AS appointment_date,
                           time_slot, reason, status
                    FROM appointments
                    WHERE appointment_date = %s
                    ORDER BY time_slot ASC, department ASC;
                    """,
                    (selected_date,),
                )
                rows = cur.fetchall()
        return jsonify({
            "date": selected_date,
            "appointments": rows,
        }), 200
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
