"""1) ضابط الجمل الخالية من الشعور في orchestrator  2) الشرح حسب الدور في App.jsx. آمن ومتكرر التشغيل."""
import pathlib

def patch(path, pairs, marker):
    p = pathlib.Path(path)
    s = p.read_text(encoding="utf-8")
    if marker in s:
        print(path, "← معدَّل سابقاً"); return
    for old, new in pairs:
        assert s.count(old) == 1, f"لم أجد النص المتوقع في {path}:\n{old}"
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print(path, "← تم التعديل")

patch("backend/orchestrator.py", [
    ("from backend.agents import understanding, story, safety", "from backend.agents import understanding, story, safety, guard"),
    ("    emotion, conf = understanding.suggest_emotion(child_text)\n",
     "    if guard.is_uninformative(child_text):          # لا شعور في الجملة: لا نخمّن\n"
     "        emotion, conf = \"\", 0.0\n"
     "    else:\n"
     "        emotion, conf = understanding.suggest_emotion(child_text)\n"),
    ('"cause": understanding.extract_cause(child_text)}', '"cause": understanding.extract_cause(child_text) if emotion else ""}'),
], "guard.is_uninformative")

patch("frontend/src/App.jsx", [
    ("<DrawingVerdict preview={d.preview} drawing={s.from_drawing} />", "<DrawingVerdict preview={d.preview} drawing={s.from_drawing} role={d.role} />"),
    ('من كلام الطفل: <b>{s.from_text.emotion}</b> ({pct(s.from_text.confidence)}٪)',
     '{s.from_text.emotion ? <>من كلام الطفل: <b>{s.from_text.emotion}</b> ({pct(s.from_text.confidence)}٪)</> : "لم يذكر الطفل شعوراً واضحاً في كلامه"}'),
], "role={d.role}")
