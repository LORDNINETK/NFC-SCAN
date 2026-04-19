from flask import Flask, request, redirect, session, send_file
from flask_socketio import SocketIO
from datetime import datetime
import sqlite3
import os
import requests

app = Flask(__name__)
# For development only: use a real secret in production (os.environ or secrets manager)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-me")

PHILSMS_API_KEY = "2510|5K7rOUFKJ5cOiof7dEdROzuc0UHE2cJpPALMQ2FC51937b4d"

def send_sms(number, message):
    url = "https://dashboard.philsms.com/api/v3/sms/send"

    headers = {
        "Authorization": "Bearer " + PHILSMS_API_KEY,
        "Accept": "application/json",
        "Content-Type": "application/json"
    }

    payload = {
        "recipient": number,
        "message": message,
        "sender_id": "PhilSMS",
        "type": "plain"
    }

    try:
        response = requests.post(url, json=payload, headers=headers)

        print("STATUS:", response.status_code)
        print("RESPONSE:", response.text)

    except Exception as e:
        print("SMS ERROR:", e)


    

import csv
import shutil
import calendar
from openpyxl import Workbook
from werkzeug.utils import secure_filename


def compute_hours(time_in, time_out):
    fmt = "%I:%M %p"
    t1 = datetime.strptime(time_in, fmt)
    t2 = datetime.strptime(time_out, fmt)
    diff = t2 - t1
    return round(diff.total_seconds() / 3600, 2)


app.secret_key = "supersecretkey"



# 🔥 ADD SOCKETIO
socketio = SocketIO(app, async_mode="threading")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "system.db")
CSV_FILE = os.path.join(BASE_DIR, "attendance.csv")
PHOTO_FOLDER = os.path.join(BASE_DIR, "static/photos")
TEMP_FOLDER = os.path.join(BASE_DIR, "static/temp")
UPLOAD_FOLDER = "static/uploads"

# Create folders
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PHOTO_FOLDER, exist_ok=True)
os.makedirs(TEMP_FOLDER, exist_ok=True)

# Now set config
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ================= DATABASE =================
def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

 # ================= STUDENTS =================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        uid TEXT UNIQUE,
        student_number TEXT,
        section TEXT,
        photo TEXT,
        parent_mobile TEXT
    )
    """)

    # ================= USERS =================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT,
        role TEXT
    )
    """)

    # ================= DAY SETTINGS =================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS day_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT UNIQUE,
        type TEXT
    )
    """)

    # ================= BACKUP LOG TABLE =================
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS backup_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT,
        action TEXT,
        performed_by TEXT,
        timestamp TEXT
    )
    """)

    # ================= DEFAULT USERS =================
    cursor.execute("""
        INSERT OR IGNORE INTO users (id, username, password, role)
        VALUES (1,'admin','1234','ADMIN')
    """)

    cursor.execute("""
        INSERT OR IGNORE INTO users (id, username, password, role)
        VALUES (3,'subadmin','5678','SUBADMIN')
    """)

    conn.commit()
    conn.close()

init_db()


# ================= AUTH DECORATORS =================
from functools import wraps

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "username" not in session:
            return redirect("/")
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        role = session.get("role")

        if role not in ["ADMIN", "SUBADMIN"]:
            return redirect("/register")

        return f(*args, **kwargs)
    return decorated

# =================MANAGE DAY SETTINGS =================
@app.route("/admin_day_settings", methods=["GET", "POST"])
@admin_required
def admin_day_settings():

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    if request.method == "POST":
        date = request.form["date"]
        day_type = request.form["type"]

        cursor.execute("""
        INSERT OR REPLACE INTO day_settings (date, type)
        VALUES (?, ?)
        """, (date, day_type))

        conn.commit()

    cursor.execute("SELECT * FROM day_settings ORDER BY date DESC")
    days = cursor.fetchall()
    conn.close()

    html = """
<div class="d-flex justify-content-center">
  <div style="max-width:500px; width:100%;">

    <h3 class="text-center mb-3">Day Settings (Admin)</h3>

    <form method="POST">

        <label>Date:</label>
        <input type="date" name="date" class="form-control mb-2" required>

        <label>Type:</label>
        <select name="type" class="form-control mb-3">
            <option value="REGULAR">Regular Day</option>
            <option value="SPECIAL">Special Day</option>
            <option value="HOLIDAY">Holiday</option>
        </select>

        <button class="btn btn-primary w-100">Save</button>

    </form>

    <hr>

    <h5 class="text-center">Existing Settings</h5>

    <table class='table table-bordered text-center'>
    <tr><th>Date</th><th>Type</th></tr>
    """

    for d in days:
        color = {
            "REGULAR": "green",
            "SPECIAL": "orange",
            "HOLIDAY": "red"
        }.get(d[2], "black")

        html += f"""
        <tr>
            <td>{d[1]}</td>
            <td style='color:{color};font-weight:bold;'>{d[2]}</td>
        </tr>
        """

    html += """
    </table>

  </div>
</div>
"""

    return layout(html)

# ================= UTIL =================
# Paste this into server2.py to replace your existing layout and helpers.
import html
from flask import request, session

def nav_link(path, label, icon, current_path, extra_classes=""):
    """Return a safe nav anchor with active class when path matches current_path."""
    active = "active" if current_path == path else ""
    classes = f"btn-pill {active} {extra_classes}".strip()
    return f'<a href="{html.escape(path)}" class="{classes}"><i data-lucide="{html.escape(icon)}"></i><span>{html.escape(label)}</span></a>'

def render_edge_tabs(edge_all_open_tabs):
    """
    Convert edge_all_open_tabs (list of dicts) into safe HTML for the sidebar.
    Each tab dict expected keys: pageTitle, pageUrl, tabId, isCurrent (bool).
    """
    if not edge_all_open_tabs:
        return ""

    items = []
    for tab in edge_all_open_tabs:
        title = html.escape(tab.get("pageTitle", "") or "Untitled")
        url = html.escape(tab.get("pageUrl", "") or "#")
        is_current = bool(tab.get("isCurrent", False))

        classes = "btn-pill tab-item"
        if is_current:
            classes += " active"

        item_html = (
            f'<a href="{url}" class="{classes}" target="_blank" rel="noopener noreferrer" title="{title}">'
            f'<i data-lucide="globe"></i>'
            f'<span>{title}</span>'
            f'</a>'
        )
        items.append(item_html)

    return '<div class="edge-tabs" style="margin-top:12px;">' + "".join(items) + '</div>'


def layout(content, edge_all_open_tabs=None):
    """
    Safe, drop-in layout function.
    - Shows profile Offline when no session user.
    - Preserves all existing UI and features.
    """
    current_path = request.path
    tabs_html = render_edge_tabs(edge_all_open_tabs) if edge_all_open_tabs else ""

    # Build nav HTML server-side
    nav_register = nav_link("/register", "Register Student", "user-plus", current_path)
    nav_users = nav_link("/users", "Manage Users", "user", current_path)
    nav_students = nav_link("/students", "View Students", "users", current_path)
    nav_attendance = nav_link("/attendance", "Attendance", "calendar", current_path)
    nav_download = nav_link("/download_excel", "Download Excel", "download", current_path)
    nav_kiosk = nav_link("/kiosk", "Kiosk Mode", "monitor", current_path)
    nav_change_password = nav_link("/change_password", "Change Password", "key", current_path)
    nav_day_type = nav_link("/admin_day_settings", "Day Type", "calendar-days", current_path)

    # Determine profile display from session
    user_obj = session.get("user")  # expected: dict with keys like "name" and "role" if you set it on login
    if user_obj:
        display_name = html.escape(user_obj.get("name", "User"))
        role = html.escape(user_obj.get("role", "USER")).upper()
        status_text = "Online"
        status_dot_color = "#2ecc71"  # green
        avatar_letter = html.escape(display_name[:1].upper())
    else:
        display_name = "Guest"
        role = "GUEST"
        status_text = "Offline"
        status_dot_color = "#9e9e9e"  # gray
        avatar_letter = "G"

    # Template uses doubled braces for any literal { } in CSS/JS so .format() won't choke.
    template = r"""
    
<!DOCTYPE html>
<html>
<head>
    <title>Attendance System</title>

    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <script src="https://unpkg.com/lucide@latest"></script>
    <style>
        body {{ 
            margin: 0;
            font-family: Arial;
            background-image:
                linear-gradient(rgba(0,0,0,0.6), rgba(0,0,0,0.6)),
                url('/static/ecs_background.jpg');
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
            background-attachment: fixed;
        }}

        /* ===== TOPBAR ===== */
        .topbar {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-left: 250px; /* SAME as sidebar width */
            padding: 15px 25px;
        }}

        .top-left {{
            display: flex;
            align-items: center;
            gap: 15px;
        }}

/* Welcome box */
.welcome-box {{
    background: rgba(0,0,0,0.5);
    backdrop-filter: blur(8px);
    padding: 10px 15px;
    border-radius: 12px;
    color: white;
}}

.welcome-box small {{
    font-size: 12px;
    opacity: 0.7;
}}

.welcome-box h5 {{
    margin: 0;
    font-size: 16px;
    font-weight: 600;
}}

/* Date box */
.date-box {{
    display: flex;
    align-items: center;
    gap: 10px;

    background: rgba(0,0,0,0.6);
    backdrop-filter: blur(8px);
    padding: 10px 15px;
    border-radius: 12px;
    color: white;
}}

        .menu-btn {{
            background: rgba(255,255,255,0.1);
            padding: 10px;
            border-radius: 10px;
        }}

        .welcome-box small {{
            color: #ccc;
        }}

        .welcome-box h5 {{
            color: #ffd700;
            margin: 0;
        }}

/* Date box */
.date-box {{
    display: flex;
    align-items: center;
    gap: 10px;

    background: rgba(0,0,0,0.6);
    backdrop-filter: blur(8px);
    padding: 10px 15px;
    border-radius: 12px;
    color: white;
}}


        .sidebar {{
            position: fixed;
            left: 0;
            top: 0;
            width: 245px;
            height: 100%;
            background: linear-gradient(
                to bottom,
                #c9a84f 0%,
                #c9a84f 1%,          /* 🔥 LOGO AREA */
                rgba(0,0,0,0.85) 35%, /* smooth transition */
                rgba(0,0,0,0.98) 90% /* dark bottom */
    );
            padding: 20px;
            color: white;
        }}

        .sidebar img {{
            width: 180px;
            max-width: 100%;
            display: block;
            margin: auto;
            margin-bottom: 20px;
        }}

        .sidebar a {{
           display: flex;
           align-items: center;
           gap: 12px;
           padding: 14px 22px;
           margin: 0;
           border-radius: 30px;
          /* 🔥 HALF BLACK OVERLAY */
          background: transparent; /* ❌ remove per-item background */
          color: #fff !important;
          font-size: 14px;
          transition: all 0.25s ease;
          text-decoration: none;
        }}
      
        .sidebar a.logout {{
          color: #ff4d4d !important;   /* 🔴 force red text */
        }}

        .sidebar a:hover {{
           background: linear-gradient(
               90deg,
               rgba(212, 175, 55, 0.3),
               rgba(244, 208, 63, 0.4)
           );
    
            box-shadow: 0 4px 15px rgba(212, 175, 55, 0.4);
        }}

        .sidebar a.active::before {{
            content: "";
            position: absolute;
            left: 0;
            top: 8px;
            bottom: 8px;
            width: 4px;
            background: #d4af37;
            border-radius: 4px;
        }}

        .sidebar a.logout.active {{
           background: linear-gradient(
                 90deg,
                 rgba(212, 175, 55, 0.6),
                 rgba(244, 208, 63, 0.6)
           );
           color: #ff4d4d !important;
        }}


        .btn-pill {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px 18px;
            border-radius: 999px;
            text-decoration: none;
            color: #fff !important;
            font-weight: 600;
            transition: transform .18s ease, box-shadow .18s ease, background .18s ease;
            position: relative;
            overflow: hidden;
            margin-bottom: 8px;
        }}

        .btn-pill:hover,
        .btn-pill:focus {{
            transform: translateX(3px);
            box-shadow: 0 8px 22px rgba(0,0,0,0.35);
            outline: none;
        }}

        .sidebar .btn-pill {{
            background: rgba(255,255,255,0.03);
        }}

        .btn-pill.active {{
            background: linear-gradient(90deg, rgba(212,175,55,0.18), rgba(244,208,63,0.18));
            box-shadow: 0 6px 18px rgba(212,175,55,0.12);
            color: #fff !important;
        }}

        .btn-pill.active::before {{
            content: "";
            position: absolute;
            left: 8px;
            top: 8px;
            bottom: 8px;
            width: 6px;
            background: #d4af37;
            border-radius: 4px;
        }}
        
        .btn-gold,
        .btn-dark {{
           width: 100%;
}}

.form-actions {{
    display: flex;
    justify-content: center;   /* 👉 center horizontally */
    gap: 15px;
    margin-top: 20px;
}}


.form-actions .btn {{
    width: 220px;              /* 👉 control length */
    padding: 14px;
    border-radius: 12px;
    font-weight: 600;
    text-align: center;
}}

        .sidebar .logout {{
            color: #ff4d4d !important;
            background: transparent;
        }}

        .sidebar .logout.active {{
            color: #ff4d4d !important;
            background: linear-gradient(90deg, rgba(212,175,55,0.12), rgba(244,208,63,0.12));
        }}

        .main {{
            margin-left: 245px;
            margin-top: 90px;
            padding: 20px;         
        }}
        .center-page {{
            min-height: calc(100vh - 90px); /* minus topbar */
            display: flex;
            justify-content: center;
            align-items: center;
            padding-top: 20px; 
        }}

        .student-card {{
            width: 100%;
            margin-bottom: 15px;
        }}

        .content-wrapper {{
            width: 100%;
            max-width: 2200px;
        }}

        .card-box {{
            background: rgba(0,0,0,0.6);
            backdrop-filter: blur(6px);
            padding: 25px;
            border-radius: 15px;
            box-shadow: 0 8px 25px rgba(0,0,0,0.5);
            color: white;
            max-width: 400px;
            margin: auto;
        }}

        input, select {{
            background: rgba(255,255,255,0.9) !important;
            color: #000 !important;
            font-weight: 600;
        }}

        label {{
            color: #d4af37 !important;  /* 🔥 GOLD */
            font-weight: bold;
        }}

        /* 🔥 Hide scrollbar (Chrome, Edge, Safari) */
::-webkit-scrollbar {{
    display: none;
}}

/* 🔥 Hide scrollbar (Firefox) */
body {{
    scrollbar-width: none;
}}

/* 🔥 Prevent horizontal scroll just in case */
html, body {{
    overflow-x: hidden;
}}



        h1, h2, h3, h4, h5 {{
            color: #d4af37;
            font-weight: 600;
            font-size: 12px;
            letter-spacing: 0.5px;
        }}

        .logo-sub {{
            white-space: nowrap;
            font-size: 11px;
            color: #ccc;
            text-align: center;
            overflow: hidden;
            text-overflow: ellipsis;
        }}

        .edge-tabs .tab-item {{
            background: rgba(255,255,255,0.03);
            font-size: 13px;
            padding: 8px 12px;
            border-radius: 14px;
            display: flex;
            align-items: center;
            margin-bottom: 6px;
        }}

        .edge-tabs .tab-item span {{
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            max-width: 120px;
            display: inline-block;
            vertical-align: middle;
        }}

        .edge-tabs .tab-item i[data-lucide] {{
            width: 16px;
            height: 16px;
            flex: 0 0 16px;
        }}

        /* Profile block at bottom of sidebar */
        .sidebar .profile-block {{
    margin: 20px auto;           /* 🔥 center horizontally */
    padding: 14px;

    width: 90%;                  /* control width */
    justify-content: center;     /* center contents */

    border-radius: 14px;

    background: rgba(255,255,255,0.05); /* light glass */
    backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px);
    
    border: 1px solid rgba(255,255,255,0.25);

    display: flex;
    align-items: center;
    gap: 12px;
}}
        /* ================= PROFILE BLOCK ================= */
.profile-block .avatar {{
    width: 44px;
    height: 44px;
    border-radius: 50%;
    background: linear-gradient(135deg,#d4af37,#f4d03f);
    display: flex;
    align-items: center;
    justify-content: center;
    color: #111;
    font-weight: 700;
    flex: 0 0 44px;
}}

.profile-block .meta {{
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 13px;
}}

.profile-block .role {{
    background: rgba(212,175,55,0.12);
    color: #d4af37;
    padding: 2px 8px;
    border-radius: 8px;
    font-weight: 700;
    font-size: 11px;
    display: inline-block;
}}

.profile-block .status {{
    font-size: 12px;
    display: flex;
    align-items: center;
    gap: 6px;
}}

.status .dot {{
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
}}


/* ================= LOGIN (GLASS UI) ================= */
.login-glass {{
    width: 420px;
    padding: 40px 30px;

    background: rgba(255, 255, 255, 0.12);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);

    border-radius: 20px;

    border: 1.5px solid rgba(255, 255, 255, 0.35);

    box-shadow: 
        0 10px 40px rgba(0,0,0,0.6),
        inset 0 0 10px rgba(255,255,255,0.1);

    margin-top: 60px;
}}


/* ================= STUDENT CARD (GLASS) ================= */
.student-glass-card {{
    max-width: 1100px;  /* 👈 increase this */
    width: 100%;
    display: flex;
    gap: 30px;

    padding: 30px;
    border-radius: 20px;

    background: rgba(0,0,0,0.65);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);

    border: 1px solid rgba(255, 215, 0, 0.35);

    box-shadow:
        0 10px 40px rgba(0,0,0,0.7),
        inset 0 0 10px rgba(255,215,0,0.15);

    margin-bottom: 20px;
}}


/* ================= STUDENT PHOTO ================= */
.student-photo {{
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px; /* 🔥 clean spacing between image and button */
}}

button.change-photo-btn {{
    margin-left: 0;
    transform: translateX(4px); /* tweak until centered visually */
}}

.student-photo img {{
    width: 180px;              /* 🔥 bigger photo */
    height: 180px;

    border-radius: 50%;
    border: 5px solid #d4af37; /* 🔥 thicker ring */

    object-fit: cover;

    box-shadow:
        0 0 25px rgba(212,175,55,0.7),
        0 0 50px rgba(212,175,55,0.5); /* 🔥 stronger outer glow */
}}


/* ================= STUDENT INFO GRID ================= */
.student-info {{
    flex: 1;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 15px;
}}

.info-box {{
    background: rgba(255,255,255,0.05);
    border-radius: 10px;
    padding: 10px 12px;
    border: 1px solid rgba(255,255,255,0.1);
}}

.info-box label {{
    font-size: 11px;
    color: #d4af37;
    display: block;
}}

.info-box span {{
    font-size: 14px;
    color: white;
    font-weight: 600;
}}


/* ================= STUDENT ACTION BUTTONS ================= */
.student-actions {{
    display: flex;
    gap: 10px;
    margin-top: 10px;
}}

.btn-gold {{
    background: linear-gradient(135deg, #d4af37, #f4d03f);
    border: none;
    color: #000;
    transition: 0.2s;
}}

.btn-gold:hover {{
    transform: translateY(-2px);
    box-shadow: 0 6px 20px rgba(212,175,55,0.5);
}}

.btn-dark {{
    background: rgba(0,0,0,0.6);
    border: 1px solid rgba(255,255,255,0.2);
    color: white;
}}

.btn-dark:hover {{
    transform: translateY(-2px);
    background: rgba(255,255,255,0.1);
}}



.form-group {{
    margin-bottom: 12px;
}}

.form-group label {{
    font-size: 12px;
    color: #d4af37;
    margin-bottom: 4px;
    display: block;
}}

.form-box {{
    background: rgba(255,255,255,0.05); /* softer glass */
    
    border: 1px solid rgba(255,255,255,0.15); /* 🔥 thinner + transparent */

    border-radius: 14px;
    padding: 12px 14px;

    display: flex;
    align-items: center;
    gap: 10px;

    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);

    transition: all 0.25s ease;
}}

.form-box span {{
    color: #ffffff; /* FULL WHITE */
    font-weight: 700;
}}

.form-box i {{
    color: #ffffff; /* FULL WHITE icon */
}}

.form-box i,
.form-box svg {{
    flex: 0 0 20px; /* fixed icon size */
}}

.form-box input {{
    flex: 1;
    width: 100%;
    background: transparent !important;
    color: #ffffff !important; 
    border: none;
    outline: none;
}}

.form-box:hover {{
    border: 1px solid rgba(255,255,255,0.25);
}}

.form-box:focus-within {{
    border: 1px solid #d4af37; /* gold highlight */
    box-shadow: 0 0 10px rgba(212,175,55,0.4);
}}

.student-photo small {{
    color: #ffffff !important;
    opacity: 1 !important;
    font-size: 12px;
    display: block;
    margin-top: 6px;
}}

/* ===== FORCE LONG INPUT BOX ===== */
.student-form {{
    width: 100%;
}}

.form-box {{
    width: 100% !important;
}}


.form-box i,
.form-box svg {{
    color: #ffffff !important;
    stroke: #ffffff !important;  /* 🔥 important for lucide */
    opacity: 1 !important;
}}


.student-glass-card.form-style {{
    display: flex;
    align-items: center;
    justify-content: center;  /* ⭐ CENTER EVERYTHING */
    gap: 40px;
}}

.student-form {{
    width: 100%;
}}


button.change-photo-btn {{
    all: unset;

    display: inline-flex;
    align-items: center;
    justify-content: center;

    padding: 10px 22px;
    border-radius: 999px;

    border: 2px solid #d4af37;
    background: transparent;

    color: #d4af37;
    font-weight: 600;
    font-size: 14px;

    cursor: pointer;

    margin-top: 10px;        /* 🔥 GAP from photo */
    transform: translateX(6px); /* 🔥 MOVE RIGHT (adjust 4px–10px) */
}}

button.change-photo-btn:hover {{
    background: linear-gradient(135deg, #d4af37, #f4d03f);
    color: #000;
}}

.student-photo {{
    gap: 10px; /* space between image and button */
}}

/* ================= RESPONSIVE ================= */
@media (max-width: 800px) {{

    .sidebar {{
        width: 64px;
    }}

    .sidebar .btn-pill {{
        padding: 10px;
        justify-content: center;
        border-radius: 14px;
    }}

    .sidebar .logo-title,
    .sidebar .logo-sub,
    .sidebar a > span {{
        display: none;
    }}

    .main {{
        margin-left: 64px;
    }}

    .topbar {{
        left: 64px;
    }}

    /* 🔥 Stack student card on mobile */
    .student-glass-card {{
        max-width: 1200px;  /* 👈 increase this */
        width: 100%;
    }}

    .student-info {{
        grid-template-columns: 1fr;
    }}
    
    .student-glass-card.form-style {{
        display: grid;
        gap: 30px;
        align-items: center;
    }}

.student-photo.left {{
    position: absolute;
    left: 50%;
    top: 50%;
    transform: translate(-50%, -50%);
}}

.student-photo.left img {{
    margin-bottom: 10px;
    width: 120px;
    height: 120px;
    border-radius: 50%;
    border: 3px solid #d4af37;
    object-fit: cover;
    box-shadow: 0 0 20px rgba(212,175,55,0.6);
}}

.photo-btn {{
    position: relative;
    margin-top: -35px;
    margin-left: 70px;
    background: #d4af37;
    border: none;
    border-radius: 50%;
    padding: 8px;
}}

button.change-photo-btn {{
    margin-top: 12px;
    padding: 10px 18px;

    border-radius: 999px;
    border: 2px solid #d4af37;

    background: transparent !important;
    color: #d4af37 !important;

    font-weight: 600;
    font-size: 14px;

    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;

    cursor: pointer;
    transition: all 0.25s ease;
    
     box-shadow: none !important;          /* remove bootstrap glow */
}}

button.change-photo-btn:hover {{
    background: linear-gradient(135deg, #d4af37, #f4d03f) !important;
    color: #000 !important;
}}

button.change-photo-btn i {{
    width: 16px;
    height: 16px;
}}


.form-box,
.form-box span {{
    color: #ffffff !important;  /* 🔥 FORCE WHITE */
    opacity: 1 !important;      /* 🔥 REMOVE FADE */
}}

.form-box {{
    width: 100%;   /* 🔥 VERY IMPORTANT */
}}

.form-actions {{
     border: 2px solid red;
}}

.form-actions .btn {{
    flex: 1;
}}




/* ===== FINAL GLASS INPUT OVERRIDE ===== */
.update-group input,
.update-group select {{
    background: rgba(255,255,255,0.06) !important; /* transparent fill */
    border: 1px solid rgba(255,255,255,0.25) !important; /* visible border */
    color: #fff !important;

    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);

    border-radius: 14px;
    padding: 12px 14px;

    transition: all 0.25s ease;
}}

/* placeholder */
.update-group input::placeholder {{
    color: rgba(255,255,255,0.5);
}}

/* focus glow */
.update-group input:focus,
.update-group select:focus {{
    border: 1px solid #d4af37 !important;
    box-shadow: 0 0 12px rgba(212,175,55,0.45);
    background: rgba(255,255,255,0.1) !important;
}}


/* ===== VIEW STUDENT FIXED LAYOUT ===== */
.student-glass-card.view-style {{
    max-width: 700px;
    margin: auto;
    padding: 35px;

    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 20px;
}}

/* center photo */
.student-photo.center {{
    text-align: center;
}}

.student-photo.center img {{
    width: 130px;
    height: 130px;
    border-radius: 50%;
    border: 3px solid #d4af37;
    object-fit: cover;

    box-shadow: 0 0 25px rgba(212,175,55,0.7);
}}

/* form layout */
.student-view-form {{
    width: 100%;
}}

.view-group {{
    margin-bottom: 14px;
}}

.view-group label {{
    font-size: 12px;
    color: #d4af37;
    margin-bottom: 4px;
    display: block;
}}

.view-box {{
    background: rgba(255,255,255,0.06);
    border: 1px solid rgba(255,255,255,0.25);
    border-radius: 12px;

    padding: 12px 14px;
    color: white;
    font-weight: 600;

    backdrop-filter: blur(10px);
}}

/* buttons */
.view-box {{
    display: flex;
    align-items: center;
    gap: 10px;

    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.25);
    border-radius: 14px;

    padding: 12px 14px;
    color: white;
    font-weight: 600;

    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
}}

/* icon style */
.view-box i {{
    width: 18px;
    height: 18px;
    opacity: 0.8;
}}

.view-actions .btn-gold {{
    flex: 1;
    padding: 12px;
    border-radius: 12px;
}}

.view-actions .btn-dark {{
    flex: 1;
    padding: 12px;
    border-radius: 12px;
}}

}}
</style>
</head>
<body>

    <div class="sidebar">

        <div style="text-align:center;margin-bottom:12px;">
            <img src="/static/logo.png" alt="logo">
            <h3 class="logo-title">DASHBOARD</h3>
            <small class="logo-sub">EMMAUS CHRISTIAN SCHOOL INC.</small>
        </div>

        {nav_register}
        {nav_users}
        {nav_students}
        {nav_attendance}
        {nav_download}
        {nav_kiosk}
        {nav_change_password}
        {nav_day_type}
        
        <a href="/logout" class="btn-pill logout">
            <i data-lucide="log-out"></i>
            <span>Logout</span>
        </a>
    

        <hr style="border-color:rgba(255,255,255,0.06)">

        <!-- Injected edge tabs (safe, sanitized) -->
        {tabs_html}

        <hr style="border-color:rgba(255,255,255,0.06)">

        <!-- Profile block (Admin User or Guest) -->
        <div class="profile-block" title="{profile_title}">
            <div class="avatar">{avatar_letter}</div>
            <div class="meta">
                <div style="font-weight:700;color:#fff;">{display_name}</div>
                <div>
                    <span class="role">{role}</span>
                    <span class="status"><span class="dot" style="background:{status_dot_color};"></span>{status_text}</span>
                </div>
            </div>
        </div>

        <hr style="border-color:rgba(255,255,255,0.06);margin-top:12px;">

        

    </div>

    <div class="topbar">
        <div class="top-left">
            <div class="menu-btn">
                <i data-lucide="menu"></i>
            </div>

            <div class="welcome-box">
                <small>Welcome back,</small>
                <h5>{display_name}</h5>
            </div>
        </div>

        <div class="top-right">
            <div class="date-box">
                <i data-lucide="calendar"></i>
                <div>
                    <strong>Monday</strong><br>
                    <small id="datetime"></small>
                </div>
            </div>
        </div>
    </div>

    <!-- MAIN CONTENT -->
    <div class="main">
        __CONTENT_PLACEHOLDER__
    </div>

<script>
function updateDateTime() {{
    const now = new Date();
    const options = {{ hour: '2-digit', minute: '2-digit' }};
    document.getElementById("datetime").innerText =
        now.toLocaleDateString() + " • " + now.toLocaleTimeString([], options);
}}
setInterval(updateDateTime, 1000);
updateDateTime();
</script>

# ================= Upload Photo =================
<script>
function previewAndUpload(event, id) {{
    const file = event.target.files[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = function(e) {{
        document.getElementById("preview_" + id).src = e.target.result;
    }};
    reader.readAsDataURL(file);

    event.target.closest("form").submit();
}}
</script>


<script>
lucide.createIcons();
</script>

</body>
</html>
"""

    # First substitute the nav/tabs/profile placeholders safely
    filled = template.format(
        nav_register=nav_register,
        nav_users=nav_users,
        nav_students=nav_students,
        nav_attendance=nav_attendance,
        nav_download=nav_download,
        nav_kiosk=nav_kiosk,
        nav_change_password=nav_change_password,
        nav_day_type=nav_day_type,
        tabs_html=tabs_html,
        profile_title=html.escape(display_name),
        display_name=html.escape(display_name),
        role=html.escape(role),
        status_text=html.escape(status_text),
        status_dot_color=html.escape(status_dot_color),
        avatar_letter=html.escape(avatar_letter),
    )

    # Then inject the content without using format() to avoid brace collisions
    return filled.replace("__CONTENT_PLACEHOLDER__", content)


# ================= BACKUP + DELETE ATTENDANCE =================
@app.route("/delete_attendance_history", methods=["POST"])
@login_required
def delete_attendance_history():

   
    if not os.path.exists(CSV_FILE):
        return "No attendance file found."

    backup_folder = "backups"
    os.makedirs(backup_folder, exist_ok=True)

    # Generate backup filename
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    backup_filename = f"attendance_backup_{timestamp}.csv"
    backup_path = os.path.join(backup_folder, backup_filename)

    # ✅ STEP 1: CREATE BACKUP
    shutil.copy(CSV_FILE, backup_path)

    # ✅ STEP 2: CLEAR ORIGINAL FILE
    open(CSV_FILE, "w").close()

    # ✅ STEP 3: LOG ACTION IN DATABASE
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO backup_logs (filename, action, performed_by, timestamp)
        VALUES (?, ?, ?, ?)
    """, (
        backup_filename,
        "DELETE",
        session.get("username"),
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    conn.commit()
    conn.close()

    return """
    <script>
        alert("Attendance history deleted successfully. Backup created.");
        window.location.href = "/attendance";
    </script>
    """
# ================= LOGIN =================
@app.route("/", methods=["GET","POST"])
def login():
    if request.method == "POST":
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username=?", (request.form["username"],))
        user = cursor.fetchone()
        conn.close()

        if user and user[2] == request.form["password"]:
            session["username"] = user[1]
            session["role"] = user[3]

         # 🔥 ADD THIS
        session["user"] = {
           "name": user[1],
           "role": user[3]
        }

        return redirect("/register")

    return layout("""
<div class="d-flex justify-content-center align-items-start vh-100" style="padding-top: 80px;">
    <div class="text-center login-glass">

        <!-- BIG CENTER LOGO -->
        <img src="/static/logo.png" width="180" class="mb-4">

        <h3 class="mb-4">Login</h3>

        <form method="post">
            <input name="username"
                   class="form-control mb-3"
                   placeholder="Username"
                   required>

            <input type="password"
                   name="password"
                   class="form-control mb-3"
                   placeholder="Password"
                   required>

            <button class="btn btn-primary w-100">
                Login
            </button>
     

    </div>
</div>
""")


# ================= DASHBOARD =================
@app.route("/dashboard")
@login_required
def dashboard():

    role = session.get("role")

    admin_buttons = ""
    if role in ["ADMIN"]:
        admin_buttons = """
            <a href="/register" class="btn btn-success">Register Student</a>
            <a href="/users" class="btn btn-dark">Manage Users</a>
        """

    download_button = ""
    if role in ["ADMIN", "SUBADMIN"]:
        download_button = '<a href="/download_excel" class="btn btn-secondary">Download Excel</a>'

    change_password_button = ""
    if role in ["ADMIN"]:
        change_password_button = '<a href="/change_password" class="btn btn-primary">Change Password</a>'

    manage_day_button = ""
    if role in ["ADMIN"]:
        manage_day_button = """
        <a href="/admin_day_settings" class="btn btn-warning">
            📅 Manage Day Type
        </a>
    """

    return layout(f"""
<style>
.dashboard-container {{
    width: 100%;
    max-width: 1000px;
    margin: auto;
}}

.dashboard-header {{
    text-align: center;
    margin-bottom: 20px;
}}

.dashboard-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 15px;
}}

.dashboard-card {{
    background: rgba(0,0,0,0.85);
    color: white;
    padding: 20px;
    border-radius: 15px;
    text-align: center;
}}

.dashboard-card:hover {{
    transform: scale(1.05);
    background: rgba(0,0,0,0.9);
}}

.dashboard-card .btn {{
    width: 100%;
    margin-top: 10px;
}}
</style>

<div class="dashboard-container">

    <div class="dashboard-header">
        <img src="/static/logo.png" width="100">
        <h2>Dashboard</h2>
        <p>
            Welcome, {session["username"]}
            <span class="badge bg-danger">{role}</span>
        </p>
    </div>

    <div class="dashboard-grid">

        {admin_buttons}

        <div class="dashboard-card">
            <h5>Students</h5>
            <a href="/students" class="btn btn-info">View Students</a>
        </div>

        <div class="dashboard-card">
            <h5>Attendance</h5>
            <a href="/attendance" class="btn btn-warning">View History</a>
        </div>

        <div class="dashboard-card">
            <h5>Kiosk Mode</h5>
            <a href="/kiosk" class="btn btn-dark">Start</a>
        </div>

        {download_button}

        {change_password_button}

        {manage_day_button}

        <div class="dashboard-card">
            <h5>Account</h5>
            <a href="/logout" class="btn btn-danger">Logout</a>
        </div>

    </div>

</div>
""")

    return layout("""
<div style="text-align:center; margin-top:20px;">
    <h2 style="color:white; font-weight:bold;">Dashboard</h2>
</div>

<div class="d-flex justify-content-center align-items-center" style="min-height:70vh;">
    <div style="width: 400px; background: rgba(0,0,0,0.7); padding:25px; border-radius:15px;">

        <h3 class="text-center mb-3">Register Student</h3>

        <form method="post" enctype="multipart/form-data">

            <input name="name" class="form-control mb-2" placeholder="Full Name">

            <input name="student_number" class="form-control mb-2" placeholder="Student ID Number">

            <input name="section" class="form-control mb-2" placeholder="Section (ex: Grade 10-A)">

            <input name="parent_mobile" class="form-control mb-2"
                   placeholder="Parent Mobile (09xxxxxxxxx)" required>

            <input name="uid" class="form-control mb-2" placeholder="UID">

            <input type="file" name="photo" class="form-control mb-3" required>

            <button class="btn btn-success w-100">Preview</button>

        </form>

    </div>
</div>
""")

# ================= REGISTER + PREVIEW =================
@app.route("/register", methods=["GET","POST"])
@admin_required
def register():
    if request.method == "POST":
        name = request.form["name"]
        uid = request.form["uid"]
        section = request.form.get("section", "")
        student_number = request.form["student_number"]
        parent_mobile = request.form["parent_mobile"]
        photo = request.files["photo"]

        temp_filename = uid + "_temp.jpg"
        temp_path = os.path.join(TEMP_FOLDER, temp_filename)
        photo.save(temp_path)

        return layout(f"""
        <div style="display:flex; justify-content:center; align-items:center; min-height:80vh;">

        <div style="
        background:rgba(0,0,0,0.6);
        padding:30px;
        border-radius:20px;
        text-align:center;
        width:350px;
    ">

        <h3 class="mb-3">Preview Student</h3>

        <!-- BIG CENTER PHOTO -->
        <img src="/static/temp/{temp_filename}"
             style="
                width:220px;
                height:220px;
                object-fit:cover;
                border-radius:15px;
                box-shadow:0 6px 20px rgba(0,0,0,0.6);
                margin-bottom:15px;
             ">

        <p><b>Name:</b> {name}</p>
        <p><b>Student ID:</b> {student_number}</p>
        <p><b>Section:</b> {section}</p>
        <p><b>UID:</b> {uid}</p>

        <form method="post" action="/confirm_register">
            <input type="hidden" name="name" value="{name}">
            <input type="hidden" name="uid" value="{uid}">
            <input type="hidden" name="student_number" value="{student_number}">
            <input type="hidden" name="photo" value="{temp_filename}">
            <input type="hidden" name="section" value="{section}">
            <input type="hidden" name="parent_mobile" value="{parent_mobile}">  

            <button class="btn btn-success w-100 mb-2">
                Confirm Register
            </button>
        </form>

        <a class="btn btn-secondary w-100" href="/register">
            Cancel
        </a>

    </div>

</div>
""")

    return layout("""
    <div class="d-flex justify-content-center align-items-center" style="min-height:80vh;">

    <div class="student-glass-card view-style" style="max-width:500px; flex-direction:column; align-items:center;">

        <!-- ✅ HEADER INSIDE CARD (THIS IS WHAT YOU WANT) -->
        <h2 style="
            color:#d4af37;
            font-weight:700;
            font-size:24px;
            margin-bottom:20px;
            text-align:center;
        ">
            <i data-lucide="graduation-cap"></i>
            Student Registration
        </h2>

        <form method="post" enctype="multipart/form-data" class="student-form">

            <div class="form-group">
                <label>Full Name</label>
                <div class="form-box">
                    <i data-lucide="user"></i>
                    <input type="text" name="name" placeholder="Full Name" required>
                </div>
            </div>

            <div class="form-group">
                <label>Student ID</label>
                <div class="form-box">
                    <i data-lucide="hash"></i>
                    <input type="text" name="student_number" placeholder="Student ID Number" required>
                </div>
            </div>

            <div class="form-group">
                <label>Section</label>
                <div class="form-box">
                    <i data-lucide="book"></i>
                    <input type="text" name="section" placeholder="Section (ex: Grade 10-A)">
                </div>
            </div>

            <div class="form-group">
                <label>Parent Mobile</label>
                <div class="form-box">
                    <i data-lucide="phone"></i>
                    <input type="text" name="parent_mobile" placeholder="Parent Mobile (09xxxxxxxxx)" required>
                </div>
            </div>

            <div class="form-group">
                <label>UID</label>
                <div class="form-box">
                    <i data-lucide="credit-card"></i>
                    <input type="text" name="uid" placeholder="UID" required>
                </div>
            </div>

            <div class="form-group">
                <label>Student Photo</label>
                <div class="form-box">
                    <i data-lucide="image"></i>
                    <input type="file" name="photo" required>
                </div>
            </div>

            <div class="form-actions">
                <button class="btn btn-gold">Preview</button>
            </div>

        </form>

    </div>

</div>
""")

# ================= CONFIRM REGISTRATION =================
@app.route("/confirm_register", methods=["POST"])
@admin_required
def confirm_register():

    name = request.form["name"]
    uid = request.form["uid"]
    student_number = request.form["student_number"]
    section = request.form["section"]
    parent_mobile = request.form["parent_mobile"]   # ✅ ADD THIS
    temp_filename = request.form["photo"]

    final_filename = uid + ".jpg"

    shutil.move(
        os.path.join(TEMP_FOLDER, temp_filename),
        os.path.join(PHOTO_FOLDER, final_filename)
    )

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO students (name, uid, student_number, section, photo, parent_mobile)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (name, uid, student_number, section, final_filename, parent_mobile))

    conn.commit()
    conn.close()

    return redirect("/students")

# ================= CHANGE PASSWORD =================
@app.route("/change_password", methods=["GET","POST"])
@admin_required
def change_password():

    if request.method == "POST":
        current = request.form["current"]
        new = request.form["new"]

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE username=?",
            (session["username"],)
        )
        user = cursor.fetchone()

        if user and user[2] == current:
            cursor.execute(
                "UPDATE users SET password=? WHERE username=?",
                (new, session["username"])
            )
            conn.commit()
            conn.close()

            return layout("""
<div class="d-flex justify-content-center">
  <div style="max-width:400px;width:100%;" class="text-center">
    <h4 class="text-success">Password Updated!</h4>
    <a href="/dashboard" class="btn btn-primary mt-2">Back</a>
  </div>
</div>
""")
        else:
            conn.close()
            return layout("""
<div class="d-flex justify-content-center">
  <div style="max-width:400px;width:100%;" class="text-center">
    <h4 class="text-danger">Wrong Current Password</h4>
    <a href="/dashboard" class="btn btn-secondary mt-2">Back</a>
  </div>
</div>
""")

    return layout("""
<div class="d-flex justify-content-center">
  <div style="max-width:400px; width:100%;">

    <h3 class="text-center mb-3">Change Password</h3>

    <form method="post">
        <input type="password"
               name="current"
               class="form-control mb-2"
               placeholder="Current Password"
               required>

        <input type="password"
               name="new"
               class="form-control mb-3"
               placeholder="New Password"
               required>

        <button class="btn btn-primary w-100">
            Update Password
        </button>
    </form> 
  </div>
</div>
""")
# ================= MANAGE USERS =================
@app.route("/users")
@admin_required
def manage_users():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT id, username, role FROM users")
    users = cursor.fetchall()
    conn.close()

    html = """
<div class="d-flex justify-content-center">
  <div style="max-width:700px; width:100%;">

    <h2 class="text-center mb-3">Manage Users</h2>

    <a href='/add_user' class='btn btn-success mb-3 w-100'>+ Add User</a>

    <table class='table table-bordered text-center align-middle'>
        <thead class="table-light">
            <tr>
                <th>Username</th>
                <th>Role</th>
                <th>Actions</th>
            </tr>
        </thead>
        <tbody>
"""

    for u in users:
        html += f"""
        <tr>
            <td>{u[1]}</td>
            <td><span class="badge bg-info text-dark">{u[2]}</span></td>
            <td>
                <a class='btn btn-sm btn-warning' href='/reset_user_password/{u[0]}'>Reset</a>
                <a class='btn btn-sm btn-info' href='/change_role/{u[0]}'>Role</a>
                <a class='btn btn-sm btn-danger'
                   href='/delete_user/{u[0]}'
                   onclick="return confirm('Delete this user?')">
                   Delete
                </a>
            </td>
        </tr>
        """

    html += """
        </tbody>
    </table>
    </div>
"""

    return layout(html)

# ================= ADD USER =================
@app.route("/add_user", methods=["GET","POST"])
@admin_required
def add_user():

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        role = request.form["role"]

        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO users (username, password, role) VALUES (?,?,?)",
                (username, password, role)
            )
            conn.commit()
            conn.close()
            return redirect("/users")
        except:
            conn.close()
            return layout("<h3 class='text-danger'>Username already exists!</h3><a href='/users'>Back</a>")

    return layout("""
        <h2>Add New User</h2>
        <form method="post">
            <input name="username" class="form-control mb-2" placeholder="Username" required>
            <input type="password" name="password" class="form-control mb-2" placeholder="Password" required>

            <select name="role" class="form-control mb-2">
                <option value="SUBADMIN">Subadmin</option>
                <option value="VIEWER">Viewer</option>
                <option value="ADMIN">Admin</option>
            </select>

            <button class="btn btn-success">Create User</button>
        </form>
        <br>
        <a class="btn btn-secondary" href="/users">Back</a>
    """)

# =================RESET USERS=================

@app.route("/reset_user_password/<int:id>")
@admin_required
def reset_user_password(id):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET password='1234' WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/users")

# =================DELETE USERS=================
@app.route("/delete_user/<int:id>")
@admin_required
def delete_user(id):

    if id == 1:
        return layout("<h3 class='text-danger'>Cannot delete main admin!</h3><a href='/users'>Back</a>")

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/users")


# =================CHANGE ROLE=================
@app.route("/change_role/<int:id>")
@admin_required
def change_role(id):

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    cursor.execute("SELECT role FROM users WHERE id=?", (id,))
    user = cursor.fetchone()

    if user:
        current_role = user[0]

        # Cycle roles
        if current_role == "ADMIN":
            new_role = "SUBADMIN"
        elif current_role == "SUBADMIN":
            new_role = "VIEWER"
        else:
            new_role = "ADMIN"

        cursor.execute("UPDATE users SET role=? WHERE id=?", (new_role, id))
        conn.commit()

    conn.close()
    return redirect("/users")


# ================= EDIT =================
@app.route("/edit/<int:id>", methods=["GET","POST"])
@admin_required
def edit_student(id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    if request.method == "POST":
        name = request.form["name"]
        uid = request.form["uid"]
        section = request.form["section"]
        student_number = request.form["student_number"]
        parent_mobile = request.form["parent_mobile"]

        # Get current student
        c.execute("SELECT photo FROM students WHERE id=?", (id,))
        old_data = c.fetchone()
        old_photo = old_data[0] if old_data else None

        photo_file = request.files.get("photo")
        photo_filename = old_photo

        # If new photo uploaded
        if photo_file and photo_file.filename != "":
            ext = os.path.splitext(photo_file.filename)[1]
            filename = uid + ext
            photo_path = os.path.join(PHOTO_FOLDER, filename)
            photo_file.save(photo_path)
            photo_filename = filename

        # Update database
        c.execute("""
            UPDATE students 
            SET name=?, uid=?, student_number=?, section=?, photo=?, parent_mobile=? 
            WHERE id=?
        """, (name, uid, student_number, section, photo_filename, parent_mobile, id))

        conn.commit()
        conn.close()
        return redirect("/students")

    # GET request
    c.execute("SELECT * FROM students WHERE id=?", (id,))
    student = c.fetchone()
    conn.close()

    if not student:
        return redirect("/students")

    return layout(f"""
<div class="d-flex justify-content-center align-items-center" style="min-height:80vh;">

    <div class="student-glass-card" style="max-width:700px;">

        <h3 class="text-center mb-4">Edit Student</h3>

        <form method="post" enctype="multipart/form-data">

            <label><b>Name</b></label>
            <input name="name" class="form-control mb-2" value="{student[1]}" required>

            <label><b>Student ID</b></label>
            <input name="student_number" class="form-control mb-2" value="{student[3]}" required>

            <label><b>Parent Mobile</b></label>
            <input name="parent_mobile" class="form-control mb-2" value="{student[6]}" required>

            <label><b>Section</b></label>
            <input name="section" class="form-control mb-2" value="{student[4]}" required>

            <label><b>UID</b></label>
            <input name="uid" class="form-control mb-2" value="{student[2]}" required>

            <!-- ✅ BUTTONS -->
            <div class="form-actions">
                <button type="submit" class="btn btn-gold">Update Student</button>
                <a href="/students" class="btn btn-dark">Cancel</a>
            </div>

        </form>

    </div> <!-- ✅ CLOSE student-glass-card -->

</div> <!-- ✅ CLOSE wrapper -->

""")
# ================= DELETE =================
@app.route("/delete/<int:id>")
@admin_required
def delete_student(id):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()

    # Optional: delete photo file too
    c.execute("SELECT photo FROM students WHERE id=?", (id,))
    student = c.fetchone()

    if student:
        photo_file = os.path.join(PHOTO_FOLDER, student[0])
        if os.path.exists(photo_file):
            os.remove(photo_file)

    c.execute("DELETE FROM students WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect("/students")

# ================= STUDENTS =================
@app.route("/students")
@login_required
def students():
    search = request.args.get("search", "")
    section_filter = request.args.get("section", "")

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    query = "SELECT * FROM students WHERE 1=1"
    params = []

    if search:
        query += " AND (name LIKE ? OR student_number LIKE ? OR uid LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])

    if section_filter:
        query += " AND section=?"
        params.append(section_filter)

    cursor.execute(query, params)
    data = cursor.fetchall()

    cursor.execute("SELECT DISTINCT section FROM students")
    sections = [row[0] for row in cursor.fetchall()]
    conn.close()

    html = f"""
<div class="d-flex justify-content-center">
  <div style="max-width:900px; width:100%;">

    <h2 class="text-center mb-3">Students</h2>

    <form method="get" class="row mb-3">
        <div class="col-md-5">
            <input name="search" class="form-control"
                   placeholder="Search Name / ID / UID"
                   value="{search}">
        </div>

        <div class="col-md-4">
            <select name="section" class="form-control">
                <option value="">All Sections</option>
    """

    for sec in sections:
        selected = "selected" if sec == section_filter else ""
        html += f'<option value="{sec}" {selected}>{sec}</option>'

    html += """
            </select>
        </div>

        <div class="col-md-3">
            <button class="btn btn-primary w-100">Search</button>
        </div>
    </form>
    """

    # ================= STUDENT LIST =================
    if not data:
        html += """
        <div class="text-center text-white mt-5">
            <h5>No students found</h5>
        </div>
        """
    else:
        for s in data:
            photo = s[5] if s[5] else "default.png"

            html += f"""
<div class="student-glass-card form-style">


    <!-- LEFT: PHOTO -->

    <div class="student-photo">

    <!-- ✅ FORM (IMPORTANT) -->
    <form method="POST"
          action="/upload_photo/{s[0]}"
          enctype="multipart/form-data">

        <!-- IMAGE PREVIEW -->
        <img id="preview_{s[0]}"
             src="/static/photos/{photo}">

        <!-- FILE INPUT -->
        <input type="file"
               name="photo"
               id="photoInput_{s[0]}"
               accept="image/*"
               style="display:none;"
               onchange="previewAndUpload(event, {s[0]})">

        <!-- BUTTON -->
        <button type="button"
                class="change-photo-btn"
                onclick="document.getElementById('photoInput_{s[0]}').click()">
            <i data-lucide="upload"></i>
            Change Photo
        </button>

        <small>JPG, PNG or WEBP. Max 5MB.</small>

    </form>

</div>

</form>

    <!-- RIGHT: FORM STYLE -->
    <div class="student-form">

        <div class="form-group">
            <label>Full Name</label>
            <div class="form-box">
                <i data-lucide="user"></i>
                <input type="text" value="{s[1]}" readonly>
            </div>
        </div>

        <div class="form-group">
            <label>Student ID</label>
            <div class="form-box">
                <i data-lucide="hash"></i>
                <input type="text" value="{s[3]}" readonly>
            </div>
        </div>

        <div class="form-group">
            <label>Parent Mobile</label>
            <div class="form-box">
                <i data-lucide="phone"></i>
                <input type="text" value="{s[6] if len(s) > 6 and s[6] else '-'}" readonly>
            </div>
        </div>

        <div class="form-group">
            <label>Section</label>
            <div class="form-box">
                <i data-lucide="graduation-cap"></i>
                <input type="text" value="{s[4]}" readonly>
            </div>
        </div>

        <div class="form-group">
            <label>UID</label>
            <div class="form-box">
                <i data-lucide="id-card"></i>
                <input type="text" value="{s[2]}" readonly>
            </div>
        </div>

        <!-- ✅ BUTTONS HERE -->
        <div class="form-actions">
            <a href="/edit/{s[0]}" class="btn btn-gold">Update Student</a>
            <a href="/delete/{s[0]}" class="btn btn-dark">Delete</a>
        </div>

    </div> <!-- ✅ CLOSE student-form -->

</div> <!-- ✅ CLOSE student-glass-card -->
"""

    # ✅ CLOSE WRAPPER
    html += """
  </div>
</div>
"""

    return layout(html)
# ================= SCAN =================
@app.route("/last_scan")
def last_scan():
    global LAST_SCAN

    uid = request.args.get("uid")

    if not uid:
        return LAST_SCAN if LAST_SCAN else {}

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE uid=?", (uid,))
    student = cursor.fetchone()
    conn.close()

    # ✅ MUST BE INSIDE FUNCTION
    if not student:
        return """<!DOCTYPE html>
<html>
<body style="background:red; color:white; text-align:center;
             font-size:50px; height:100vh; display:flex;
             justify-content:center; align-items:center;">
    UNKNOWN CARD
</body>
</html>
"""

    name = student[1]
    student_number = student[3]
    photo = student[5]
    parent_mobile = student[6]

    now_dt = datetime.now()
    date_today = now_dt.strftime("%Y-%m-%d")
    time_now = now_dt.strftime("%I:%M %p")

    # ================= CHECK TODAY RECORD =================
    time_in_exists = False
    time_out_exists = False

    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, "r") as f:
            rows = list(csv.reader(f))

            for row in rows:
                if len(row) >= 5 and row[1] == student_number and row[2] == date_today:
                    if row[4] == "TIME-IN":
                        time_in_exists = True
                    elif row[4] == "TIME-OUT":
                        time_out_exists = True

    # ================= DECIDE STATUS =================
    if not time_in_exists:
        status = "TIME-IN"

    elif not time_out_exists:
        status = "TIME-OUT"

    else:
        LAST_SCAN = {
            "type": "already_done",
            "data": {
                "name": name,
                "student_number": student_number,
                "status": "Done",
                "time": f"{date_today} {time_now}",
                "photo": photo
            }
        }

        socketio.emit("already_done", LAST_SCAN["data"])
        return "DONE"

    # ================= PREVENT DOUBLE TAP =================
    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, "r") as f:
            rows = list(csv.reader(f))

        for row in reversed(rows):
            if len(row) >= 5 and row[1] == student_number and row[2] == date_today:
                last_time = row[3]
                last_dt = datetime.strptime(
                    date_today + " " + last_time,
                    "%Y-%m-%d %I:%M %p"
                )
                diff = (now_dt - last_dt).total_seconds()

                if diff < 5:
                    return """
                    <html>
                    <body style="
                        margin:0;
                        background:#111;
                        display:flex;
                        justify-content:center;
                        align-items:center;
                        height:100vh;
                        color:white;
                        font-family:Arial;
                    ">
                    <script>
                        alert("Please wait before scanning again");
                        window.location.href="/kiosk";
                    </script>

                    <h2 style="color:red;text-align:center;">
                        Please wait before scanning again
                    </h2>

                    </body>
                    </html>
                    """
                    break
    # ================= SAVE =================
    with open(CSV_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            name,
            student_number,
            date_today,
            time_now,
            status
        ])

    # ================= SEND SMS =================
    if status == "TIME-IN":
        message = f"EMMAUS CHRISTIAN SCHOOL INC:\nYour child ({name}) has arrived at {time_now}."
    else:
        message = f"EMMAUS CHRISTIAN SCHOOL INC:\nYour child ({name}) has left  the school at {time_now}."

    send_sms(parent_mobile, message)
        
    # ================= SOCKET =================
    socketio.emit("new_scan", {
        "name": name,
        "student_number": student_number,
        "status": status,
        "time": f"{date_today} {time_now}",
        "photo": photo
    })

    return "OK"

# ✅ ADD THIS BELOW (VERY IMPORTANT)
@app.route("/scan")
def scan_alias():
    return last_scan()

    # ================= RESPONSE =================
    return f"""
    <html>
    <head>
    <script>
    setTimeout(function(){{
        window.location.href="/kiosk";
    }},3000);
    </script>
    </head>
    <body style="
    background:
    linear-gradient(rgba(0,0,0,0.3), rgba(0,0,0,0.3)),
    url('/static/ecs_background.jpg') no-repeat center center fixed;
    background-size: 90%;
    background-position: center;
    background-repeat: no-repeat;
    background-attachment: fixed;
    color:white;
    text-align:center;
    height:100vh;
    display:flex;
    justify-content:center;
    align-items:center;
    ">
    <div>
    <img src="/static/photos/{photo}" width="250"><br><br>
    <h1>{name}</h1>
    <h3>Student ID: {student_number}</h3>
    <h1>{status}</h1>
    <h4>{date_today} {time_now}</h4>
    </div>
    </body>
    </html>
    """
# ================= KIOSK (FINAL) =================
@app.route("/kiosk")
@login_required
def kiosk():
    return """
    <html>
    <head>
    <script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js"></script>

    <style>
        body{
            margin:0;
            background:
                linear-gradient(rgba(0,0,0,0.5), rgba(0,0,0,0.5)),
                url('/static/ecs_background.jpg') no-repeat center center fixed;
            background-size:cover;
            color:white;
            font-family:Arial, sans-serif;
            overflow:hidden;
            transition: background 0.6s ease;
        }

        .center-box{
            height:100vh;
            display:flex;
            flex-direction:column;
            justify-content:center;
            align-items:center;
            text-align:center;
            animation: fadeIn 1s ease;
        }

        #result img{
            border-radius:15px;
            box-shadow:0 0 25px rgba(255,255,255,0.5);
            animation: pop 0.5s ease;
        }

        @keyframes fadeIn{
            from{opacity:0;}
            to{opacity:1;}
        }

        @keyframes pop{
            from{transform:scale(0.7); opacity:0;}
            to{transform:scale(1); opacity:1;}
        }

        #clock{
            position:absolute;
            top:20px;
            right:30px;
            font-size:50px;
            font-weight:bold;
            text-align:right;
            text-shadow: 0 0 10px rgba(255,255,255,0.7);
            opacity:0.8;
        }

        #logo{
            position:absolute;
            top:20px;
            left:30px;
            height:70px;
        }

        .big-text{
            font-size:70px;
            letter-spacing:3px;
        }

    </style>

    <script>
        var socket = io();

    // ✅ RFID SCANNER (FIXED)
    let uidBuffer = "";
    let lastInputTime = Date.now();

    document.addEventListener("keydown", function(e){

        lastInputTime = Date.now();

        if (e.key === "Enter") {
            console.log("FINAL UID:", uidBuffer);

            fetch("/scan?uid=" + uidBuffer);

            uidBuffer = "";
            return;
        }

        if (e.key.length === 1) {
            uidBuffer += e.key;
        }
    });

    // fallback auto detect
    setInterval(function(){
        if (uidBuffer.length > 5 && (Date.now() - lastInputTime) > 500) {
            console.log("AUTO UID:", uidBuffer);

            window.location.href = "/scan?uid=" + uidBuffer;

            uidBuffer = "";
        }
    }, 200);


        // 🔴 ALREADY DONE EVENT (PUT HERE)
        socket.on('already_done', function(data){

            document.body.style.background = "#b30000";

            document.getElementById("result").innerHTML =
                "<img src='/static/photos/"+data.photo+"' style='width:380px;height:380px;object-fit:cover;border-radius:20px;box-shadow:0 0 30px rgba(255,255,255,0.6);'><br><br>" +
                "<h1>"+data.name+"</h1>" +
                "<h3>"+data.student_number+"</h3>" +
                "<h1 style='color:yellow;'>ALREADY COMPLETED</h1>" +
                "<h3>You already timed in and out today</h3>" +
                "<h4>"+data.time+"</h4>";

            setTimeout(function(){
                document.body.style.background =
                    "linear-gradient(rgba(0,0,0,0.5), rgba(0,0,0,0.5)), url('/static/ecs_background.jpg') no-repeat center center fixed";
                document.body.style.backgroundSize = "cover";

                document.getElementById("result").innerHTML =
                    "<h1 class='big-text'>SCAN YOUR ID CARD</h1>";
            }, 4000);
        });

        // 🔥 LIVE CLOCK
        function updateClock(){
            var now = new Date();
            var options = {
                year: 'numeric',
                month: 'long',
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit'
            };
            document.getElementById("clock").innerHTML =
                now.toLocaleDateString('en-US', options);
        }

        setInterval(updateClock, 1000);
        window.onload = updateClock;

        // 🔥 SCAN EVENT
        socket.on('new_scan', function(data){

            // CHANGE BACKGROUND COLOR ON SCAN
            if(data.status == "TIME-IN"){
                document.body.style.background = "#1e7e34"; // GREEN
            }else{
                document.body.style.background = "#004085"; // BLUE
            }

            // SHOW RESULT
            document.getElementById("result").innerHTML =
                "<img src='/static/photos/"+data.photo+"' style='width:380px;height:380px;object-fit:cover;border-radius:20px;box-shadow:0 0 30px rgba(255,255,255,0.6);'><br><br>" +
                "<h1>"+data.name+"</h1>" +
                "<h3>"+data.student_number+"</h3>" +
                "<h1>"+data.status+"</h1>" +
                "<h4>"+data.time+"</h4>";

            // RETURN TO BACKGROUND AFTER 5s
            setTimeout(function(){
                document.body.style.background =
                    "linear-gradient(rgba(0,0,0,0.5), rgba(0,0,0,0.5)), url('/static/ecs_background.jpg') no-repeat center center fixed";
                document.body.style.backgroundSize = "cover";

                document.getElementById("result").innerHTML =
                    "<h1 class='big-text'>SCAN YOUR ID CARD</h1>";

            socket.on('already_done', function(data){

            // 🔴 RED BACKGROUND
            document.body.style.background = "#b30000";

            document.getElementById("result").innerHTML =
                "<img src='/static/photos/"+data.photo+"' style='width:380px;height:380px;object-fit:cover;border-radius:20px;box-shadow:0 0 30px rgba(255,255,255,0.6);'><br><br>" +
                "<h1>"+data.name+"</h1>" +
                "<h3>"+data.student_number+"</h3>" +
                "<h1 style='color:yellow;'>ALREADY COMPLETED</h1>" +
                "<h3>You already timed in and out today</h3>" +
                "<h4>"+data.time+"</h4>";

            setTimeout(function(){
                document.body.style.background =
                    "linear-gradient(rgba(0,0,0,0.5), rgba(0,0,0,0.5)), url('/static/ecs_background.jpg') no-repeat center center fixed";
                document.body.style.backgroundSize = "cover";

                document.getElementById("result").innerHTML =
                "<h1 class='big-text'>SCAN YOUR ID CARD</h1>";
    }, 4000);
});
            }, 5000);
        });

    </script>
    </head>

    <body>

        <!-- SCHOOL LOGO -->
        <img id="logo" src="/static/logo.png">

        <!-- LIVE CLOCK -->
        <div id="clock"></div>

        <div class="center-box">
            <div id="result">
                <h1 class="big-text">SCAN YOUR ID CARD</h1>
            </div>
        </div>

    </body>
    </html>
    """
# ================= PHOTO UPLOAD =================
@app.route("/upload_photo/<int:id>", methods=["POST"])
def upload_photo(id):
    if "photo" not in request.files:
        return redirect("/students")

    file = request.files["photo"]

    if file.filename == "":
        return redirect("/students")

    filename = f"{id}.png"
    filepath = os.path.join(PHOTO_FOLDER, filename)
    file.save(filepath)

    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("UPDATE students SET photo=? WHERE id=?", (filename, id))
    conn.commit()
    conn.close()

    return redirect("/students")   

# ================= ATTENDANCE =================
@app.route("/attendance")
@login_required
def attendance():

    search = request.args.get("search", "")

    html = f"""
    <h2>Attendance History</h2>

    <form method="GET" class="mb-3">
        <input name="search" class="form-control"
               placeholder="Search Name or Student ID"
               value="{search}">
        <br>
        <button class="btn btn-primary">Search</button>
        <a href="/attendance" class="btn btn-secondary">Show All</a>
    </form>

    <form method="POST" action="/delete_attendance_history"
      onsubmit="return confirm('Are you sure? This will delete ALL attendance history. A backup will be created first.');">
    <button class="btn btn-danger">
        Delete All Attendance History
    </button>
    </form>

    <table class='table table-bordered'>
    <tr>
        <th>Name</th>
        <th>Student ID</th>
        <th>Date</th>
        <th>Status</th>
    </tr>
    """

    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, "r") as f:
            rows = list(csv.reader(f))

            unique_records = {}

            for row in rows:
                if len(row) >= 5:

                    name = row[0]
                    student_id = row[1]
                    date = row[2]
                    status = row[4]

                    # 🔍 SEARCH FILTER
                    if search:
                        if search.lower() not in name.lower() and search not in student_id:
                            continue

                    key = (student_id, date)

                    # store only first occurrence per day
                    if key not in unique_records:
                        unique_records[key] = {
                            "name": name,
                            "student_id": student_id,
                            "date": date,
                            "status": status
                        }

            # DISPLAY (latest first)
            for record in reversed(list(unique_records.values())):
                html += f"""
                <tr>
                    <td>{record['name']}</td>
                    <td>{record['student_id']}</td>
                    <td>{record['date']}</td>
                    <td>
                        <a href="/student_attendance/{record['student_id']}"
                           style="color:green;font-weight:bold;text-decoration:none;">
                             VIEW
                        </a>
                    </td>
                </tr>
                """

    html += "</table>"

    return layout(html)


# ================= STUDENT ATTENDANCE =================
@app.route("/student_attendance/<student_number>")
@login_required
def student_attendance(student_number):

    selected_date = request.args.get("date")
    total_time_in = 0
    student_name = ""

    daily_records = {}
    popup_data = {}

    from datetime import datetime
    import calendar
    import sqlite3

    today = datetime.now()
    year = today.year
    month = today.month

    attendance_days = {}

    # ===== GET STUDENT INFO FROM DATABASE =====
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("SELECT * FROM students WHERE student_number=?", (student_number,))
    student = c.fetchone()
    conn.close()

    if student:
        student_name = student[1]
        photo = student[5]
    else:
        return "Student not found"

    # ================= LOAD DAY SETTINGS =================
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT date, type FROM day_settings")
    day_settings = cursor.fetchall()
    conn.close()

    day_dict = {row[0]: row[1] for row in day_settings}

    # ================= READ CSV =================
    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, "r") as f:
            rows = list(csv.reader(f))

            for row in reversed(rows):
                if len(row) >= 5 and row[1] == student_number:

                    student_name = row[0]
                    date = row[2]
                    time = row[3]
                    status = row[4]

                    # Track attendance for mini calendar
                    d = datetime.strptime(date, "%Y-%m-%d")
                    if d.year == year and d.month == month:
                        if date not in attendance_days:
                            attendance_days[date] = False
                        if status == "TIME-IN":
                            attendance_days[date] = True

                    # Filter by selected date
                    if selected_date and date != selected_date:
                        continue

                    # ================= DAILY RECORDS =================
                    if date not in daily_records:
                        daily_records[date] = {"in": None, "out": None}

                    if status == "TIME-IN":
                        total_time_in += 1
                        daily_records[date]["in"] = time

                    elif status == "TIME-OUT":
                        daily_records[date]["out"] = time

                    # ================= POPUP DATA =================
                    if date not in popup_data:
                        popup_data[date] = {
                            "type": day_dict.get(date, "REGULAR"),
                            "in": None,
                            "out": None,
                            "hours": None
                        }

                    if status == "TIME-IN":
                        popup_data[date]["in"] = time

                    elif status == "TIME-OUT":
                        popup_data[date]["out"] = time

    # ================= COMPUTE HOURS =================
    for date, data in popup_data.items():
        if data["in"] and data["out"]:
            data["hours"] = compute_hours(data["in"], data["out"])

    # ================= BUILD MINI CALENDAR =================
    cal = calendar.monthcalendar(year, month)

    mini_calendar = f"<div style='font-weight:bold;text-align:center;margin-bottom:5px;'>"
    mini_calendar += f"{calendar.month_name[month]} {year}</div>"

    mini_calendar += "<table style='font-size:12px;text-align:center; margin:auto;'>"
    mini_calendar += "<tr>" + "".join(
        "<th style='padding:2px;'>"+d+"</th>" 
        for d in ["M","T","W","T","F","S","S"]
    ) + "</tr>"

    for week in cal:
        mini_calendar += "<tr>"
        for day in week:
            if day == 0:
                mini_calendar += "<td></td>"
            else:
                date_str = f"{year}-{str(month).zfill(2)}-{str(day).zfill(2)}"

                # COLOR PRIORITY
                if date_str in day_dict and day_dict[date_str] == "HOLIDAY":
                    color = "#ff4d4d"
                elif date_str in day_dict and day_dict[date_str] == "SPECIAL":
                    color = "#ffa500"
                elif date_str in attendance_days and attendance_days[date_str]:
                    color = "#90ee90"
                else:
                    color = "#ffb3b3"

                info = popup_data.get(date_str, {
                    "type": day_dict.get(date_str, "REGULAR"),
                    "in": None,
                    "out": None,
                    "hours": None
                })

                popup_text = f"""
Day Type: {info['type']}
Time-In: {info['in'] if info['in'] else '-'}
Time-Out: {info['out'] if info['out'] else '-'}
Status: {"PRESENT" if info['in'] else "ABSENT"}
"""

                mini_calendar += f"""
                <td onclick="showPopup('{date_str}', `{popup_text}`)"
                    style='padding:4px;background:{color};
                           border-radius:4px;
                           cursor:pointer;'>
                    {day}
                </td>
                """
        mini_calendar += "</tr>"

    mini_calendar += "</table>"

    # ================= BUILD PAGE =================
    html = f"""
<div style="width:100%; text-align:center;">
    

        <div style="max-width:900px; width:100%;">

        <!-- HEADER -->
        <h3>{student_name} ({student_number})</h3>

        <div style="margin:20px 0; display:flex; justify-content:center;">
    <img src="/static/photos/{photo}"
         width="260"
         style="border-radius:15px;
                box-shadow:0 6px 20px rgba(0,0,0,0.6);">
</div>

        <h2>Student Attendance</h2>
       

        <!-- CALENDAR -->
        <div style="border:1px solid #444;
                    padding:10px;
                    border-radius:8px;
                    margin-bottom:20px auto;
                    text-align:center;">
            <div style="font-size:11px;margin-bottom:5px;">
                🟢 Present |
                🔴 Holiday |
                🟠 Special |
                🔸 Absent
            </div>
            {mini_calendar}
        </div>
    </div>

    <form method="GET" class="mb-3">
        <label><b>Select Date:</b></label>
        <input type="date" name="date" class="form-control"
               value="{selected_date if selected_date else ''}">
        <br>
        <button class="btn btn-primary">Filter</button>
        <a href="/student_attendance/{student_number}" 
           class="btn btn-secondary">
            Show All
        </a>
    </form>

   <table class='table table-bordered' 
       style="background:#111; color:white; border:1px solid #444;">
<tr style="background:#222;">
        <th>Date</th>
        <th>Time</th>
        <th>Status</th>
    </tr>
    """

    for date, times in daily_records.items():
        if times["in"]:
            html += f"""
            <tr style="background:#111;">
                <td>{date}</td>
                <td>{times['in']}</td>
                <td style="color:#00ff88;font-weight:bold;">TIME-IN</td>
            </tr>
            """
        if times["out"]:
            html += f"""
            <tr style="background:#111;">
                <td>{date}</td>
                <td>{times['out']}</td>
                <td style="color:#00aaff;font-weight:bold;">TIME-OUT</td>
            </tr>
            """

    html += "</table>"

    html += f"<h4>Total TIME-IN: <b>{total_time_in}</b></h4>"

    # ================= POPUP =================
    html += """
    <div id="popup"
         style="display:none; position:fixed;
                top:50%; left:50%;
                transform:translate(-50%,-50%);
                background:#1e1e1e; color:white; padding:20px;
                border-radius:12px;
                box-shadow:0 0 20px rgba(0,0,0,0.8);
                z-index:1000;">
        <h5 id="popup-date"></h5>
        <pre id="popup-content"></pre>
        <button onclick="closePopup()" class="btn btn-danger">Close</button>
    </div>

    <div id="overlay"
         onclick="closePopup()"
         style="display:none; position:fixed;
                top:0; left:0; width:100%;
                height:100%;
                background:rgba(0,0,0,0.6);
                z-index:999;">
    </div>

    <script>
    function showPopup(date, content) {
        document.getElementById("popup-date").innerText = date;
        document.getElementById("popup-content").innerText = content;
        document.getElementById("popup").style.display = "block";
        document.getElementById("overlay").style.display = "block";
    }
    function closePopup() {
        document.getElementById("popup").style.display = "none";
        document.getElementById("overlay").style.display = "none";
    }
    </script>
    """

    return layout(html)
 

# ================= PER STUDENT SUMMARY DASHBOARD =================
@app.route("/student_summary/<uid>")
@login_required
def student_summary(uid):

    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM students WHERE uid=?", (uid,))
    student = cursor.fetchone()
    conn.close()

    total_time_in = 0
    total_time_out = 0

    if os.path.exists(CSV_FILE):
        with open(CSV_FILE,"r") as f:
            for row in csv.reader(f):
                if row[1] == student[3]:
                    if row[4] == "TIME-IN":
                        total_time_in += 1
                    elif row[4] == "TIME-OUT":
                        total_time_out += 1

    html = f"""
    <h2>Student Summary</h2>
    <h3>{student[1]}</h3>
    <p>Total TIME-IN: {total_time_in}</p>
    <p>Total TIME-OUT: {total_time_out}</p>
    <a class='btn btn-secondary' href='/student_attendance/{student[3]}'>Back</a>
    """

    return layout(html)

# ================= EXCEL =================
@app.route("/download_excel")
@login_required
def download_excel():
    wb = Workbook()
    ws = wb.active
    ws.append(["Name","Student ID","Date","Time","Status"])

    if os.path.exists(CSV_FILE):
        with open(CSV_FILE,"r") as f:
            for row in csv.reader(f):
                ws.append(row)

    file_path = os.path.join(BASE_DIR,"attendance.xlsx")
    wb.save(file_path)
    return send_file(file_path, as_attachment=True)


# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ================= TEST SMS =================
@app.route("/test_sms")
def test_sms():
    send_sms("639279238636", "Test SMS from RFID system")
    return "Sent"

# 🔥 IMPORTANT: RUN WITH SOCKETIO
if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True)

