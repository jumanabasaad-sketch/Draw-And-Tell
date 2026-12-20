"""يضيف ملفات التواصل إلى main.py وspeech.py وapi.js وApp.jsx. آمن: يتوقف إن لم يجد النص المتوقع، ولا يعدّل مرتين."""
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

patch("backend/agents/speech.py", [
    ('async def story_to_audio(scenes, gender="m"):', 'async def story_to_audio(scenes, gender="m", rate="-10%"):'),
    ('VOICES["m"]), rate="-10%")', 'VOICES["m"]), rate=rate)'),
], 'rate="-10%"):')

patch("backend/main.py", [
    ("    adult_note: str = \"\"     # ملاحظة البالغ: لا تغيّر ما أكّده\n",
     "    adult_note: str = \"\"     # ملاحظة البالغ: لا تغيّر ما أكّده\n    profile: str = \"standard\"   # ملف التواصل (backend/profiles.py)\n"),
    ("        req.name, req.gender, req.close, req.variant)\n    session_id = None",
     "        req.name, req.gender, req.close, req.variant)\n    if scenes:\n        scenes = profiles.apply(scenes, req.profile, req.emotion)\n    session_id = None"),
    ("    emotion: str = \"\"     # مشاعر القصة المؤكدة: تحدد سرعة السرد ونبرته\n",
     "    emotion: str = \"\"     # مشاعر القصة المؤكدة: تحدد سرعة السرد ونبرته\n    profile: str = \"standard\"\n"),
    ("        data = await speech.story_to_audio(req.scenes, req.gender)\n    else:",
     "        data = await speech.story_to_audio(req.scenes, req.gender, profiles.rate(req.profile))\n    else:"),
    ("from backend.agents import speech, voice", "from backend import profiles\nfrom backend.agents import speech, voice"),
], "profiles.apply")

patch("frontend/src/api.js", [
    ("  lastEmotion = p.emotion || \"\";\n", "  lastEmotion = p.emotion || \"\";\n  lastProfile = p.profile || \"standard\";\n"),
    ("adult_note: p.adultNote || \"\",", "adult_note: p.adultNote || \"\", profile: p.profile || \"standard\","),
    ("name: lastName, emotion: lastEmotion }", "name: lastName, emotion: lastEmotion, profile: lastProfile }"),
    ("export async function makeStory(p) {", "let lastProfile = \"standard\";\nexport async function makeStory(p) {"),
], "lastProfile")

CHOICES = '''const PROFILE_CHOICES = [
  { id: "standard", name: "القياسي", desc: "القصة كاملة بسرعة قراءة عادية." },
  { id: "minimal", name: "كلام قليل", desc: "لمن يتواصل بكلمات قليلة أو بالصور: 4 مشاهد قصيرة وقراءة أبطأ." },
  { id: "simple", name: "كلام بسيط", desc: "لمن يتكلم بجمل قصيرة: 6 مشاهد وقراءة أبطأ قليلاً." },
  { id: "naming", name: "تسمية المشاعر", desc: "لمن يتكلم جيداً ويجد صعوبة في تسمية شعوره: جملة صريحة تسمّي الشعور." },
  { id: "sensory", name: "حسّاس للأصوات", desc: "5 مشاهد هادئة، قراءة أبطأ، وبلا تشغيل تلقائي للصوت." },
];

export default function App() {'''
SELECT = '''        <label>طريقة تواصل الطفل (تغيّر طول القصة وسرعة القراءة، وليست تشخيصاً)
          <select value={d.commProfile} onChange={(e) => set({ commProfile: e.target.value })}>
            {PROFILE_CHOICES.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <p className="muted">{PROFILE_CHOICES.find((c) => c.id === d.commProfile)?.desc}</p>
        <div className="row">
          <button className={"choice" + (d.gender === "m"'''
patch("frontend/src/App.jsx", [
    ("export default function App() {", CHOICES),
    ("    role: \"\", nickname: \"\",", "    commProfile: \"standard\", role: \"\", nickname: \"\","),
    ("elements: d.elements, variant: v, childId: d.childId,", "elements: d.elements, variant: v, profile: d.commProfile, childId: d.childId,"),
    ("        <div className=\"row\">\n          <button className={\"choice\" + (d.gender === \"m\"", SELECT),
    ("<audio controls autoPlay src={audio}", "<audio controls autoPlay={d.commProfile !== \"sensory\"} src={audio}"),
], "PROFILE_CHOICES")
