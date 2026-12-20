import { sceneIcons } from "./Activity";

const THEME = {
  "سعادة": { bg: "linear-gradient(135deg, #fff6d6, #ffe39a)", ink: "#6b4e00" },
  "حزن": { bg: "linear-gradient(135deg, #e6eefb, #c9daf6)", ink: "#25324a" },
};

// القصة كبطاقات مصوّرة: غلاف برسمة الطفل، ثم لكل مشهد لوحة بأيقونات كبيرة ونص واضح، وشريط مصغّر للتنقل
export default function StoryCards({ scenes, scene, setScene, preview, emotion, name, note }) {
  const t = THEME[emotion] || THEME["حزن"];
  return (
    <div className="card" style={{ gap: 14 }}>
      {note && <div className="note">{note}</div>}
      {scene === 0 && (
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          {preview && <img src={preview} alt="رسمة الطفل" style={{ width: 96, height: 96, objectFit: "cover", borderRadius: 16, border: "3px solid #fff", boxShadow: "0 2px 8px rgba(40,60,100,.15)" }} />}
          <div>
            <div style={{ fontWeight: 800, fontSize: 22 }}>قصة {name || "الطفل"}</div>
            <div className="muted">{scenes.length} مشاهد</div>
          </div>
        </div>
      )}
      <div style={{ background: t.bg, color: t.ink, borderRadius: 22, padding: "22px 18px", display: "flex", flexDirection: "column", alignItems: "center", gap: 14, minHeight: 280, justifyContent: "center", position: "relative" }}>
        <span style={{ position: "absolute", top: 12, insetInlineStart: 14, background: "rgba(255,255,255,.75)", borderRadius: 999, padding: "2px 12px", fontSize: 15, fontWeight: 700 }}>
          {scene + 1} / {scenes.length}
        </span>
        <div style={{ fontSize: 84, lineHeight: 1.2, letterSpacing: 6 }} aria-hidden>{sceneIcons(scenes[scene])}</div>
        <div style={{ fontSize: 24, lineHeight: 2, textAlign: "center", fontWeight: 600 }}>{scenes[scene]}</div>
      </div>
      <div style={{ display: "flex", gap: 8, justifyContent: "center", flexWrap: "wrap" }}>
        {scenes.map((s, i) => (
          <button key={i} onClick={() => setScene(i)} aria-label={"المشهد " + (i + 1)}
            style={{ width: 54, height: 54, borderRadius: 14, fontSize: 24, padding: 0, border: i === scene ? "3px solid var(--primary)" : "2px solid #d5dcea", background: i === scene ? "var(--primary-soft)" : "#fff", cursor: "pointer" }}>
            {sceneIcons(s).split(" ")[0]}
          </button>
        ))}
      </div>
      <div className="row">
        <button className="btn ghost" disabled={scene === 0} onClick={() => setScene(scene - 1)}>السابق</button>
        <button className="btn" disabled={scene === scenes.length - 1} onClick={() => setScene(scene + 1)}>التالي</button>
      </div>
    </div>
  );
}
