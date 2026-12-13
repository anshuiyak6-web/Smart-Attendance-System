import sqlite3
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS admin(admin_id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS students(student_id INTEGER PRIMARY KEY, name TEXT NOT NULL, roll_number TEXT UNIQUE NOT NULL, department TEXT NOT NULL, semester INTEGER NOT NULL, email TEXT NOT NULL, dob TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS face_embeddings(embedding_id INTEGER PRIMARY KEY,
  student_id INTEGER NOT NULL REFERENCES students ON DELETE CASCADE, embedding_data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS attendance(attendance_id INTEGER PRIMARY KEY,
  student_id INTEGER NOT NULL REFERENCES students ON DELETE CASCADE, date TEXT, time TEXT, session_id TEXT,
  status TEXT DEFAULT 'Present', UNIQUE(student_id, date, session_id));
"""

def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DB_PATH"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

def init(app):
    with app.app_context():
        db().executescript(SCHEMA)

    @app.teardown_appcontext
    def close(_error):
        connection = g.pop("db", None)
        if connection:
            connection.close()
