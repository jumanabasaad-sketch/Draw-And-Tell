"""يربط واجهة الحسابات (Portal) بـ App.jsx وActivity.jsx. آمن: يتوقف إن لم يجد النص، ولا يعدّل مرتين."""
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
    ('import Activity, { sceneIcons } from "./Activity";',
     'import Activity, { sceneIcons } from "./Activity";\nimport Portal from "./Portal";\nimport { hasToken, postActivity, uploadDrawing } from "./portalApi";'),
    ('  const [step, setStep] = useState("welcome");',
     '  const [step, setStep] = useState("welcome");\n  const [portal, setPortal] = useState(false);\n  const [kid, setKid] = useState(null);   // الطفل المختار من حسابي'),
    ('    setStory(res); setScene(0);',
     '    if (kid?.store_drawings && d.image) { try { await uploadDrawing(kid.id, d.image, d.emotion); } catch { /* الحفظ اختياري */ } }\n    setStory(res); setScene(0);'),
    ('  /* ---------- الشاشات ---------- */',
     '''  const startFromPortal = (c) => {
    setKid(c);
    set({ nickname: c.pseudonym, age: c.age ? String(c.age) : "", gender: c.gender || "m", close: c.close_person || "الأم",
      commProfile: c.comm_profile || "standard", childId: c.id, consent: true, role: "" });
    setPortal(false); go("drawing");
  };
  if (portal) return (<Shell step="role"><Portal onClose={() => setPortal(false)} onStart={startFromPortal} /></Shell>);

  /* ---------- الشاشات ---------- */'''),
    ('        <button className="btn" onClick={() => go("role")}>ابدأ</button>',
     '        <button className="btn" onClick={() => go("role")}>ابدأ</button>\n        <button className="btn ghost" onClick={() => setPortal(true)}>👤 حسابي (ولي أمر · معلم(ة) · أخصائي(ة))</button>'),
    ('<Activity scenes={story.scenes}',
     '<Activity onResult={(a, c, t) => { if (kid && hasToken()) postActivity(kid.id, a, c, t, story?.session_id ?? null).catch(() => {}); }} scenes={story.scenes}'),
], "startFromPortal")

patch("frontend/src/Activity.jsx", [
    ("function Order({ scenes, gender, onDone }) {", "function Order({ scenes, gender, onDone, onResult }) {"),
    ("  const [hint, setHint] = useState(\"\");\n  const next = items[done.length];",
     "  const [hint, setHint] = useState(\"\");\n  const [taps, setTaps] = useState(0);\n  const next = items[done.length];"),
    ("    if (done.includes(c.order)) return;\n    if (c.order === next.order) { setDone([...done, c.order]); setHint(\"\"); }",
     "    if (done.includes(c.order)) return;\n    setTaps(taps + 1);\n    if (c.order === next.order) {\n      const nd = [...done, c.order]; setDone(nd); setHint(\"\");\n      if (nd.length === items.length && onResult) onResult(\"order\", items.length, taps + 1);\n    }"),
    ("function Feeling({ name, emotion, onDone }) {\n  const [msg, setMsg] = useState(\"\");",
     "function Feeling({ name, emotion, onDone, onResult }) {\n  const [tries, setTries] = useState(0);\n  const [msg, setMsg] = useState(\"\");"),
    ("    if (e === emotion) { setOk(true);", "    setTries(tries + 1);\n    if (e === emotion) { setOk(true); if (!ok && onResult) onResult(\"feeling\", 1, tries + 1);"),
    ("export default function Activity({ scenes, name, emotion, gender, onBack }) {",
     "export default function Activity({ scenes, name, emotion, gender, onBack, onResult }) {"),
    ('<Order scenes={scenes} gender={gender} onDone', '<Order scenes={scenes} gender={gender} onResult={onResult} onDone'),
    ('<Feeling name={name} emotion={emotion} onDone', '<Feeling name={name} emotion={emotion} onResult={onResult} onDone'),
], "onResult")
