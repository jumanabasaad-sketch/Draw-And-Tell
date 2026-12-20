"""يطبّق: (1) استبدال عبارة السبب عند فشل فحص الأمان بعبارة عامة + إخبار البالغ، (2) عرض الملاحظة فوق بطاقات القصة.
آمن للتكرار. شغّله من مجلد المشروع: python patch_final.py"""
import pathlib, re
done = []

# 1) orchestrator: غلاف حول make_story الحالي (لا يعتمد على شكله الداخلي)
p = pathlib.Path("backend/orchestrator.py"); s = p.read_text(encoding="utf-8")
if "_make_story_base" not in s:
    s = s.replace("def make_story(", "def _make_story_base(", 1)
    s += '''

def make_story(confirmed, name, gender="m", close="الأم", variant=0):
    """يجرّب القصة؛ إن فشل الفحص بسبب عبارة السبب نفسها (مثل "مات جدي") نستبدلها بعبارة عامة ونخبر البالغ."""
    scenes, problems = _make_story_base(confirmed, name, gender, close, variant)
    if scenes is not None or not confirmed.get("cause"):
        return scenes, problems
    cause_ok = safety.check_story(confirmed["cause"], confirmed)[0]
    if cause_ok:
        return scenes, problems
    c2 = dict(confirmed); c2["cause"] = care.NEUTRAL_CAUSE
    scenes2, p2 = _make_story_base(c2, name, gender, close, variant)
    if scenes2 is not None:
        return scenes2, ["استُبدلت عبارة السبب بعبارة عامة لأنها تحتوي لفظاً لا يناسب القصة (" + "، ".join(problems) + ")"]
    return scenes, problems
'''
    p.write_text(s, encoding="utf-8"); done.append("orchestrator")
# 2) واجهة: تمرير الملاحظة
a = pathlib.Path("frontend/src/App.jsx"); t = a.read_text(encoding="utf-8")
if "note={story?.problems" not in t and "<StoryCards" in t:
    a.write_text(t.replace("<StoryCards", "<StoryCards note={story?.problems?.[0]}", 1), encoding="utf-8"); done.append("App.jsx")
c = pathlib.Path("frontend/src/StoryCards.jsx"); u = c.read_text(encoding="utf-8")
if "note" not in u.split("export default")[1][:200]:
    u = u.replace("preview, emotion, name })", "preview, emotion, name, note })", 1)
    u = u.replace('<div className="card" style={{ gap: 14 }}>', '<div className="card" style={{ gap: 14 }}>\n      {note && <div className="note">{note}</div>}', 1)
    c.write_text(u, encoding="utf-8"); done.append("StoryCards.jsx")
print("طُبّق:", done or "لا شيء (مطبّق سابقاً)")
