"""تنبيه الرعاية: orchestrator.py وmain.py وdb.py وaccounts_api.py وApp.jsx وPortal.jsx. آمن ولا يعدّل مرتين."""
import pathlib

def patch(path, pairs, marker):
    p = pathlib.Path(path); s = p.read_text(encoding="utf-8")
    if marker in s:
        print(path, "← معدَّل سابقاً"); return
    for old, new in pairs:
        assert s.count(old) == 1, f"لم أجد النص المتوقع في {path}:\n{old}"
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8"); print(path, "← تم التعديل")

patch("frontend/src/App.jsx", [
    ('import Portal from "./Portal";', 'import Portal from "./Portal";\nimport CareAlert from "./CareAlert";'),
    ('          <h2>راجعي وأكّدي</h2>', '          <CareAlert care={s.care} />\n          <h2>راجعي وأكّدي</h2>'),
], "CareAlert")

patch("frontend/src/Portal.jsx", [
    ('store_history: false, store_drawings: false });', 'store_history: false, store_drawings: false, research_consent: false });'),
    ('      {err && <div className="error">{err}</div>}\n      <button className="btn" disabled={!c.pseudonym.trim()}',
     '      <label className="check"><input type="checkbox" checked={c.research_consent} onChange={(e) => set({ research_consent: e.target.checked })} />\n        <span>اختياري: أوافق على استخدام بيانات طفلي المجهولة (الشعور والفئة العمرية فقط، بلا اسم ولا نصوص ولا رسمات) لتحسين التطبيق.</span></label>\n      {err && <div className="error">{err}</div>}\n      <button className="btn" disabled={!c.pseudonym.trim()}'),
], "research_consent")

patch("backend/orchestrator.py", [
    ("from backend.agents import understanding, story, safety", "from backend.agents import understanding, story, safety, care"),
    ("    if image_path:\n", "    result[\"care\"] = care.detect(child_text)      # إفصاح محتمل عن أذى: ينبَّه البالغ بهدوء\n    if image_path:\n"),
    ('    scenes = story.build_story(confirmed["emotion"], confirmed["cause"],',
     '    alert = care.detect(confirmed["cause"])\n    cause = care.neutral_cause(confirmed["cause"], alert["level"])   # لا تُكرَّر عبارة الأذى أمام الطفل\n    scenes = story.build_story(confirmed["emotion"], cause,'),
], "care.detect")

patch("backend/main.py", [
    ("from backend.agents import speech, voice", "from backend.agents import speech, voice, care"),
    ('    return {"ok": scenes is not None, "scenes": scenes, "problems": problems, "session_id": session_id}',
     '    return {"ok": scenes is not None, "scenes": scenes, "problems": problems, "session_id": session_id,\n            "care": care.detect(req.cause, req.child_text)}'),
], "care.detect")

patch("backend/db.py", [
    ('"إنشاء القصة وحفظ الجلسة لأغراض البحث"', '"إنشاء القصة (وحفظ السجل إن فُعّل). الاستخدام البحثي بموافقة منفصلة اختيارية"'),
], "بموافقة منفصلة")

patch("backend/accounts_api.py", [
    ("    store_drawings: bool = False\n", "    store_drawings: bool = False\n    research_consent: bool = False   # اختيارية ومغلقة افتراضياً\n"),
    ("c.comm_profile, c.store_history, c.store_drawings)", "c.comm_profile, c.store_history, c.store_drawings, c.research_consent)"),
], "research_consent")
