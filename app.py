import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
import requests
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key")
DB = os.path.join(os.path.dirname(__file__), "predictx.db")

WHATSAPP = "255768018771"
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "change-me")

FOOTBALL_API_KEY = os.getenv("API_FOOTBALL_KEY", "")
BASKETBALL_API_KEY = os.getenv("API_BASKETBALL_KEY", "")
API_HOST = "v3.football.api-sports.io"
BASKETBALL_HOST = "v1.basketball.api-sports.io"

DEMO_MATCHES = [
    {"sport":"football","league":"Premier League","home":"Manchester City","away":"Liverpool","time":"20:00","prediction":"Over 1.5 Goals","confidence":87,"odds":"1.28"},
    {"sport":"football","league":"La Liga","home":"Barcelona","away":"Real Madrid","time":"21:00","prediction":"Over 2.5 Goals","confidence":79,"odds":"1.72"},
    {"sport":"football","league":"Serie A","home":"Inter Milan","away":"AC Milan","time":"19:45","prediction":"1X","confidence":82,"odds":"1.36"},
    {"sport":"basketball","league":"NBA","home":"Lakers","away":"Warriors","time":"03:00","prediction":"Over 215.5","confidence":81,"odds":"1.84"},
    {"sport":"basketball","league":"NBA","home":"Celtics","away":"Bucks","time":"02:30","prediction":"Celtics Win","confidence":85,"odds":"1.55"},
]

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    con = db()
    con.execute("""CREATE TABLE IF NOT EXISTS predictions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sport TEXT, league TEXT, home TEXT, away TEXT, match_date TEXT,
        prediction TEXT, confidence INTEGER, odds TEXT, notes TEXT
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS payments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, phone TEXT, method TEXT, amount TEXT,
        reference TEXT, status TEXT DEFAULT 'pending', created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS settings(
        key TEXT PRIMARY KEY, value TEXT
    )""")
    con.commit()
    con.close()

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

def api_get(host, key, endpoint, params=None):
    if not key:
        return None, "API key not configured"
    try:
        r = requests.get(
            f"https://{host}/{endpoint}",
            headers={"x-apisports-key": key},
            params=params or {},
            timeout=10
        )
        r.raise_for_status()
        return r.json(), None
    except requests.RequestException as e:
        return None, str(e)

def normalize_football_live(data):
    output = []
    for item in (data or {}).get("response", []):
        f, teams, goals = item.get("fixture", {}), item.get("teams", {}), item.get("goals", {})
        status = f.get("status", {})
        output.append({
            "sport":"football",
            "league":item.get("league",{}).get("name","Football"),
            "home":teams.get("home",{}).get("name","Home"),
            "away":teams.get("away",{}).get("name","Away"),
            "home_score":goals.get("home",0),
            "away_score":goals.get("away",0),
            "minute":status.get("elapsed"),
            "status":status.get("long","Live")
        })
    return output

def normalize_basketball_live(data):
    output = []
    for item in (data or {}).get("response", []):
        teams = item.get("teams", {})
        scores = item.get("scores", {})
        output.append({
            "sport":"basketball",
            "league":item.get("league",{}).get("name","Basketball"),
            "home":teams.get("home",{}).get("name","Home"),
            "away":teams.get("away",{}).get("name","Away"),
            "home_score":scores.get("home",{}).get("total",0),
            "away_score":scores.get("away",{}).get("total",0),
            "minute":None,
            "status":item.get("status",{}).get("long","Live")
        })
    return output

def get_live():
    football, _ = api_get(API_HOST, FOOTBALL_API_KEY, "fixtures", {"live":"all"})
    basketball, _ = api_get(BASKETBALL_HOST, BASKETBALL_API_KEY, "games", {"live":"all"})
    return normalize_football_live(football) + normalize_basketball_live(basketball)

@app.context_processor
def globals():
    return {"whatsapp": WHATSAPP}

@app.route("/")
def home():
    return render_template("home.html", title="Home")

@app.route("/live")
def live():
    matches = get_live()
    return render_template("live.html", title="Live Matches", matches=matches)

@app.route("/football")
def football():
    return render_template("sport.html", title="Football", sport="football",
                           matches=[m for m in DEMO_MATCHES if m["sport"]=="football"])

@app.route("/basketball")
def basketball():
    return render_template("sport.html", title="Basketball", sport="basketball",
                           matches=[m for m in DEMO_MATCHES if m["sport"]=="basketball"])

@app.route("/predictions")
def predictions():
    con = db()
    rows = con.execute("SELECT * FROM predictions ORDER BY id DESC").fetchall()
    con.close()
    custom = [dict(x) for x in rows]
    return render_template("predictions.html", title="Predictions", matches=custom)

@app.route("/payment", methods=["GET","POST"])
def payment():
    if request.method == "POST":
        con = db()
        con.execute("""INSERT INTO payments(name,phone,method,amount,reference)
                       VALUES(?,?,?,?,?)""", (
            request.form["name"], request.form["phone"], request.form["method"],
            request.form["amount"], request.form["reference"]
        ))
        con.commit(); con.close()
        flash("Payment submitted. An admin will verify your reference.", "success")
        return redirect(url_for("payment"))
    return render_template("payment.html", title="Payment")

@app.route("/api/live")
def api_live():
    return jsonify(get_live())

@app.route("/admin/login", methods=["GET","POST"])
def admin_login():
    if request.method == "POST":
        if request.form["username"] == ADMIN_USER and request.form["password"] == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Invalid login.", "error")
    return render_template("admin_login.html", title="Admin Login")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin", methods=["GET","POST"])
@admin_required
def admin():
    con = db()
    if request.method == "POST":
        con.execute("""INSERT INTO predictions
        (sport,league,home,away,match_date,prediction,confidence,odds,notes)
        VALUES(?,?,?,?,?,?,?,?,?)""", (
            request.form["sport"], request.form["league"], request.form["home"],
            request.form["away"], request.form["match_date"], request.form["prediction"],
            int(request.form["confidence"]), request.form["odds"], request.form["notes"]
        ))
        con.commit()
        flash("Prediction added.", "success")
    predictions = con.execute("SELECT * FROM predictions ORDER BY id DESC").fetchall()
    payments = con.execute("SELECT * FROM payments ORDER BY id DESC").fetchall()
    con.close()
    return render_template("admin.html", title="Admin", predictions=predictions, payments=payments)

@app.post("/admin/payment/<int:payment_id>/<action>")
@admin_required
def payment_action(payment_id, action):
    status = "approved" if action == "approve" else "rejected"
    con = db()
    con.execute("UPDATE payments SET status=? WHERE id=?", (status, payment_id))
    con.commit(); con.close()
    return redirect(url_for("admin"))

@app.post("/admin/delete/<int:prediction_id>")
@admin_required
def delete_prediction(prediction_id):
    con = db()
    con.execute("DELETE FROM predictions WHERE id=?", (prediction_id,))
    con.commit(); con.close()
    return redirect(url_for("admin"))

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=False)
