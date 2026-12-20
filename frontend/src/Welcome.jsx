// شاشة الترحيب: فكرة التطبيق في ثلاث خطوات، وطريقة سريعة لتجربته دون رسمة.
const STEPS = [
  ["١", "🖍️", "ارسمي", "ارسمي مع الطفل أو ارفعي رسمته"],
  ["٢", "💬", "احكِ", "اكتبي كلامه أو سجّليه، وأكّدي مشاعره"],
  ["٣", "📖", "قصتي", "قصة قصيرة هادئة تُقرأ بصوت جميل"],
];

export default function Welcome({ onStart, onDemo, onPortal }) {
  return (
    <>
      <header className="hero">
        <div className="logo" aria-hidden>🖍️</div>
        <h1>أرسم وأحكي</h1>
        <p className="tag">رسمة الطفل وكلماته تتحوّل إلى قصة قصيرة تساعده على التعبير عن مشاعره</p>
      </header>
      <div className="steps">
        {STEPS.map(([n, icon, t, s]) => (
          <div key={n} className="step">
            <span className="num">{n}</span>
            <span className="ico" aria-hidden>{icon}</span>
            <b>{t}</b>
            <span className="muted">{s}</span>
          </div>
        ))}
      </div>
      <div className="card">
        <p className="muted" style={{ textAlign: "center" }}>أنتِ من يقرّر: النظام يقترح فقط، والقصة تُبنى مما تؤكّدينه أنتِ.</p>
        <button className="btn" onClick={onStart}>ابدأ</button>
        <button className="btn ghost" onClick={onDemo}>✨ جرّب قصة مثال</button>
        <button className="btn link" onClick={onPortal}>👤 حسابي</button>
      </div>
    </>
  );
}
