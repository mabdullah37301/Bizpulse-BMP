# helpers.py
# Small functions that all 3 modules use.

import datetime
from flask import session
from database import get_db


def now_text():
    # current date and time as text
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def log_activity(action):
    # saves "who did what and when" in the activity_log table
    username = session.get("username", "unknown")
    db = get_db()
    db.execute("INSERT INTO activity_log (username, action, log_time) VALUES (?, ?, ?)",
               (username, action, now_text()))
    db.commit()
    db.close()


def add_alert(message):
    # saves the alert in the database
    db = get_db()
    db.execute("INSERT INTO alerts (message, alert_time) VALUES (?, ?)", (message, now_text()))
    db.commit()
    db.close()

    # real email is hard to set up, so we also write the alert in a text file (the "outbox")
    file = open("outbox.txt", "a")
    file.write(now_text() + " - " + message + "\n")
    file.close()


def is_admin():
    return session.get("role") == "admin"


def get_setting(name, default):
    db = get_db()
    row = db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
    db.close()
    if row is None:
        return default
    return row["value"]


def set_setting(name, value):
    db = get_db()
    db.execute("INSERT OR REPLACE INTO settings (name, value) VALUES (?, ?)", (name, str(value)))
    db.commit()
    db.close()
