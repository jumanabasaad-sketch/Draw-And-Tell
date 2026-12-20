const pct = (x) => Math.round((x || 0) * 100);

function Bar({ label, value, color }) {
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
      <span style={{ width: 80, fontWeight: 700 }}>{label}</span>
      <div style={{ flex: 1, background: "#e8edf6", borderRadius: 10, height: 18, overflow: "hidden" }}>
        <div style={{ width: pct(value) + "%", background: color, height: "100%" }} />
      </div>
      <span style={{ width: 48, textAlign: "left" }}>{pct(value)}٪</span>
    </div>
  );
}

// الرسمة + نسبة الحزن والسعادة + شرح بلغة بسيطة؛ تفاصيل القياس تظهر للأخصائي فقط
export default function DrawingVerdict({ preview, drawing, role }) {
  if (!drawing) return null;
  const probs = drawing.probs || {};
  const isSpecialist = (role || "").startsWith("أخصائي");
  const sections = (drawing.explanation?.long || []).filter((s) => s.level !== "specialist" || isSpecialist);
  return (
    <div className="sug" style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {preview && <img className="preview" src={preview} alt="رسمة الطفل" style={{ maxHeight: 280, objectFit: "contain" }} />}
      <Bar label="😊 سعادة" value={probs["سعادة"]} color="#f5c542" />
      <Bar label="😢 حزن" value={probs["حزن"]} color="#4a7fd4" />
      {sections.map((s) => (
        <div key={s.title} style={s.level === "specialist" ? { borderTop: "1px dashed #c5cfe3", paddingTop: 8, fontSize: 15 } : undefined}>
          <b>{s.title}: </b>{s.body}
        </div>
      ))}
    </div>
  );
}
