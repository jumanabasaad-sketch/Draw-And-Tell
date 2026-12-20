"""يعدّل ملفاتكِ لإضافة شرح الرسمة وإلغاء الاختيار المسبق للمشاعر عند الثقة المنخفضة. آمن: يتوقف إن لم يجد النص المتوقع."""
import pathlib

def patch(path, pairs):
    p = pathlib.Path(path)
    s = p.read_text(encoding="utf-8")
    if "explain" in s and path.endswith("drawing.py") and "from backend.agents import explain" in s:
        print(path, "← معدَّل سابقاً"); return
    for old, new in pairs:
        assert s.count(old) == 1, f"لم أجد النص المتوقع في {path}:\n{old}"
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
    print(path, "← تم التعديل")

patch("backend/agents/drawing.py", [
    ("from backend.config import MODELS, ELEMENTS\n", "from backend.config import MODELS, ELEMENTS\nfrom backend.agents import explain\n"),
    ('    return {"emotion": emotion, "confidence": conf, "elements": top}',
     '    return {"emotion": emotion, "confidence": conf, "elements": top, "explanation": explain.explain(emb, image_path)}'),
])
patch("frontend/src/App.jsx", [
    ("set({ suggestion: s, emotion: s.from_text.emotion, cause",
     "set({ suggestion: s, emotion: s.from_text.confidence >= 0.7 ? s.from_text.emotion : \"\", cause"),
    ("          <h2>المشاعر</h2>\n",
     "          {s.from_drawing?.explanation && <div className=\"sug\">لماذا حكم النموذج على الرسمة هكذا؟ {s.from_drawing.explanation.text}\n"
     "            <div className=\"muted\">هذا وصف لما يراه النموذج في الألوان والمحتوى، وليس تفسيراً لمشاعر الطفل ولا تشخيصاً.</div></div>}\n"
     "          {unsure && <p className=\"muted\">لم نختر المشاعر مسبقاً لأن ثقة النموذج منخفضة؛ اختاري بنفسك.</p>}\n"
     "          <h2>المشاعر</h2>\n"),
])
