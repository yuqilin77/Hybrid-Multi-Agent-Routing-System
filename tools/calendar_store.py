import os
import sqlite3
from contextlib import closing
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "calendar.db")


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# `with conn` only commits; closing() makes sure the connection is closed too.

def init_db():
    with closing(connect()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                event   TEXT NOT NULL,
                time    TEXT NOT NULL,
                created TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)


def parse_time(text):
    """Parse "YYYY-MM-DD" or "YYYY-MM-DD HH:MM"; None if it's neither."""
    try:
        return datetime.fromisoformat(text.strip())
    except ValueError:
        return None


def describe(time):
    """Readable form of a stored time, e.g. "on Thu Sep 24 at 7:00 PM"."""
    dt = parse_time(time)
    if dt is None:
        return f"at {time}"  # the model didn't give a real date; keep its words
    text = f"on {dt:%a %b %d}"
    if len(time.strip()) > 10:  # has a time of day, not just a date
        text += f" at {dt:%I:%M %p}"
    return text.replace(" 0", " ")  # "Sep 04 at 07:00" -> "Sep 4 at 7:00"


def add_event(event, time):
    init_db()
    dt = parse_time(time)
    if dt is not None:
        time = dt.strftime("%Y-%m-%d" if len(time.strip()) == 10 else "%Y-%m-%d %H:%M")
    with closing(connect()) as conn, conn:
        cur = conn.execute(
            "INSERT INTO events (event, time) VALUES (?, ?)", (event, time))
        event_id = cur.lastrowid
    return {"ok": True, "id": event_id, "event": event, "time": time,
            "summary": f"Added '{event}' {describe(time)} (event #{event_id})."}


def list_events():
    init_db()
    with closing(connect()) as conn:
        rows = conn.execute(
            "SELECT id, event, time, created FROM events ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def calendar_tool(event, time):
    return "[Calendar Tool] " + add_event(event, time)["summary"]
