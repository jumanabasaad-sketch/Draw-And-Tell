"""الخدمة: كلام الطفل إلى نص، اقتراحات، قصة بعد التأكيد، صوت، وحفظ اختياري بموافقة."""
import torch  # يجب أن يكون أول استيراد: يمنع انهيار المكتبات على ويندوز
import os
import shutil
import tempfile
from typing import Optional
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel
from backend import config, db, orchestrator
from backend import profiles
from backend.agents import speech, voice, care
from backend.agents.tashkeel import add_tashkeel

app = FastAPI(title="Draw & Tell – أرسم وأحكي")

from backend import accounts_api  # noqa: E402
app.include_router(accounts_api.router)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/")
def home():
    return {"status": "ok", "storing": config.STORE_SESSIONS, "note": "أداة مساندة وليست تشخيصية"}


@app.post("/transcribe")
async def transcribe(audio_file: UploadFile = File(...)):
    """تسجيل صوتي من الطفل -> نص. التسجيل يُحذف بعد التحويل."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp:
        shutil.copyfileobj(audio_file.file, tmp)
        path = tmp.name
    try:
        return {"text": speech.transcribe(path)}
    finally:
        os.remove(path)


@app.post("/suggest")
async def suggest(child_text: str = Form(...), image: Optional[UploadFile] = File(None)):
    """يستقبل كلام الطفل (+ صورة اختيارية) ويرجع اقتراحات فقط. الصورة تُحذف بعد التحليل."""
    path = None
    if image is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
            shutil.copyfileobj(image.file, tmp)
            path = tmp.name
    try:
        return orchestrator.suggest(child_text, path)
    finally:
        if path:
            os.remove(path)


class ChildRequest(BaseModel):
    pseudonym: str                # اسم مستعار، لا الاسم الحقيقي
    age: Optional[int] = None
    gender: str = "m"
    close_person: str = "الأم"
    prefers: str = "كلام"         # كلام أو صور
    consent: bool = False         # موافقة ولي الأمر الصريحة


@app.post("/children")
def create_child(req: ChildRequest):
    """بلا موافقة لا يُنشأ شيء. وإذا كان الحفظ مغلقاً في الخادم تعمل الأداة دون تخزين."""
    if not req.consent:
        raise HTTPException(400, "الموافقة مطلوبة قبل أي حفظ")
    if not config.STORE_SESSIONS:
        return {"stored": False, "child_id": None}
    cid = db.add_child(req.pseudonym, req.age, req.gender, req.close_person, req.prefers)
    return {"stored": True, "child_id": cid}


class StoryRequest(BaseModel):
    emotion: str          # أكّده البالغ
    cause: str            # أكّده البالغ
    need: str = ""        # حاجة الطفل (مساعدة، مكان هادئ، اللعب، الابتعاد، لا أعرف)
    name: str
    gender: str = "m"     # m ولد، f بنت
    close: str = "الأم"
    elements: list[str] = []   # عناصر الرسمة التي أكدها البالغ (منزل، حديقة...)
    variant: int = 0           # يزيد عند الضغط على "إعادة" فتتغير القصة
    child_id: Optional[int] = None   # يأتي من /children، وبه تُحفظ الجلسة
    child_text: str = ""
    suggested_emotion: str = ""
    adult_note: str = ""     # ملاحظة البالغ: لا تغيّر ما أكّده
    profile: str = "standard"   # ملف التواصل (backend/profiles.py)


@app.post("/story")
def story(req: StoryRequest):
    scenes, problems = orchestrator.make_story(
        {"emotion": req.emotion, "cause": req.cause, "need": req.need, "elements": req.elements},
        req.name, req.gender, req.close, req.variant)
    if scenes:
        scenes = profiles.apply(scenes, req.profile, req.emotion)
    session_id = None
    if scenes and config.STORE_SESSIONS and req.child_id:
        hidden = [s.replace(req.name, "[الاسم]") for s in scenes]     # لا نحفظ الاسم داخل القصة
        session_id = db.save_session(req.child_id, {
            "child_text": req.child_text, "emotion_suggested": req.suggested_emotion,
            "emotion": req.emotion, "cause": req.cause, "need": req.need,
            "adult_note": req.adult_note, "scenes": hidden, "variant": req.variant})
    return {"ok": scenes is not None, "scenes": scenes, "problems": problems, "session_id": session_id,
            "care": care.detect(req.cause, req.child_text)}


class AudioRequest(BaseModel):
    scenes: list[str]     # مشاهد القصة التي رجعت من /story
    gender: str = "m"
    name: str = ""        # اسم الطفل: يبقى بلا تشكيل في القراءة
    emotion: str = ""     # مشاعر القصة المؤكدة: تحدد سرعة السرد ونبرته
    profile: str = "standard"


AUDIO_STYLE = os.environ.get("AUDIO_STYLE", "plain")    # plain (الافتراضي) أو tashkeel أو voice


@app.post("/audio")
async def audio(req: AudioRequest):
    """الافتراضي قراءة عادية: تفوّقت في اختبار الاستماع الأعمى على التشكيل الآلي وأنسنة التنغيم (انظري الورقة)."""
    if AUDIO_STYLE == "plain":
        data = await speech.story_to_audio(req.scenes, req.gender, profiles.rate(req.profile))
    else:
        spoken = [add_tashkeel(s, req.name) for s in req.scenes]           # تجريبي: تشكيل للصوت فقط
        try:
            if AUDIO_STYLE == "voice":
                data = await voice.narrate(spoken, req.gender, req.emotion)   # تجريبي: نبرة ووقفات
            else:
                data = await speech.story_to_audio(spoken, req.gender)
        except Exception as e:                                             # لا نترك الطفل بلا صوت
            print("تنبيه: تعذّر النمط التجريبي، سنقرأ قراءة عادية:", e)
            data = await speech.story_to_audio(req.scenes, req.gender)
    return Response(content=data, media_type="audio/mpeg")


class FeedbackRequest(BaseModel):
    session_id: Optional[int] = None
    rating: int           # 1 إلى 3
    comment: str = ""


@app.post("/feedback")
def feedback(req: FeedbackRequest):
    if config.STORE_SESSIONS and req.session_id:
        db.add_feedback(req.session_id, req.rating, req.comment)
        return {"stored": True}
    return {"stored": False}


@app.get("/admin/sessions")
def admin_sessions(x_admin_token: str = Header("")):
    """لوحة المشرف: تعمل فقط إذا ضُبط ADMIN_TOKEN وطابق الرمز المرسل."""
    if not config.ADMIN_TOKEN or x_admin_token != config.ADMIN_TOKEN:
        raise HTTPException(403, "غير مصرّح")
    return db.list_sessions()
