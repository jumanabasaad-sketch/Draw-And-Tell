"""1) عرض الرسمة ونسبتَي الحزن والسعادة وشرح مفصّل  2) صوت ذكوري واحد للولد والبنت. آمن: يتوقف إن لم يجد النص."""
import pathlib

def patch(path, pairs, marker, optional=False):
    p = pathlib.Path(path)
    if not p.exists():
        print(path, "← غير موجود، تخطّيت"); return
    s = p.read_text(encoding="utf-8")
    if marker in s:
        print(path, "← معدَّل سابقاً"); return
    for old, new in pairs:
        if s.count(old) != 1:
            if optional:
                print(path, "← لم أجد النص، تخطّيت"); return
            raise AssertionError(f"لم أجد النص المتوقع في {path}:\n{old}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print(path, "← تم التعديل")

patch("backend/agents/drawing.py", [(
    '"elements": top, "explanation": explain.explain(emb, image_path)}',
    '"elements": top, "explanation": explain.explain(emb, image_path),\n'
    '            "probs": {c: float(q) for c, q in zip(list(head.classes_) if HEAD_FILE.exists() else ["سعادة", "حزن"], probs)}}')],
    '"probs"')

patch("backend/orchestrator.py", [(
    '        result["from_drawing"] = drawing.analyze(image_path)\n',
    '        result["from_drawing"] = drawing.analyze(image_path)\n'
    '        from backend.agents import explain\n'
    '        result["from_drawing"]["explanation"]["long"] = explain.compose(result["from_drawing"], result["from_text"])\n')],
    "explain.compose")

OLD_BLOCK = ('          {s.from_drawing?.explanation && <div className="sug">لماذا حكم النموذج على الرسمة هكذا؟ {s.from_drawing.explanation.text}\n'
             '            <div className="muted">هذا وصف لما يراه النموذج في الألوان والمحتوى، وليس تفسيراً لمشاعر الطفل ولا تشخيصاً.</div></div>}\n')
patch("frontend/src/App.jsx", [
    ('import Activity, { sceneIcons } from "./Activity";', 'import Activity, { sceneIcons } from "./Activity";\nimport DrawingVerdict from "./DrawingVerdict";'),
    (OLD_BLOCK, '          <DrawingVerdict preview={d.preview} drawing={s.from_drawing} />\n'),
], "DrawingVerdict")

for f in ("backend/agents/speech.py", "backend/agents/voice.py"):
    patch(f, [('"f": "ar-SA-ZariyahNeural"', '"f": "ar-SA-HamedNeural"')], '"f": "ar-SA-HamedNeural"', optional=True)
