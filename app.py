import csv, io, json, os, secrets, sqlite3
from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo

import click
from flask import (Flask, Response, abort, flash, jsonify, redirect,
                   render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from config import BASE_DIR, Config
from face_recognition.engine import FaceEngine, best_match
from services import db as database
from services.db import db

def create_app(config_object=Config, engine=None):
    app = Flask(__name__)
    app.config.from_object(config_object)
    app.config.setdefault("DB_PATH", str(BASE_DIR / "database" / "attendance.db"))
    app.config.setdefault("MATCH_THRESHOLD", float(os.getenv("MATCH_THRESHOLD", "0.55")))
    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("Set SECRET_KEY in the .env file.")
    database.init(app)
    holder = {"engine": engine}

    def face():
        if holder["engine"] is None:
            holder["engine"] = FaceEngine()
        return holder["engine"]

    def now():
        return datetime.now(ZoneInfo(app.config["TIMEZONE"]))

    def csrf_token():
        return session.setdefault("csrf", secrets.token_hex(16))
    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf")
            if not sent or sent != session.get("csrf"):
                abort(400, "Session expired. Reload the page.")

    def admin_only(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "admin" not in session:
                return redirect(url_for("login"))
            return view(*args, **kwargs)
        return wrapped

    @app.cli.command("create-admin")
    @click.argument("username")
    @click.password_option()
    def create_admin(username, password):
        db().execute("INSERT INTO admin(username,password_hash) VALUES(?,?)",
                     (username, generate_password_hash(password)))
        db().commit()
        click.echo("Admin created.")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            uname = request.form["username"].strip()
            pwd = request.form["password"].strip()
            row = db().execute("SELECT * FROM admin WHERE username=?", (uname,)).fetchone()
            if row and check_password_hash(row["password_hash"], pwd):
                session.clear()
                session["admin"] = row["admin_id"]
                return redirect(url_for("dashboard"))
            student = db().execute("SELECT * FROM students WHERE roll_number=? AND dob=?", (uname, pwd)).fetchone()
            if student:
                session.clear()
                session["student_id"] = student["student_id"]
                return redirect(url_for("student_portal"))
            flash("Wrong username/roll number or password/DOB.")
        return render_template("login.html")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/my-attendance")
    def student_portal():
        sid = session.get("student_id")
        if not sid:
            return redirect(url_for("login"))
        student = db().execute("SELECT * FROM students WHERE student_id=?", (sid,)).fetchone()
        rows = db().execute("SELECT date, time, session_id, status FROM attendance WHERE student_id=? ORDER BY date DESC, time DESC", (sid,)).fetchall()
        html = f"<h2>Welcome, {student['name']} ({student['roll_number']})</h2><p>Department: {student['department']} | Semester: {student['semester']} | DOB: {student['dob']}</p><table border='1' cellpadding='8'><tr><th>Date</th><th>Time</th><th>Session</th><th>Status</th></tr>"
        for r in rows:
            html += f"<tr><td>{r['date']}</td><td>{r['time']}</td><td>{r['session_id']}</td><td>{r['status']}</td></tr>"
        html += "</table><br><form method='post' action='/logout'><input type='hidden' name='csrf' value='" + csrf_token() + "'><button>Log out</button></form>"
        return html

    def records():
        date = request.args.get("date") or now().date().isoformat()
        q = f"%{request.args.get('q', '')}%"
        rows = db().execute(
            "SELECT s.roll_number,s.name,s.department,a.date,a.time,a.session_id,a.status "
            "FROM attendance a JOIN students s USING(student_id) "
            "WHERE a.date=? AND (s.name LIKE ? OR s.roll_number LIKE ? OR s.department LIKE ?) "
            "ORDER BY a.time DESC", (date, q, q, q)).fetchall()
        return date, rows

    @app.get("/")
    @admin_only
    def dashboard():
        date, rows = records()
        total = db().execute("SELECT COUNT(*) FROM students").fetchone()[0]
        present = db().execute("SELECT COUNT(DISTINCT student_id) FROM attendance WHERE date=?", (date,)).fetchone()[0]
        return render_template("dashboard.html", date=date, rows=rows, total=total, present=present,
                               percent=round(present * 100 / total) if total else 0)

    @app.get("/export")
    @admin_only
    def export():
        date, rows = records()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["Roll", "Name", "Department", "Date", "Time", "Session", "Status"])
        for row in rows:  # quote guard stops spreadsheet formula injection
            writer.writerow(["'" + v if str(v).startswith(("=", "+", "-", "@")) else v for v in row])
        return Response(out.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=attendance-{date}.csv"})

    @app.get("/students")
    @admin_only
    def students():
        return render_template("students.html", students=db().execute("SELECT * FROM students ORDER BY roll_number").fetchall())

    @app.post("/students/<int:student_id>/delete")
    @admin_only
    def delete(student_id):
        db().execute("DELETE FROM students WHERE student_id=?", (student_id,))
        db().commit()
        flash("Student, face data and attendance deleted.")
        return redirect(url_for("students"))

    @app.get("/register")
    @admin_only
    def register():
        return render_template("register.html")

    @app.post("/api/register")
    @admin_only
    def api_register():
        data = request.get_json()
        fields = [str(data.get(k, "")).strip() for k in ("name", "roll_number", "department", "semester", "email")]
        if not all(fields) or not fields[3].isdigit() or "@" not in fields[4] or not data.get("consent"):
            return jsonify(message="Fill every field correctly and tick consent."), 400
        vectors = [v for v in (face().embed(f) for f in data.get("frames", [])[:5]) if v]
        if len(vectors) < 3:
            return jsonify(message="Face not clear. Look at the camera in good light."), 400
        try:
            cursor = db().execute("INSERT INTO students(name,roll_number,department,semester,email) VALUES(?,?,?,?,?)", fields)
        except sqlite3.IntegrityError:
            return jsonify(message="This roll number is already registered."), 409
        db().executemany("INSERT INTO face_embeddings(student_id,embedding_data) VALUES(?,?)",
                         [(cursor.lastrowid, json.dumps(v)) for v in vectors])
        db().commit()
        return jsonify(message=f"{fields[0]} registered.")

    @app.get("/live")
    @admin_only
    def live():
        return render_template("live.html")

    @app.post("/api/recognize")
    @admin_only
    def recognize():
        data = request.get_json()
        vector = face().embed(data["frame"])
        if vector is None:
            return jsonify(message="No face detected.")
        known = [(r["student_id"], json.loads(r["embedding_data"])) for r in db().execute("SELECT * FROM face_embeddings")]
        student_id, score = best_match(vector, known, app.config["MATCH_THRESHOLD"])
        if student_id is None:
            return jsonify(message="Unknown Person. Attendance not marked.")
        student = db().execute("SELECT * FROM students WHERE student_id=?", (student_id,)).fetchone()
        stamp = now()
        added = db().execute("INSERT OR IGNORE INTO attendance(student_id,date,time,session_id) VALUES(?,?,?,?)",
                             (student_id, stamp.date().isoformat(), stamp.strftime("%H:%M:%S"),
                              str(data.get("session") or "General").strip()[:40])).rowcount
        db().commit()
        state = "Attendance marked" if added else "Already marked"
        return jsonify(message=f"{student['name']} ({student['roll_number']}): {state}. Similarity {score:.2f}")

    return app

if __name__ == "__main__":
    application = create_app()
    application.run(port=5000, debug=application.config["DEBUG"]) 
