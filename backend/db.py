"""قاعدة البيانات (SQLite): أطفال بأسماء مستعارة، موافقات، جلسات، تقييمات. لا صور ولا أصوات."""
import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from backend import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS children (
    id INTEGER PRIMARY KEY AUTOINCREMENT, pseudonym TEXT, age INTEGER, gender TEXT,
    close_person TEXT, prefers TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS consents (
    id INTEGER PRIMARY KEY AUTOINCREMENT, child_id INTEGER, given_at TEXT, scope TEXT);
CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, child_id INTEGER, created_at TEXT,
    child_text TEXT, emotion_suggested TEXT, emotion_confirmed TEXT, cause_confirmed TEXT,
    need_confirmed TEXT, adult_note TEXT, story TEXT, variant INTEGER);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, rating INTEGER,
    comment TEXT, created_at TEXT);
"""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def _conn():
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(SCHEMA)          # آمن: ينشئ الجداول إن لم تكن موجودة
        yield con
        con.commit()
    finally:
        con.close()


def add_child(pseudonym, age, gender, close_person, prefers):
    with _conn() as c:
        cur = c.execute("INSERT INTO children (pseudonym, age, gender, close_person, prefers, created_at) "
                        "VALUES (?,?,?,?,?,?)", (pseudonym, age, gender, close_person, prefers, _now()))
        c.execute("INSERT INTO consents (child_id, given_at, scope) VALUES (?,?,?)",
                  (cur.lastrowid, _now(), "إنشاء القصة (وحفظ السجل إن فُعّل). الاستخدام البحثي بموافقة منفصلة اختيارية"))
        return cur.lastrowid


def save_session(child_id, data):
    with _conn() as c:
        cur = c.execute(
            "INSERT INTO sessions (child_id, created_at, child_text, emotion_suggested, emotion_confirmed, "
            "cause_confirmed, need_confirmed, adult_note, story, variant) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (child_id, _now(), data["child_text"], data["emotion_suggested"], data["emotion"], data["cause"],
             data["need"], data["adult_note"], json.dumps(data["scenes"], ensure_ascii=False), data["variant"]))
        return cur.lastrowid


def add_feedback(session_id, rating, comment):
    with _conn() as c:
        c.execute("INSERT INTO feedback (session_id, rating, comment, created_at) VALUES (?,?,?,?)",
                  (session_id, rating, comment, _now()))


def list_sessions(limit=200):
    with _conn() as c:
        rows = c.execute(
            "SELECT s.*, c.pseudonym, c.age, f.rating, f.comment FROM sessions s "
            "LEFT JOIN children c ON c.id = s.child_id "
            "LEFT JOIN feedback f ON f.session_id = s.id ORDER BY s.id DESC LIMIT ?", (limit,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["story"] = json.loads(d["story"])
        out.append(d)
    return out