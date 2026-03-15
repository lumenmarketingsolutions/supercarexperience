from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import os, sqlite3, datetime

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "supercar-exp-2026")

DB_PATH = os.path.join(os.path.dirname(__file__), "leads.db")
ADMIN_PIN = "112501"

def init_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            answers TEXT,
            created_at TEXT NOT NULL
        )
    """)
    con.execute("""
        CREATE TABLE IF NOT EXISTS page_views (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            time_on_page REAL DEFAULT 0
        )
    """)
    con.commit()
    con.close()

init_db()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/submit", methods=["POST"])
def submit_lead():
    data = request.get_json()
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    email = (data.get("email") or "").strip()
    answers = data.get("answers", "")
    if not name or not phone:
        return jsonify({"ok": False, "error": "Name and phone required"})
    con = sqlite3.connect(DB_PATH)
    con.execute(
        "INSERT INTO leads (name, phone, email, answers, created_at) VALUES (?, ?, ?, ?, ?)",
        (name, phone, email, answers, datetime.datetime.utcnow().isoformat()),
    )
    con.commit()
    con.close()
    return jsonify({"ok": True})

import uuid

@app.route("/t/view", methods=["POST"])
def track_view():
    sid = str(uuid.uuid4())
    con = sqlite3.connect(DB_PATH)
    con.execute(
        "INSERT INTO page_views (session_id, timestamp, time_on_page) VALUES (?, ?, 0)",
        (sid, datetime.datetime.utcnow().isoformat()),
    )
    con.commit()
    con.close()
    return jsonify({"sid": sid})

@app.route("/t/ping", methods=["POST"])
def track_ping():
    data = request.get_json()
    sid = data.get("sid", "")
    seconds = data.get("t", 0)
    if sid and isinstance(seconds, (int, float)) and seconds > 0:
        con = sqlite3.connect(DB_PATH)
        con.execute(
            "UPDATE page_views SET time_on_page = ? WHERE session_id = ?",
            (min(seconds, 1800), sid),
        )
        con.commit()
        con.close()
    return jsonify({"ok": True})

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        pin = (request.form.get("pin") or "").strip()
        if pin == ADMIN_PIN:
            session["admin_auth"] = True
            return redirect(url_for("admin"))
        return render_template("admin.html", error=True, authed=False, leads=[])
    if not session.get("admin_auth"):
        return render_template("admin.html", authed=False, leads=[], error=False)
    con = sqlite3.connect(DB_PATH)
    rows = con.execute("SELECT name, phone, email, answers, created_at FROM leads ORDER BY id DESC").fetchall()
    total_views = con.execute("SELECT COUNT(*) FROM page_views").fetchone()[0]
    avg_time = con.execute("SELECT AVG(time_on_page) FROM page_views WHERE time_on_page > 0").fetchone()[0] or 0
    con.close()
    leads = [{"name": r[0], "phone": r[1], "email": r[2], "answers": r[3], "date": r[4][:10]} for r in rows]
    return render_template("admin.html", authed=True, leads=leads, error=False,
                           total_views=total_views, avg_time=round(avg_time, 1))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
