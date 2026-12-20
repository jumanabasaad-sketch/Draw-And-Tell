"""واجهة الحسابات (FastAPI). تُضاف إلى main.py بسطرين: include_router."""
import os
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from backend import accounts, config

router = APIRouter()
DRAWINGS_DIR = config.ROOT / "data" / "drawings"


def current_user(authorization: str = Header("")):
    u = accounts.user_from_token(authorization.replace("Bearer ", "").strip())
    if not u:
        raise HTTPException(401, "سجّلي الدخول أولاً")
    return u


def guard(fn, *a, **k):
    try:
        return fn(*a, **k)
    except accounts.AccessError as e:
        raise HTTPException(403, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


class Register(BaseModel):
    username: str
    display_name: str
    role: str
    password: str


class Login(BaseModel):
    username: str
    password: str


class NewChild(BaseModel):
    pseudonym: str
    age: Optional[int] = None
    gender: str = "m"
    close_person: str = "الأم"
    prefers: str = "كلام"
    comm_profile: str = "standard"
    store_history: bool = False       # موافقة صريحة من ولي الأمر
    store_drawings: bool = False
    research_consent: bool = False   # اختيارية ومغلقة افتراضياً


class Activity(BaseModel):
    activity: str
    correct: int
    total: int
    session_id: Optional[int] = None


@router.post("/auth/register")
def register(r: Register):
    _, approved = guard(accounts.create_user, r.username, r.display_name, r.role, r.password)
    return {"ok": True, "approved": approved, "note": "" if approved else "حساب الأخصائي ينتظر موافقة المشرف"}


@router.post("/auth/login")
def login(r: Login):
    token, user = guard(accounts.login, r.username, r.password)
    return {"token": token, "user": user}


@router.post("/admin/approve/{username}")
def approve(username: str, x_admin_token: str = Header("")):
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(403, "غير مصرح")
    return {"approved": accounts.approve(username)}


@router.get("/me")
def me(user=Depends(current_user)):
    return user


@router.get("/my/children")
def my_children(user=Depends(current_user)):
    return accounts.children_of(user)


@router.post("/my/children")
def new_child(c: NewChild, user=Depends(current_user)):
    cid = guard(accounts.add_child, user, c.pseudonym, c.age, c.gender, c.close_person, c.prefers,
                c.comm_profile, c.store_history, c.store_drawings, c.research_consent)
    return {"child_id": cid}


@router.post("/my/children/{cid}/share/{username}")
def share(cid: int, username: str, user=Depends(current_user)):
    guard(accounts.share, user, cid, username)
    return {"ok": True}


@router.get("/my/children/{cid}/profile")
def child_profile(cid: int, user=Depends(current_user)):
    return guard(accounts.profile, user, cid)


@router.put("/my/children/{cid}/comm-profile/{pid}")
def comm_profile(cid: int, pid: str, user=Depends(current_user)):
    guard(accounts.set_comm_profile, user, cid, pid)
    return {"ok": True}


@router.post("/my/children/{cid}/activity")
def activity(cid: int, a: Activity, user=Depends(current_user)):
    guard(accounts.add_activity, user, cid, a.activity, a.correct, a.total, a.session_id)
    return {"ok": True}


@router.post("/my/children/{cid}/notes")
def note(cid: int, body: dict, user=Depends(current_user)):
    guard(accounts.add_note, user, cid, str(body.get("text", ""))[:2000])
    return {"ok": True}


@router.get("/my/children/{cid}/export")
def export(cid: int, user=Depends(current_user)):
    return guard(accounts.export, user, cid)


@router.delete("/my/children/{cid}")
def delete(cid: int, user=Depends(current_user)):
    guard(accounts.delete_child, user, cid)
    return {"deleted": True}


@router.post("/my/children/{cid}/drawings")
async def add_drawing(cid: int, emotion: str = "", image: UploadFile = File(...), user=Depends(current_user)):
    meta = guard(accounts.authorize, user, cid, "session")
    if not meta["store_drawings"]:
        raise HTTPException(403, "لم يوافق ولي الأمر على حفظ الرسمات")
    ext = os.path.splitext(image.filename or "")[1].lower()
    if ext not in (".jpg", ".jpeg", ".png"):
        raise HTTPException(400, "نوع الملف غير مدعوم")
    data = await image.read()
    if len(data) > 5_000_000:
        raise HTTPException(400, "الصورة أكبر من 5MB")
    DRAWINGS_DIR.mkdir(parents=True, exist_ok=True)
    path = DRAWINGS_DIR / f"{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    with accounts.conn() as c:
        c.execute("INSERT INTO drawings (child_id, path, emotion, created_at) VALUES (?,?,?,?)", (cid, str(path), emotion, accounts._now()))
    return {"ok": True}


@router.get("/my/children/{cid}/drawings/{did}")
def get_drawing(cid: int, did: int, user=Depends(current_user)):
    guard(accounts.authorize, user, cid, "history")
    with accounts.conn() as c:
        r = c.execute("SELECT path FROM drawings WHERE id=? AND child_id=?", (did, cid)).fetchone()
    if not r:
        raise HTTPException(404, "غير موجود")
    return FileResponse(r["path"])
