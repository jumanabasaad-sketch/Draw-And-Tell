"""اختبار مصفوفة الصلاحيات: python -m tests.test_accounts"""
import tempfile
from pathlib import Path
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import config, db

tmp = Path(tempfile.mkdtemp())
config.DB_PATH = tmp / "t.db"
config.ADMIN_TOKEN = "adm"
config.REQUIRE_SPECIALIST_APPROVAL = True   # نختبر المسارين: اليدوي هنا، والتلقائي في آخر الملف
from backend import accounts_api
accounts_api.DRAWINGS_DIR = tmp / "dr"
app = FastAPI(); app.include_router(accounts_api.router)
c = TestClient(app)
fails = []
def check(name, got, want):
    ok = got == want
    print(("✓" if ok else "✗"), name, "" if ok else f"(got {got}, want {want})")
    if not ok: fails.append(name)

def reg(u, role):
    return c.post("/auth/register", json={"username": u, "display_name": u, "role": role, "password": "secret1"})
def tok(u):
    r = c.post("/auth/login", json={"username": u, "password": "secret1"}); return {"Authorization": "Bearer " + r.json()["token"]} if r.status_code == 200 else None

for u, r in [("mama", "parent"), ("mama2", "parent"), ("teach", "teacher"), ("spec", "specialist")]:
    reg(u, r)
check("specialist login blocked before approval", c.post("/auth/login", json={"username": "spec", "password": "secret1"}).status_code, 403)
check("approve without admin token", c.post("/admin/approve/spec").status_code, 403)
check("approve with token", c.post("/admin/approve/spec", headers={"x-admin-token": "adm"}).status_code, 200)
check("wrong password", c.post("/auth/login", json={"username": "mama", "password": "x"}).status_code, 403)
check("no token", c.get("/me").status_code, 401)
M, M2, T, S = tok("mama"), tok("mama2"), tok("teach"), tok("spec")

cid = c.post("/my/children", headers=M, json={"pseudonym": "سارة", "age": 6, "gender": "f", "store_history": True, "store_drawings": True}).json()["child_id"]
check("teacher cannot create child", c.post("/my/children", headers=T, json={"pseudonym": "x"}).status_code, 403)
check("other parent cannot view", c.get(f"/my/children/{cid}/profile", headers=M2).status_code, 403)
check("teacher not shared cannot view", c.get(f"/my/children/{cid}/profile", headers=T).status_code, 403)
check("share with parent refused", c.post(f"/my/children/{cid}/share/mama2", headers=M).status_code, 403)
check("share teacher", c.post(f"/my/children/{cid}/share/teach", headers=M).status_code, 200)
check("share specialist", c.post(f"/my/children/{cid}/share/spec", headers=M).status_code, 200)
check("teacher cannot share", c.post(f"/my/children/{cid}/share/spec", headers=T).status_code, 403)

sid = db.save_session(cid, {"child_text": "t", "emotion_suggested": "حزن", "emotion": "حزن", "cause": "لعبة", "need": "حضن",
                            "adult_note": "ملاحظة خاصة", "scenes": ["a"], "variant": 0})
for a, k in [("تعرّف", (3, 4)), ("تعرّف", (4, 4))]:
    check("teacher adds activity", c.post(f"/my/children/{cid}/activity", headers=T, json={"activity": a, "correct": k[0], "total": k[1]}).status_code, 200)
check("bad activity", c.post(f"/my/children/{cid}/activity", headers=T, json={"activity": "a", "correct": 5, "total": 4}).status_code, 400)

pt = c.get(f"/my/children/{cid}/profile", headers=T).json()
check("teacher sees sessions", len(pt["sessions"]), 1)
check("teacher does NOT see adult_note", "adult_note" in pt["sessions"][0], False)
check("teacher notes hidden", pt["notes"], None)
check("progress computed", pt["progress"][0]["accuracy"], round(7 / 8, 3))
pm = c.get(f"/my/children/{cid}/profile", headers=M).json()
check("parent sees adult_note", pm["sessions"][0]["adult_note"], "ملاحظة خاصة")
check("parent notes hidden", pm["notes"], None)

check("teacher cannot edit comm profile", c.put(f"/my/children/{cid}/comm-profile/simple", headers=T).status_code, 403)
check("parent cannot edit comm profile", c.put(f"/my/children/{cid}/comm-profile/simple", headers=M).status_code, 403)
check("specialist edits comm profile", c.put(f"/my/children/{cid}/comm-profile/simple", headers=S).status_code, 200)
check("unknown comm profile", c.put(f"/my/children/{cid}/comm-profile/zzz", headers=S).status_code, 400)
check("teacher cannot add note", c.post(f"/my/children/{cid}/notes", headers=T, json={"text": "x"}).status_code, 403)
check("specialist adds note", c.post(f"/my/children/{cid}/notes", headers=S, json={"text": "تقدّم"}).status_code, 200)
check("specialist sees notes", len(c.get(f"/my/children/{cid}/profile", headers=S).json()["notes"]), 1)
check("export: teacher no", c.get(f"/my/children/{cid}/export", headers=T).status_code, 403)
check("export: parent no", c.get(f"/my/children/{cid}/export", headers=M).status_code, 403)
check("export: specialist yes", c.get(f"/my/children/{cid}/export", headers=S).status_code, 200)

img = ("a.png", b"\x89PNG" + b"0" * 50, "image/png")
check("upload drawing (consented)", c.post(f"/my/children/{cid}/drawings?emotion=حزن", headers=M, files={"image": img}).status_code, 200)
check("bad ext", c.post(f"/my/children/{cid}/drawings", headers=M, files={"image": ("a.exe", b"x", "x/y")}).status_code, 400)
did = c.get(f"/my/children/{cid}/profile", headers=M).json()["drawings"][0]["id"]
check("teacher views drawing", c.get(f"/my/children/{cid}/drawings/{did}", headers=T).status_code, 200)
check("other parent drawing", c.get(f"/my/children/{cid}/drawings/{did}", headers=M2).status_code, 403)
cid2 = c.post("/my/children", headers=M, json={"pseudonym": "ليلى"}).json()["child_id"]
check("no drawing consent -> refused", c.post(f"/my/children/{cid2}/drawings", headers=M, files={"image": img}).status_code, 403)
check("children lists", (len(c.get("/my/children", headers=M).json()), len(c.get("/my/children", headers=T).json())), (2, 1))

check("teacher cannot delete", c.delete(f"/my/children/{cid}", headers=T).status_code, 403)
check("owner deletes", c.delete(f"/my/children/{cid}", headers=M).status_code, 200)
check("gone for teacher", c.get(f"/my/children/{cid}/profile", headers=T).status_code, 403)
with accounts_api.accounts.conn() as cn:
    left = sum(cn.execute(f"SELECT COUNT(*) FROM {t} WHERE child_id=?", (cid,)).fetchone()[0]
               for t in ("sessions", "consents", "activity_results", "notes", "drawings", "child_access", "child_meta", "children" if False else "child_meta"))
check("no rows left after delete", left, 0)
config.REQUIRE_SPECIALIST_APPROVAL = False
reg("spec_auto", "specialist")
check("auto-approve specialist when not required", c.post("/auth/login", json={"username": "spec_auto", "password": "secret1"}).status_code, 200)
spa = tok("spec_auto")
cid3 = c.post("/my/children", headers=M, json={"pseudonym": "نور"}).json()["child_id"]
check("auto-approved specialist still blocked without share", c.get(f"/my/children/{cid3}/profile", headers=spa).status_code, 403)
c.post(f"/my/children/{cid3}/share/spec_auto", headers=M)
check("after parent shares, specialist sees", c.get(f"/my/children/{cid3}/profile", headers=spa).status_code, 200)
from training import export_anonymous as ea
cA = c.post("/my/children", headers=M, json={"pseudonym": "اسم_سري", "age": 6, "gender": "f", "research_consent": True}).json()["child_id"]
cB = c.post("/my/children", headers=M, json={"pseudonym": "غير_موافق", "age": 7, "gender": "f"}).json()["child_id"]
for cc in (cA, cB):
    db.save_session(cc, {"child_text": "نص_خاص", "emotion_suggested": "حزن", "emotion": "حزن", "cause": "سبب_خاص", "need": "حضن",
                         "adult_note": "ملاحظة_خاصة", "scenes": ["قصة_خاصة"], "variant": 0})
rows_ = ea.rows()
flat = " ".join(str(x) for r in rows_ for x in r)
check("anon export: only consented child's session", len(rows_), 1)
check("anon export: no private text", any(w in flat for w in ("اسم_سري", "نص_خاص", "سبب_خاص", "ملاحظة_خاصة", "قصة_خاصة")), False)
check("anon export: k-generalization (group < 3 -> —)", (rows_[0][1], rows_[0][2]), ("—", "—"))
print("\nFAILED:", fails if fails else "none")
