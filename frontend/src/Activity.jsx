import { useMemo, useRef, useState } from "react";
import { storyAudio } from "./api";

/* أيقونات المشهد: نبحث عن كلمات في نص المشهد (بعد حذف التشكيل) ونأخذ أول 3 أيقونات مختلفة.
   الترتيب: المكان ثم الشخص ثم الفعل أو الشعور. */
const RULES = [
  ["حديقة", "🌳"], ["الصف", "🏫"], ["مدرسة", "🏫"], ["نافذة", "🏠"], ["منزل", "🏠"], ["بيت", "🏠"],
  ["معلمت", "👩‍🏫"], ["جدت", "👵"], ["ابيه", "👨"], ["ابوه", "👨"], ["الاب", "👨"], ["امه", "👩"], ["امها", "👩"], ["الام", "👩"],
  ["ورقة", "🎨"], ["الكرة", "⚽"], ["ضم", "🤗"], ["ابتسم", "😊"], ["ضحك", "😊"], ["فرح", "😊"],
  ["الحزن", "😢"], ["حزن", "😢"], ["تنفس", "😌"], ["هدوء", "😌"], ["هادئ", "😌"],
  ["خفض", "😔"], ["الارض", "😔"], ["الله", "🤲"], ["الدعاء", "🤲"], ["شكرا", "🙏"],
  ["اسمع", "👂"], ["قال", "💬"],
];
export function sceneIcons(text) {
  const t = text.replace(/[\u064B-\u0652\u0670]/g, "").replace(/[أإآ]/g, "ا");
  const out = [];
  for (const [w, e] of RULES) if (t.includes(w) && !out.includes(e)) out.push(e);
  return (out.length ? out : ["⭐"]).slice(0, 3).join(" ");
}

/* زر استماع لمشهد واحد (للطفل الذي لا يقرأ) */
function Listen({ text, gender }) {
  const [src, setSrc] = useState("");
  const [busy, setBusy] = useState(false);
  const a = useRef(null);
  async function play(e) {
    e.stopPropagation();
    if (src) { a.current.currentTime = 0; a.current.play(); return; }
    setBusy(true);
    try { setSrc(await storyAudio([text], gender)); } catch { /* الصوت اختياري */ }
    setBusy(false);
  }
  return (
    <>
      <span role="button" onClick={play} style={{ fontSize: 28, cursor: "pointer" }}>{busy ? "⏳" : "🔊"}</span>
      {src && <audio ref={a} src={src} autoPlay />}
    </>
  );
}

/* نشاطان قصيران مبنيان على القصة نفسها. لا يوجد "خطأ" مؤلم: المحاولة الخاطئة تعطي تشجيعاً فقط.
   لا يُرسل أي شيء إلى الخادم. */

function pick(scenes) {
  const n = scenes.length;
  const idx = [...new Set([0, Math.floor(n / 3), Math.floor((2 * n) / 3), n - 1])];
  return idx.map((i) => ({ order: i, text: scenes[i] }));
}

function shuffled(list) {
  const a = [...list];
  do {
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
  } while (a.length > 1 && a.every((x, i) => x.order === list[i].order));
  return a;
}

/* النشاط 1: رتّبي مشاهد القصة */
function Order({ scenes, gender, onDone, onResult }) {
  const [showText, setShowText] = useState(false);
  const items = useMemo(() => pick(scenes), [scenes]);
  const cards = useMemo(() => shuffled(items), [items]);
  const [done, setDone] = useState([]);       // order المختارة بالترتيب الصحيح
  const [hint, setHint] = useState("");
  const [taps, setTaps] = useState(0);
  const next = items[done.length];

  function tap(c) {
    if (done.includes(c.order)) return;
    setTaps(taps + 1);
    if (c.order === next.order) {
      const nd = [...done, c.order]; setDone(nd); setHint("");
      if (nd.length === items.length && onResult) onResult("order", items.length, taps + 1);
    }
    else setHint("قريب! جرّبي بطاقة أخرى 🌟");
  }
  const finished = done.length === items.length;

  return (
    <div className="card">
      <h2>رتّب القصة</h2>
      <p className="muted">اضغط على الصورة التي حدثت أولاً، ثم التي بعدها…</p>
      <label className="check"><input type="checkbox" checked={showText} onChange={(e) => setShowText(e.target.checked)} /><span>إظهار الكلمات</span></label>
      {cards.map((c) => {
        const place = done.indexOf(c.order);
        return (
          <button key={c.order} className={"choice" + (place >= 0 ? " on" : "")}
            style={{ textAlign: "center", lineHeight: 1.8 }} onClick={() => tap(c)}>
            <div style={{ fontSize: 44 }}>{place >= 0 && <b style={{ fontSize: 24 }}>{place + 1} ✔ </b>}{sceneIcons(c.text)}</div>
            {showText && <div style={{ fontSize: 16 }}>{c.text}</div>}
            <Listen text={c.text} gender={gender} />
          </button>
        );
      })}
      {hint && <div className="note">{hint}</div>}
      {finished && <div className="note">أحسنت! رتّبت القصة كاملة 🎉</div>}
      <button className="btn ghost" onClick={onDone}>رجوع</button>
    </div>
  );
}

/* النشاط 2: كيف شعر بطل القصة؟ */
function Feeling({ name, emotion, onDone, onResult }) {
  const [tries, setTries] = useState(0);
  const [msg, setMsg] = useState("");
  const [ok, setOk] = useState(false);
  const answer = (e) => {
    setTries(tries + 1);
    if (e === emotion) { setOk(true); if (!ok && onResult) onResult("feeling", 1, tries + 1); setMsg(`نعم! ${name} شعر بـ${emotion} في البداية، وكان من الجميل أن يتحدث عن شعوره 💛`); }
    else setMsg("فكّر قليلاً، وانظر إلى بداية القصة مرة أخرى 🌟");
  };
  return (
    <div className="card">
      <h2>كيف شعر {name} في بداية القصة؟</h2>
      <div className="row">
        <button className="choice emoji" onClick={() => answer("سعادة")}>😊</button>
        <button className="choice emoji" onClick={() => answer("حزن")}>😢</button>
      </div>
      {msg && <div className="note">{msg}</div>}
      <button className="btn ghost" onClick={onDone}>{ok ? "رجوع" : "تخطّي"}</button>
    </div>
  );
}

export default function Activity({ scenes, name, emotion, gender, onBack, onResult }) {
  const [mode, setMode] = useState("");
  if (mode === "order") return <Order scenes={scenes} gender={gender} onResult={onResult} onDone={() => setMode("")} />;
  if (mode === "feeling") return <Feeling name={name} emotion={emotion} onResult={onResult} onDone={() => setMode("")} />;
  return (
    <div className="card">
      <h2>🎮 نشاط بعد القصة</h2>
      <p className="muted">نشاط ترفيهي قصير مبني على قصة اليوم. ليس اختباراً ولا تقييماً للطفل.</p>
      <button className="btn" onClick={() => setMode("order")}>🧩 رتّب مشاهد القصة</button>
      <button className="btn" onClick={() => setMode("feeling")}>😊😢 كيف شعر البطل؟</button>
      <button className="btn ghost" onClick={onBack}>رجوع للقصة</button>
    </div>
  );
}
