"""واجهة جديدة: شاشة ترحيب بثلاث خطوات + قصة مثال، لوحة رسم داخل الصفحة، سمة ألوان موحّدة. آمن ولا يعدّل مرتين."""
import pathlib
import re

def edit(path, fn, marker):
    p = pathlib.Path(path); s = p.read_text(encoding="utf-8")
    if marker in s:
        print(path, "← معدَّل سابقاً"); return
    s = fn(s)
    p.write_text(s, encoding="utf-8"); print(path, "← تم التعديل")

def once(s, old, new):
    assert s.count(old) == 1, f"لم أجد النص المتوقع:\n{old}"
    return s.replace(old, new)

def sub_once(s, pattern, new):
    m = list(re.finditer(pattern, s, re.S))
    assert len(m) == 1, f"لم أجد المقطع المتوقع (عدد التطابقات {len(m)}):\n{pattern[:80]}"
    return s[:m[0].start()] + new + s[m[0].end():]

def app(s):
    s = once(s, 'import Portal from "./Portal";', 'import Portal from "./Portal";\nimport Welcome from "./Welcome";\nimport DrawingCanvas from "./DrawingCanvas";\nimport { DEMO } from "./demoStory";')
    s = once(s, '  if (portal) return (', '''  const startDemo = () => {
    setKid(null);
    set({ nickname: DEMO.name, gender: DEMO.gender, emotion: DEMO.emotion, cause: DEMO.cause, preview: "", image: null });
    setStory({ scenes: DEMO.scenes, session_id: null }); setScene(0); setAudio(""); go("story");
  };
  if (portal) return (''')
    s = sub_once(s, r'      <div className="card" style=\{\{ marginTop: 40, textAlign: "center" \}\}>.*?</div>\n(?=    </Shell>)',
                 '      <Welcome onStart={() => go("role")} onDemo={startDemo} onPortal={() => setPortal(true)} />\n')
    s = sub_once(s, r'        <input type="file" accept="image/\*" capture="environment"\n.*?\n        \{d\.preview && <img className="preview" src=\{d\.preview\} alt="رسمة الطفل" />\}\n',
                 '''        {d.preview ? (
          <div className="chosen">
            <img className="preview" src={d.preview} alt="رسمة الطفل" />
            <button className="btn ghost" onClick={() => set({ image: null, preview: "" })}>🔄 اختيار رسمة أخرى</button>
          </div>
        ) : <DrawingCanvas onUse={(f, url) => set({ image: f, preview: url })} />}
''')
    s = once(s, '<button className="btn" onClick={() => go("words")}>{d.image ? "التالي" : "تخطّي"}</button>',
             '<button className={"btn" + (d.image ? "" : " ghost")} onClick={() => go("words")}>{d.image ? "التالي" : "تخطّي"}</button>')
    return s

edit("frontend/src/App.jsx", app, "startDemo")
edit("frontend/src/main.jsx", lambda s: once(s, 'import "./styles.css";', 'import "./styles.css";\nimport "./theme.css";'), "theme.css")
