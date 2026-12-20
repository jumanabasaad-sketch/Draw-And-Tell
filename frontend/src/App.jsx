import { useRef, useState } from "react";
import Activity, { sceneIcons } from "./Activity";
import Portal from "./Portal";
import Welcome from "./Welcome";
import DrawingCanvas from "./DrawingCanvas";
import { DEMO } from "./demoStory";
import CareAlert from "./CareAlert";
import { hasToken, postActivity, uploadDrawing } from "./portalApi";
import StoryCards from "./StoryCards";
import DrawingVerdict from "./DrawingVerdict";
import { transcribe, suggest, createChild, makeStory, storyAudio, sendFeedback } from "./api";

const NEEDS = ["مساعدة", "مكان هادئ", "اللعب", "الابتعاد", "لا أعرف"];
const CLOSE = ["الأم", "الأب", "الجدة", "المعلمة"];
const ROLES = ["ولي أمر", "معلم(ة)", "أخصائي(ة)"];
const STEP_ORDER = ["welcome", "role", "profile", "drawing", "words", "confirm", "story", "activity", "feedback"];

const pct = (x) => Math.round(x * 100);

function Shell({ step, children }) {
  const i = STEP_ORDER.indexOf(step);
  return (
    <div className="app">
      {step !== "welcome" && (
        <div className="dots" aria-hidden>
          {STEP_ORDER.slice(1).map((s, k) => <span key={s} className={"dot" + (k < i ? " on" : "")} />)}
        </div>
      )}
      {children}
      <div className="footer">أداة مساندة وليست تشخيصية — الاقتراحات يؤكدها البالغ دائماً</div>
    </div>
  );
}

function Mic({ onText, disabled }) {
  const rec = useRef(null);
  const chunks = useRef([]);
  const [on, setOn] = useState(false);
  const [msg, setMsg] = useState("");

  async function toggle() {
    if (on) { rec.current.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      rec.current = new MediaRecorder(stream);
      chunks.current = [];
      rec.current.ondataavailable = (e) => chunks.current.push(e.data);
      rec.current.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setOn(false);
        setMsg("جارٍ تحويل الصوت إلى نص…");
        try {
          const text = await transcribe(new Blob(chunks.current, { type: "audio/webm" }));
          onText(text);
          setMsg("تم. راجعي النص وعدّليه إن لزم.");
        } catch (e) { setMsg("تعذّر تحويل الصوت: " + e.message); }
      };
      rec.current.start();
      setOn(true);
      setMsg("يتم التسجيل… اضغطي مرة أخرى للإيقاف");
    } catch { setMsg("لا يمكن الوصول إلى الميكروفون. اسمحي به من المتصفح أو اكتبي النص."); }
  }
  return (
    <>
      <button className={"btn " + (on ? "" : "ghost")} onClick={toggle} disabled={disabled}>{on ? "⏹ إيقاف التسجيل" : "🎤 تسجيل صوت الطفل"}</button>
      {msg && <p className="muted">{msg}</p>}
    </>
  );
}

const PROFILE_CHOICES = [
  { id: "standard", name: "القياسي", desc: "القصة كاملة بسرعة قراءة عادية." },
  { id: "minimal", name: "كلام قليل", desc: "لمن يتواصل بكلمات قليلة أو بالصور: 4 مشاهد قصيرة وقراءة أبطأ." },
  { id: "simple", name: "كلام بسيط", desc: "لمن يتكلم بجمل قصيرة: 6 مشاهد وقراءة أبطأ قليلاً." },
  { id: "naming", name: "تسمية المشاعر", desc: "لمن يتكلم جيداً ويجد صعوبة في تسمية شعوره: جملة صريحة تسمّي الشعور." },
  { id: "sensory", name: "حسّاس للأصوات", desc: "5 مشاهد هادئة، قراءة أبطأ، وبلا تشغيل تلقائي للصوت." },
];

export default function App() {
  const [step, setStep] = useState("welcome");
  const [portal, setPortal] = useState(false);
  const [kid, setKid] = useState(null);   // الطفل المختار من حسابي
  const [d, setD] = useState({
    commProfile: "standard", role: "", nickname: "", age: "", gender: "m", close: "الأم", prefers: "كلام", consent: false,
    image: null, preview: "", childText: "", note: "",
    emotion: "", cause: "", need: "لا أعرف", elements: [], suggestion: null, childId: null,
  });
  const [story, setStory] = useState(null);
  const [scene, setScene] = useState(0);
  const [variant, setVariant] = useState(0);
  const [audio, setAudio] = useState("");
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState("");
  const [thanks, setThanks] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  const set = (patch) => setD((p) => ({ ...p, ...patch }));
  const go = (s) => { setErr(""); setStep(s); window.scrollTo(0, 0); };
  const run = async (fn) => {
    setBusy(true); setErr("");
    try { await fn(); } catch (e) { setErr(e.message || "حدث خطأ"); } finally { setBusy(false); }
  };
  const Err = () => (err ? <div className="error">{err}</div> : null);

  const buildStory = (v) => run(async () => {
    const res = await makeStory({
      emotion: d.emotion, cause: d.cause, need: d.need, name: d.nickname, gender: d.gender, close: d.close,
      elements: d.elements, variant: v, profile: d.commProfile, childId: d.childId, childText: d.childText,
      suggestedEmotion: d.suggestion?.from_text?.emotion || "", adultNote: d.note,
    });
    if (!res.ok) throw new Error("لم تُعرض القصة لأن فحص الأمان لم يمرّ: " + res.problems.join("، "));
    if (kid?.store_drawings && d.image) { try { await uploadDrawing(kid.id, d.image, d.emotion); } catch { /* الحفظ اختياري */ } }
    setStory(res); setScene(0); setAudio(""); setVariant(v); go("story");
  });

  const wantAudio = () => run(async () => setAudio(await storyAudio(story.scenes, d.gender)));

  const startFromPortal = (c) => {
    setKid(c);
    set({ nickname: c.pseudonym, age: c.age ? String(c.age) : "", gender: c.gender || "m", close: c.close_person || "الأم",
      commProfile: c.comm_profile || "standard", childId: c.id, consent: true, role: "" });
    setPortal(false); go("drawing");
  };
  const startDemo = () => {
    setKid(null);
    set({ nickname: DEMO.name, gender: DEMO.gender, emotion: DEMO.emotion, cause: DEMO.cause, preview: "", image: null });
    setStory({ scenes: DEMO.scenes, session_id: null }); setScene(0); setAudio(""); go("story");
  };
  if (portal) return (<Shell step="role"><Portal onClose={() => setPortal(false)} onStart={startFromPortal} /></Shell>);

  /* ---------- الشاشات ---------- */
  if (step === "welcome") return (
    <Shell step={step}>
      <Welcome onStart={() => go("role")} onDemo={startDemo} onPortal={() => setPortal(true)} />
    </Shell>
  );

  if (step === "role") return (
    <Shell step={step}>
      <div className="card">
        <h2>من يستخدم التطبيق؟</h2>
        {ROLES.map((r) => (
          <button key={r} className={"choice" + (d.role === r ? " on" : "")}
            onClick={() => { set({ role: r, close: r === "معلم(ة)" ? "المعلمة" : d.close }); go("profile"); }}>{r}</button>
        ))}
      </div>
    </Shell>
  );

  if (step === "profile") return (
    <Shell step={step}>
      <div className="card">
        <h2>عن الطفل</h2>
        <label>اسم الطفل أو لقبه (يظهر في القصة فقط)
          <input value={d.nickname} onChange={(e) => set({ nickname: e.target.value })} placeholder="مثال: سامي" /></label>
        <label>العمر (اختياري)
          <input type="number" min="3" max="15" value={d.age} onChange={(e) => set({ age: e.target.value })} /></label>
        <label>طريقة تواصل الطفل (تغيّر طول القصة وسرعة القراءة، وليست تشخيصاً)
          <select value={d.commProfile} onChange={(e) => set({ commProfile: e.target.value })}>
            {PROFILE_CHOICES.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <p className="muted">{PROFILE_CHOICES.find((c) => c.id === d.commProfile)?.desc}</p>
        <div className="row">
          <button className={"choice" + (d.gender === "m" ? " on" : "")} onClick={() => set({ gender: "m" })}>ولد</button>
          <button className={"choice" + (d.gender === "f" ? " on" : "")} onClick={() => set({ gender: "f" })}>بنت</button>
        </div>
        <label>الشخص القريب في القصة
          <select value={d.close} onChange={(e) => set({ close: e.target.value })}>{CLOSE.map((c) => <option key={c}>{c}</option>)}</select></label>
        <label>طريقة تفاعل الطفل
          <select value={d.prefers} onChange={(e) => set({ prefers: e.target.value })}>
            <option>كلام</option><option>صور وإشارات</option></select></label>
        <label className="check">
          <input type="checkbox" checked={d.consent} onChange={(e) => set({ consent: e.target.checked })} />
          <span>أوافق على استخدام المعلومات لإنشاء القصة فقط. لا تُحفظ الصور ولا التسجيلات.</span></label>
        <Err />
        <button className="btn" disabled={busy || !d.nickname.trim() || !d.consent}
          onClick={() => run(async () => {
            const r = await createChild({ pseudonym: "طفل-" + Math.floor(1000 + Math.random() * 9000), age: d.age ? Number(d.age) : null,
              gender: d.gender, closePerson: d.close, prefers: d.prefers, consent: d.consent });
            set({ childId: r.child_id }); go("drawing");
          })}>التالي</button>
      </div>
    </Shell>
  );

  if (step === "drawing") return (
    <Shell step={step}>
      <div className="card">
        <h2>رسمة الطفل</h2>
        <p className="muted">اختياري. الرسمة تعطي اقتراحاً فقط، وتُحذف بعد التحليل.</p>
        {d.preview ? (
          <div className="chosen">
            <img className="preview" src={d.preview} alt="رسمة الطفل" />
            <button className="btn ghost" onClick={() => set({ image: null, preview: "" })}>🔄 اختيار رسمة أخرى</button>
          </div>
        ) : <DrawingCanvas onUse={(f, url) => set({ image: f, preview: url })} />}
        <button className={"btn" + (d.image ? "" : " ghost")} onClick={() => go("words")}>{d.image ? "التالي" : "تخطّي"}</button>
      </div>
    </Shell>
  );

  if (step === "words") return (
    <Shell step={step}>
      <div className="card">
        <h2>ماذا قال الطفل عن رسمته أو مشاعره؟</h2>
        <textarea value={d.childText} onChange={(e) => set({ childText: e.target.value })} placeholder="اكتبي كلام الطفل كما قاله…" />
        <Mic disabled={busy} onText={(t) => set({ childText: (d.childText + " " + t).trim() })} />
        <p className="muted">الطفل الذي لا يتكلم يمكنه الإشارة:</p>
        <div className="row">
          <button className="choice emoji" onClick={() => set({ childText: "أنا سعيد" })}>😊</button>
          <button className="choice emoji" onClick={() => set({ childText: "أنا حزين" })}>😢</button>
        </div>
        <Err />
        <button className="btn" disabled={busy || !d.childText.trim()}
          onClick={() => run(async () => {
            const s = await suggest(d.childText.trim(), d.image);
            set({ suggestion: s, emotion: s.from_text.confidence >= 0.7 ? s.from_text.emotion : "", cause: s.from_text.cause, elements: s.from_drawing?.elements || [] });
            go("confirm");
          })}>{busy ? "جارٍ التحليل…" : "التالي"}</button>
      </div>
    </Shell>
  );

  if (step === "confirm") {
    const s = d.suggestion;
    const unsure = s.from_text.confidence < 0.7;
    const differs = s.from_drawing && s.from_drawing.emotion !== s.from_text.emotion;
    return (
      <Shell step={step}>
        <div className="card">
          <CareAlert care={s.care} />
          <h2>راجعي وأكّدي</h2>
          <p className="muted">ما يلي اقتراحات فقط. عدّلي ما تريدين، ولا تُنشأ القصة إلا بتأكيدك.</p>
          <div className="sug">{s.from_text.emotion ? <>من كلام الطفل: <b>{s.from_text.emotion}</b> ({pct(s.from_text.confidence)}٪)</> : "لم يذكر الطفل شعوراً واضحاً في كلامه"}</div>
          {s.from_drawing && <div className="sug">من الرسمة: <b>{s.from_drawing.emotion}</b> ({pct(s.from_drawing.confidence)}٪)
</div>}
          <DrawingVerdict preview={d.preview} drawing={s.from_drawing} role={d.role} />
          {unsure && <p className="muted">لم نختر المشاعر مسبقاً لأن ثقة النموذج منخفضة؛ اختاري بنفسك.</p>}
          <h2>المشاعر</h2>
          <div className="row">
            {["سعادة", "حزن"].map((e) => (
              <button key={e} className={"choice" + (d.emotion === e ? " on" : "")} onClick={() => set({ emotion: e })}>{e === "سعادة" ? "😊 سعادة" : "😢 حزن"}</button>))}
          </div>
          <label>السبب (بكلمات الطفل)
            <textarea value={d.cause} onChange={(e) => set({ cause: e.target.value })} /></label>
          <label>ماذا يحتاج الطفل الآن؟
            <select value={d.need} onChange={(e) => set({ need: e.target.value })}>{NEEDS.map((n) => <option key={n}>{n}</option>)}</select></label>
          {s.from_drawing?.elements?.length > 0 && (<>
            <p>عناصر ظهرت في الرسمة (اضغطي لتأكيد الصحيح):</p>
            <div className="row">
              {s.from_drawing.elements.map((el) => (
                <button key={el} className={"chip" + (d.elements.includes(el) ? " on" : "")}
                  onClick={() => set({ elements: d.elements.includes(el) ? d.elements.filter((x) => x !== el) : [...d.elements, el] })}>{el}</button>))}
            </div></>)}
          <label>ملاحظتك على الطفل (اختياري، لا تغيّر ما أكّدتِه)
            <textarea value={d.note} onChange={(e) => set({ note: e.target.value })} /></label>
          <Err />
          <button className="btn" disabled={busy || !d.emotion || !d.cause.trim()} onClick={() => buildStory(0)}>
            {busy ? "جارٍ إنشاء القصة…" : "أؤكد وأنشئ القصة"}</button>
        </div>
      </Shell>
    );
  }

  if (step === "story") return (
    <Shell step={step}>
      <StoryCards note={story?.problems?.[0]} scenes={story.scenes} scene={scene} setScene={setScene} preview={d.preview} emotion={d.emotion} name={d.nickname} />
      <div className="card">
        {audio ? <audio controls autoPlay={d.commProfile !== "sensory"} src={audio} style={{ width: "100%" }} />
          : <button className="btn ghost" disabled={busy} onClick={wantAudio}>{busy ? "جارٍ تجهيز الصوت…" : "🔊 استمع للقصة"}</button>}
        <Err />
        <div className="row">
          <button className="btn ghost" disabled={busy} onClick={() => buildStory(variant + 1)}>🔁 قصة أخرى</button>
          <button className="btn ghost" onClick={() => go("activity")}>🎮 نشاط</button>
          <button className="btn" onClick={() => go("feedback")}>انتهينا</button>
        </div>
      </div>
    </Shell>
  );

  if (step === "activity") return (
    <Shell step={step}>
      <Activity onResult={(a, c, t) => { if (kid && hasToken()) postActivity(kid.id, a, c, t, story?.session_id ?? null).catch(() => {}); }} scenes={story.scenes} name={d.nickname} emotion={d.emotion} gender={d.gender} onBack={() => go("story")} />
    </Shell>
  );

  return (
    <Shell step={step}>
      <div className="card">
        {thanks ? (<>
          <h2>شكراً لك 💛</h2>
          <button className="btn" onClick={() => window.location.reload()}>قصة جديدة</button></>) : (<>
          <h2>كيف كانت القصة؟</h2>
          <div className="row">
            {[["😞", 1], ["😐", 2], ["😊", 3]].map(([em, v]) => (
              <button key={v} className={"choice emoji" + (rating === v ? " on" : "")} onClick={() => setRating(v)}>{em}</button>))}
          </div>
          <textarea value={comment} onChange={(e) => setComment(e.target.value)} placeholder="تعليق (اختياري)" />
          <Err />
          <button className="btn" disabled={busy || !rating}
            onClick={() => run(async () => { await sendFeedback(story?.session_id ?? null, rating, comment); setThanks(true); })}>إرسال</button></>)}
      </div>
    </Shell>
  );
}
