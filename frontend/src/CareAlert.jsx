// بطاقة تنبيه الرعاية: هادئة وغير تشخيصية، تظهر للبالغ فقط قبل تأكيد القصة.
export default function CareAlert({ care }) {
  if (!care || care.level === "none") return null;
  const urgent = care.level === "urgent";
  return (
    <div className={"care" + (urgent ? " urgent" : "")} role="alert">
      <b>{urgent ? "💛 يستحق هذا انتباهك الآن" : "💛 ملاحظة للبالغ"}</b>
      <p>{care.message}</p>
      <p className="muted">هذا تنبيه آلي من كلام الطفل وليس حكماً بأن شيئاً حدث. القصة التي ستُعرض على الطفل لن تكرّر هذه العبارة.</p>
      {(care.resources || []).map((r) => (
        <div key={r.phone} className="res"><span>{r.name}</span><a href={`tel:${r.phone}`}><b>{r.phone}</b></a></div>
      ))}
    </div>
  );
}
