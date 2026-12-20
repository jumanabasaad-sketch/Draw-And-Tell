import { useEffect, useState } from "react";
import "./portal.css";
import * as P from "./portalApi";

const ROLE_AR = { parent: "ولي أمر", teacher: "معلم(ة)", specialist: "أخصائي(ة)" };
const EM_CLASS = { سعادة: "warm", حزن: "cool" };
const COMM = [["standard", "القياسي"], ["minimal", "كلام قليل"], ["simple", "كلام بسيط"], ["naming", "تسمية المشاعر"], ["sensory", "حسّاس للأصوات"]];
const day = (iso) => (iso || "").slice(0, 10);

function Img({ cid, did }) {
  const [src, setSrc] = useState("");
  useEffect(() => { let on = true; P.drawingUrl(cid, did).then((u) => on && setSrc(u)).catch(() => {}); return () => { on = false; }; }, [cid, did]);
  return src ? <img src={src} alt="رسمة سابقة" /> : <div className="muted">…</div>;
}

function Auth({ onUser }) {
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ username: "", display_name: "", role: "parent", password: "" });
  const [msg, setMsg] = useState(""); const [busy, setBusy] = useState(false);
  const set = (p) => setF((x) => ({ ...x, ...p }));
  async function submit() {
    setBusy(true); setMsg("");
    try {
      if (mode === "register") {
        const r = await P.register(f.username, f.display_name || f.username, f.role, f.password);
        if (!r.approved) { setMsg("تم إنشاء الحساب. حساب الأخصائي ينتظر موافقة المشرف قبل الدخول."); setMode("login"); setBusy(false); return; }
      }
      onUser(await P.login(f.username, f.password));
    } catch (e) { setMsg(e.message); } finally { setBusy(false); }
  }
  return (
    <div className="card">
      <h2>{mode === "login" ? "تسجيل الدخول" : "حساب جديد"}</h2>
      <label>اسم المستخدم<input value={f.username} onChange={(e) => set({ username: e.target.value })} autoComplete="username" /></label>
      {mode === "register" && (<>
        <label>الاسم الظاهر<input value={f.display_name} onChange={(e) => set({ display_name: e.target.value })} /></label>
        <label>أنا
          <select value={f.role} onChange={(e) => set({ role: e.target.value })}>
            {Object.entries(ROLE_AR).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label></>)}
      <label>كلمة المرور (6 أحرف على الأقل)<input type="password" value={f.password} onChange={(e) => set({ password: e.target.value })} autoComplete="current-password" /></label>
      {msg && <div className="note">{msg}</div>}
      <button className="btn" disabled={busy || !f.username || f.password.length < 6} onClick={submit}>{mode === "login" ? "دخول" : "إنشاء الحساب"}</button>
      <button className="btn ghost" onClick={() => { setMode(mode === "login" ? "register" : "login"); setMsg(""); }}>
        {mode === "login" ? "ليس لدي حساب" : "لدي حساب"}</button>
    </div>
  );
}

function NewChild({ onDone, onCancel }) {
  const [c, setC] = useState({ pseudonym: "", age: "", gender: "m", close_person: "الأم", prefers: "كلام", comm_profile: "standard", store_history: false, store_drawings: false, research_consent: false });
  const [err, setErr] = useState("");
  const set = (p) => setC((x) => ({ ...x, ...p }));
  return (
    <div className="card">
      <h2>إضافة طفل</h2>
      <label>الاسم أو اللقب (يظهر في القصة) <input value={c.pseudonym} onChange={(e) => set({ pseudonym: e.target.value })} /></label>
      <label>العمر <input type="number" min="3" max="15" value={c.age} onChange={(e) => set({ age: e.target.value })} /></label>
      <div className="row">
        <button className={"choice" + (c.gender === "m" ? " on" : "")} onClick={() => set({ gender: "m" })}>ولد</button>
        <button className={"choice" + (c.gender === "f" ? " on" : "")} onClick={() => set({ gender: "f" })}>بنت</button>
      </div>
      <label>طريقة التواصل (تغيّر طول القصة وسرعتها وليست تشخيصاً)
        <select value={c.comm_profile} onChange={(e) => set({ comm_profile: e.target.value })}>{COMM.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
      <label className="check"><input type="checkbox" checked={c.store_history} onChange={(e) => set({ store_history: e.target.checked })} />
        <span>أوافق على حفظ سجل الجلسات (الشعور والسبب والقصة) لمتابعة التقدم.</span></label>
      <label className="check"><input type="checkbox" checked={c.store_drawings} onChange={(e) => set({ store_drawings: e.target.checked })} />
        <span>أوافق على حفظ رسمات الطفل (اختياري). أستطيع حذف كل شيء في أي وقت.</span></label>
      <label className="check"><input type="checkbox" checked={c.research_consent} onChange={(e) => set({ research_consent: e.target.checked })} />
        <span>اختياري: أوافق على استخدام بيانات طفلي المجهولة (الشعور والفئة العمرية فقط، بلا اسم ولا نصوص ولا رسمات) لتحسين التطبيق.</span></label>
      {err && <div className="error">{err}</div>}
      <button className="btn" disabled={!c.pseudonym.trim()} onClick={async () => {
        try { await P.addChild({ ...c, age: c.age ? Number(c.age) : null }); onDone(); } catch (e) { setErr(e.message); }
      }}>حفظ</button>
      <button className="btn ghost" onClick={onCancel}>إلغاء</button>
    </div>
  );
}

function Child({ user, child, onBack, onStart, onDeleted }) {
  const [p, setP] = useState(null); const [tab, setTab] = useState("sum"); const [err, setErr] = useState(""); const [msg, setMsg] = useState("");
  const [note, setNote] = useState(""); const [share, setShare] = useState("");
  const isSpec = user.role === "specialist", isParent = user.role === "parent";
  const load = () => P.childProfile(child.id).then(setP).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, [child.id]);
  if (!p) return <div className="card">{err || "…"}<button className="btn ghost" onClick={onBack}>رجوع</button></div>;

  const emo = p.sessions.filter((s) => s.emotion_confirmed);
  const happy = emo.filter((s) => s.emotion_confirmed === "سعادة").length;
  const tabs = [["sum", "ملخص"], ["hist", "السجل"], ["prog", "التقدم"], ["draw", "الرسمات"],
    ...(isSpec ? [["notes", "ملاحظات مهنية"]] : []), ["set", "إعدادات"]];

  return (
    <>
      <div className="card">
        <div className="who"><span>{p.child.pseudonym}{p.child.age ? ` · ${p.child.age} سنوات` : ""}</span>
          <span className="pill">{COMM.find((c) => c[0] === p.comm_profile)?.[1]}</span></div>
        <button className="btn" onClick={() => onStart({ ...child, comm_profile: p.comm_profile, gender: p.child.gender, close_person: p.child.close_person, store_drawings: p.consent.drawings })}>🎨 ابدأ جلسة جديدة</button>
        <div className="tabs">{tabs.map(([k, v]) => <button key={k} className={"tab" + (tab === k ? " on" : "")} onClick={() => setTab(k)}>{v}</button>)}</div>
      </div>
      {err && <div className="error">{err}</div>}
      {msg && <div className="note">{msg}</div>}

      {tab === "sum" && (
        <div className="card">
          {!p.consent.history ? <p className="muted">لم يُفعَّل حفظ السجل لهذا الطفل، فلا توجد بيانات سابقة.</p> : emo.length === 0 ? <p className="muted">لا توجد جلسات بعد.</p> : (<>
            <p><b>{emo.length}</b> جلسة مؤكَّدة: <b>{happy}</b> بمشاعر سعادة و<b>{emo.length - happy}</b> بمشاعر حزن.</p>
            <p className="muted">آخر جلسة: {day(emo[0].created_at)} — {emo[0].emotion_confirmed}{emo[0].cause_confirmed ? ` (${emo[0].cause_confirmed})` : ""}</p></>)}
          <p className="muted">هذه ملاحظات من الجلسات التي أكّدها البالغ، وليست تقييماً لحالة الطفل.</p>
        </div>)}

      {tab === "hist" && (
        <div className="card">
          {p.sessions.length === 0 && <p className="muted">لا توجد جلسات محفوظة.</p>}
          {p.sessions.map((s) => (
            <div key={s.id} className="sess">
              <span className={"pill " + (EM_CLASS[s.emotion_confirmed] || "")}>{s.emotion_confirmed || "—"}</span>{" "}
              <span className="muted">{day(s.created_at)}</span>
              {s.cause_confirmed && <div>السبب: {s.cause_confirmed}</div>}
              {s.need_confirmed && <div>الحاجة: {s.need_confirmed}</div>}
              {s.adult_note && <div className="muted">ملاحظة: {s.adult_note}</div>}
            </div>))}
        </div>)}

      {tab === "prog" && (
        <div className="card">
          <h3>نشاطات ما بعد القصة</h3>
          {p.progress.length === 0 ? <p className="muted">لا توجد نتائج نشاطات بعد.</p> : (<>
            <div className="bars">{p.progress.map((x) => <div key={x.day} className="bar" style={{ height: `${Math.max(6, x.accuracy * 100)}%` }}><span>{Math.round(x.accuracy * 100)}٪</span></div>)}</div>
            <div className="bars-x">{p.progress.map((x) => <div key={x.day}>{x.day.slice(5)}</div>)}</div>
            <p className="muted">النسبة = الإجابات الصحيحة من أول محاولة في ذلك اليوم. هي مؤشر لعب ومتابعة، وليست اختباراً. المراجع المتاحة عن تدريب التعرّف على المشاعر تُظهر أثراً محتملاً في عيّنات صغيرة وليس أكيداً.</p></>)}
        </div>)}

      {tab === "draw" && (
        <div className="card">
          {!p.consent.drawings ? <p className="muted">لم يُفعَّل حفظ الرسمات لهذا الطفل.</p> : p.drawings.length === 0 ? <p className="muted">لا توجد رسمات محفوظة.</p> : (
            <div className="thumbs">{p.drawings.map((d) => <div key={d.id}><Img cid={child.id} did={d.id} /><div className="muted">{day(d.created_at)} {d.emotion}</div></div>)}</div>)}
        </div>)}

      {tab === "notes" && isSpec && (
        <div className="card">
          <textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="ملاحظة مهنية (تظهر للأخصائيين فقط)" />
          <button className="btn" disabled={!note.trim()} onClick={async () => { try { await P.addNote(child.id, note); setNote(""); load(); } catch (e) { setErr(e.message); } }}>إضافة</button>
          {(p.notes || []).map((n) => <div key={n.id} className="sess"><div>{n.text}</div><div className="muted">{n.author} · {day(n.created_at)}</div></div>)}
        </div>)}

      {tab === "set" && (
        <div className="card">
          {isSpec ? (
            <label>ملف التواصل
              <select value={p.comm_profile} onChange={async (e) => { try { await P.setCommProfile(child.id, e.target.value); setMsg("تم تعديل ملف التواصل"); load(); } catch (x) { setErr(x.message); } }}>
                {COMM.map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select></label>
          ) : <p className="muted">ملف التواصل يعدّله الأخصائي. الحالي: {COMM.find((c) => c[0] === p.comm_profile)?.[1]}</p>}
          {isSpec && <button className="btn ghost" onClick={async () => {
            const data = await P.exportChild(child.id);
            const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
            a.download = `child-${child.id}.json`; a.click();
          }}>تصدير بيانات الطفل (JSON)</button>}
          {isParent && (<>
            <label>مشاركة الملف مع معلم(ة) أو أخصائي(ة) (باسم المستخدم)
              <input value={share} onChange={(e) => setShare(e.target.value)} /></label>
            <button className="btn ghost" disabled={!share.trim()} onClick={async () => { try { await P.shareChild(child.id, share.trim()); setMsg("تمت المشاركة"); setShare(""); } catch (e) { setErr(e.message); } }}>مشاركة</button>
            <button className="btn danger" onClick={async () => {
              if (!window.confirm("سيُحذف الطفل وكل جلساته ورسماته ونتائجه نهائياً. متأكدة؟")) return;
              try { await P.deleteChild(child.id); onDeleted(); } catch (e) { setErr(e.message); }
            }}>حذف كل بيانات الطفل</button></>)}
        </div>)}

      <button className="btn ghost" onClick={onBack}>رجوع للأطفال</button>
    </>
  );
}

export default function Portal({ onClose, onStart }) {
  const [user, setUser] = useState(null); const [kids, setKids] = useState([]); const [view, setView] = useState("home");
  const [child, setChild] = useState(null); const [err, setErr] = useState("");
  useEffect(() => { if (P.hasToken()) P.me().then(setUser).catch(() => P.logout()); }, []);
  const refresh = () => P.myChildren().then(setKids).catch((e) => setErr(e.message));
  useEffect(() => { if (user) refresh(); }, [user]);

  if (!user) return (<><Auth onUser={setUser} /><button className="btn ghost" onClick={onClose}>رجوع</button></>);
  return (
    <>
      <div className="card who"><span>{user.display_name} · {ROLE_AR[user.role]}</span>
        <button className="tab" onClick={() => { P.logout(); setUser(null); }}>خروج</button></div>
      {err && <div className="error">{err}</div>}
      {view === "new" && <NewChild onDone={() => { setView("home"); refresh(); }} onCancel={() => setView("home")} />}
      {view === "child" && child && <Child user={user} child={child} onBack={() => { setView("home"); refresh(); }}
        onStart={(c) => onStart(c)} onDeleted={() => { setView("home"); refresh(); }} />}
      {view === "home" && (
        <div className="card">
          <h2>الأطفال</h2>
          {kids.length === 0 && <p className="muted">{user.role === "parent" ? "أضيفي طفلك الأول." : "لا توجد ملفات مشاركة معك بعد. اطلبي من ولي الأمر مشاركة الملف باسم المستخدم الخاص بك."}</p>}
          {kids.map((k) => <button key={k.id} className="kid" onClick={() => { setChild(k); setView("child"); }}><b>{k.pseudonym}</b><span className="muted">{k.age ? `${k.age} سنوات` : ""}</span></button>)}
          {user.role !== "teacher" && <button className="btn" onClick={() => setView("new")}>＋ إضافة طفل</button>}
          <button className="btn ghost" onClick={onClose}>رجوع للتطبيق</button>
        </div>)}
    </>
  );
}
