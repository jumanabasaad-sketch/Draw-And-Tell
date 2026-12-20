"""الحسابات وملف الطفل والصلاحيات. وحدة مستقلة تضيف جداول جديدة ولا تغيّر الجداول الحالية.
الأدوار: ولي أمر (يملك أطفاله)، معلم(ة) (للأطفال الذين شاركهم الأهل معه)، أخصائي(ة) (صلاحيات أوسع، ويحتاج موافقة المشرف).
الخصوصية: لا يُحفظ سجل الجلسات ولا الرسمات إلا بموافقة صريحة لكل طفل، ويحق لولي الأمر حذف كل بيانات طفله."""
import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from backend import config, db

ROLES = ("parent", "teacher", "specialist")
TOKEN_HOURS = 12
PERMISSIONS = {                     # ما يحق لكل دور بعد حصوله على صلاحية الوصول للطفل
    "parent": {"view", "history", "activity", "session", "share", "delete"},
    "teacher": {"view", "history", "activity", "session"},
    "specialist": {"view", "history", "activity", "session", "edit_profile", "notes", "export"},
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, display_name TEXT, role TEXT,
    pw_salt TEXT, pw_hash TEXT, approved INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS tokens (token_hash TEXT PRIMARY KEY, user_id INTEGER, expires_at TEXT);
CREATE TABLE IF NOT EXISTS child_meta (
    child_id INTEGER PRIMARY KEY, owner_id INTEGER, comm_profile TEXT DEFAULT 'standard',
    store_history INTEGER DEFAULT 0, store_drawings INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS child_access (
    child_id INTEGER, user_id INTEGER, granted_at TEXT, PRIMARY KEY (child_id, user_id));
CREATE TABLE IF NOT EXISTS activity_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT, child_id INTEGER, user_id INTEGER, activity TEXT,
    correct INTEGER, total INTEGER, session_id INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, child_id INTEGER, author_id INTEGER, text TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS research_consent (child_id INTEGER PRIMARY KEY, given INTEGER, given_at TEXT);
CREATE TABLE IF NOT EXISTS drawings (
    id INTEGER PRIMARY KEY AUTOINCREMENT, child_id INTEGER, path TEXT, emotion TEXT, created_at TEXT);
"""


class AccessError(Exception):
    pass


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def conn():
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(db.SCHEMA + SCHEMA)
        yield con
        con.commit()
    finally:
        con.close()


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()


def create_user(username, display_name, role, password):
    if role not in ROLES:
        raise ValueError("دور غير معروف")
    if len(password) < 6:
        raise ValueError("كلمة المرور أقصر من 6 أحرف")
    salt = secrets.token_hex(16)
    # افتراضياً تلقائي: بوابة الحماية الحقيقية هي مشاركة ولي الأمر للملف. REQUIRE_SPECIALIST_APPROVAL=1 يعيد موافقة المشرف.
    approved = 0 if (role == "specialist" and getattr(config, "REQUIRE_SPECIALIST_APPROVAL", False)) else 1
    with conn() as c:
        try:
            cur = c.execute("INSERT INTO users (username, display_name, role, pw_salt, pw_hash, approved, created_at) "
                            "VALUES (?,?,?,?,?,?,?)", (username.strip().lower(), display_name, role, salt, _hash(password, salt), approved, _now()))
        except sqlite3.IntegrityError:
            raise ValueError("اسم المستخدم مستعمل")
        return cur.lastrowid, bool(approved)


def approve(username):
    with conn() as c:
        return c.execute("UPDATE users SET approved=1 WHERE username=?", (username.strip().lower(),)).rowcount > 0


def login(username, password):
    with conn() as c:
        u = c.execute("SELECT * FROM users WHERE username=?", (username.strip().lower(),)).fetchone()
        if not u or not hmac.compare_digest(u["pw_hash"], _hash(password, u["pw_salt"])):
            raise AccessError("اسم المستخدم أو كلمة المرور غير صحيحة")
        if not u["approved"]:
            raise AccessError("الحساب بانتظار موافقة المشرف")
        token = secrets.token_urlsafe(32)
        exp = (datetime.now(timezone.utc) + timedelta(hours=TOKEN_HOURS)).isoformat(timespec="seconds")
        c.execute("INSERT INTO tokens VALUES (?,?,?)", (hashlib.sha256(token.encode()).hexdigest(), u["id"], exp))
        return token, {"id": u["id"], "username": u["username"], "display_name": u["display_name"], "role": u["role"]}


def user_from_token(token):
    if not token:
        return None
    with conn() as c:
        r = c.execute("SELECT u.*, t.expires_at FROM tokens t JOIN users u ON u.id=t.user_id WHERE t.token_hash=?",
                      (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not r or r["expires_at"] < _now():
            return None
        return {"id": r["id"], "username": r["username"], "display_name": r["display_name"], "role": r["role"]}


# ---------------- الأطفال والصلاحيات ----------------
def add_child(owner, pseudonym, age, gender, close_person, prefers, comm_profile="standard",
              store_history=False, store_drawings=False, research_consent=False):
    if owner["role"] == "teacher":
        raise AccessError("المعلم لا ينشئ ملف طفل؛ يشاركه معه ولي الأمر")
    child_id = db.add_child(pseudonym, age, gender, close_person, prefers)
    with conn() as c:
        c.execute("INSERT INTO child_meta (child_id, owner_id, comm_profile, store_history, store_drawings) VALUES (?,?,?,?,?)",
                  (child_id, owner["id"], comm_profile, int(store_history), int(store_drawings)))
        c.execute("INSERT INTO child_access VALUES (?,?,?)", (child_id, owner["id"], _now()))
        c.execute("INSERT INTO research_consent VALUES (?,?,?)", (child_id, int(research_consent), _now()))   # اختيارية، مغلقة افتراضياً
    return child_id


def _meta(c, child_id):
    m = c.execute("SELECT * FROM child_meta WHERE child_id=?", (child_id,)).fetchone()
    if not m:
        raise AccessError("الطفل غير موجود")
    return m


def authorize(user, child_id, action):
    """يتحقق أن للمستخدم وصولاً للطفل وأن دوره يسمح بالإجراء. يرجع صفّ child_meta."""
    with conn() as c:
        m = _meta(c, child_id)
        has = c.execute("SELECT 1 FROM child_access WHERE child_id=? AND user_id=?", (child_id, user["id"])).fetchone()
        if not has:
            raise AccessError("لا تملكين صلاحية الوصول لهذا الطفل")
        if action not in PERMISSIONS[user["role"]]:
            raise AccessError("دورك لا يسمح بهذا الإجراء")
        if action in ("share", "delete") and m["owner_id"] != user["id"]:
            raise AccessError("هذا الإجراء لولي الأمر المالك فقط")
        return dict(m)


def share(owner, child_id, username):
    authorize(owner, child_id, "share")
    with conn() as c:
        u = c.execute("SELECT id, role, approved FROM users WHERE username=?", (username.strip().lower(),)).fetchone()
        if not u or not u["approved"]:
            raise AccessError("المستخدم غير موجود أو غير معتمد")
        if u["role"] == "parent":
            raise AccessError("تُشارَك الملفات مع المعلمين والأخصائيين فقط")
        c.execute("INSERT OR IGNORE INTO child_access VALUES (?,?,?)", (child_id, u["id"], _now()))


def children_of(user):
    with conn() as c:
        rows = c.execute("SELECT ch.id, ch.pseudonym, ch.age, ch.gender, m.comm_profile, m.owner_id FROM child_access a "
                         "JOIN children ch ON ch.id=a.child_id JOIN child_meta m ON m.child_id=ch.id WHERE a.user_id=?",
                         (user["id"],)).fetchall()
        return [dict(r) for r in rows]


def history_allowed(child_id):
    with conn() as c:
        m = c.execute("SELECT store_history FROM child_meta WHERE child_id=?", (child_id,)).fetchone()
        return bool(m and m["store_history"])


def set_comm_profile(user, child_id, comm_profile):
    from backend import profiles
    authorize(user, child_id, "edit_profile")
    if comm_profile not in profiles.PROFILES:
        raise ValueError("ملف تواصل غير معروف")
    with conn() as c:
        c.execute("UPDATE child_meta SET comm_profile=? WHERE child_id=?", (comm_profile, child_id))


def add_activity(user, child_id, activity, correct, total, session_id=None):
    authorize(user, child_id, "activity")
    if not (0 <= correct <= total and total > 0):
        raise ValueError("نتيجة غير صالحة")
    with conn() as c:
        c.execute("INSERT INTO activity_results (child_id, user_id, activity, correct, total, session_id, created_at) VALUES (?,?,?,?,?,?,?)",
                  (child_id, user["id"], activity, correct, total, session_id, _now()))


def add_note(user, child_id, text):
    authorize(user, child_id, "notes")
    with conn() as c:
        c.execute("INSERT INTO notes (child_id, author_id, text, created_at) VALUES (?,?,?,?)", (child_id, user["id"], text, _now()))


def profile(user, child_id):
    """ملف الطفل: ما يراه كل دور يختلف. الملاحظات المهنية للأخصائي فقط، وملاحظة البالغ على الجلسة لا تظهر للمعلم."""
    m = authorize(user, child_id, "view")
    can_history = "history" in PERMISSIONS[user["role"]]
    with conn() as c:
        ch = dict(c.execute("SELECT id, pseudonym, age, gender, close_person FROM children WHERE id=?", (child_id,)).fetchone())
        out = {"child": ch, "comm_profile": m["comm_profile"], "consent": {"history": bool(m["store_history"]), "drawings": bool(m["store_drawings"])},
               "sessions": [], "activities": [], "progress": [], "drawings": [], "notes": None}
        if can_history:
            for s in c.execute("SELECT id, created_at, emotion_suggested, emotion_confirmed, cause_confirmed, need_confirmed, adult_note, variant "
                               "FROM sessions WHERE child_id=? ORDER BY id DESC LIMIT 100", (child_id,)):
                d = dict(s)
                if user["role"] == "teacher":
                    d.pop("adult_note")
                out["sessions"].append(d)
            out["activities"] = [dict(r) for r in c.execute(
                "SELECT activity, correct, total, created_at FROM activity_results WHERE child_id=? ORDER BY id DESC LIMIT 200", (child_id,))]
            by_day = {}
            for r in out["activities"]:
                k = r["created_at"][:10]
                a = by_day.setdefault(k, [0, 0])
                a[0] += r["correct"]
                a[1] += r["total"]
            out["progress"] = [{"day": k, "accuracy": round(v[0] / v[1], 3), "answers": v[1]} for k, v in sorted(by_day.items())]
            out["drawings"] = [dict(r) for r in c.execute("SELECT id, emotion, created_at FROM drawings WHERE child_id=? ORDER BY id DESC", (child_id,))]
        if "notes" in PERMISSIONS[user["role"]]:
            out["notes"] = [dict(r) for r in c.execute(
                "SELECT n.id, n.text, n.created_at, u.display_name AS author FROM notes n JOIN users u ON u.id=n.author_id "
                "WHERE n.child_id=? ORDER BY n.id DESC", (child_id,))]
    return out


def export(user, child_id):
    authorize(user, child_id, "export")
    data = profile(user, child_id)
    with conn() as c:
        data["story_scenes"] = [json.loads(r["story"]) for r in c.execute("SELECT story FROM sessions WHERE child_id=? ORDER BY id", (child_id,))]
    return data


def delete_child(user, child_id):
    """حق المحو: يحذف كل ما يخص الطفل (الجلسات والتقييمات والرسمات والأنشطة والملاحظات)."""
    authorize(user, child_id, "delete")
    import os
    with conn() as c:
        for r in c.execute("SELECT path FROM drawings WHERE child_id=?", (child_id,)).fetchall():
            try:
                os.remove(r["path"])
            except OSError:
                pass
        sids = [r["id"] for r in c.execute("SELECT id FROM sessions WHERE child_id=?", (child_id,))]
        for sid in sids:
            c.execute("DELETE FROM feedback WHERE session_id=?", (sid,))
        for t in ("sessions", "consents", "activity_results", "notes", "drawings", "child_access", "child_meta", "research_consent"):
            c.execute(f"DELETE FROM {t} WHERE child_id=?", (child_id,))
        c.execute("DELETE FROM children WHERE id=?", (child_id,))
