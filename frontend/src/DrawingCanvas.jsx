import { useEffect, useRef, useState } from "react";

const COLORS = ["#25324a", "#e4572e", "#f5a623", "#f5c542", "#4caf7d", "#4a7fd4", "#7b5cd6", "#f06292", "#8d5a3b"];
const SIZES = [["رفيع", 4], ["وسط", 10], ["عريض", 22]];
const W = 800, H = 520, MAX_UNDO = 25;

// لوحة رسم داخل الصفحة تعمل بالإصبع والفأرة والقلم. تعيد ملف JPEG عبر onUse عند الضغط على "استخدمي الرسمة".
export default function DrawingCanvas({ onUse }) {
  const ref = useRef(null);
  const state = useRef({ drawing: false, last: null });
  const undo = useRef([]);
  const [color, setColor] = useState(COLORS[0]);
  const [size, setSize] = useState(10);
  const [eraser, setEraser] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [canUndo, setCanUndo] = useState(false);

  const ctx = () => ref.current.getContext("2d", { willReadFrequently: true });
  useEffect(() => { const c = ctx(); c.fillStyle = "#fff"; c.fillRect(0, 0, W, H); }, []);

  const pos = (e) => {
    const r = ref.current.getBoundingClientRect();
    return [(e.clientX - r.left) * (W / r.width), (e.clientY - r.top) * (H / r.height)];
  };
  const snapshot = () => {
    undo.current.push(ctx().getImageData(0, 0, W, H));
    if (undo.current.length > MAX_UNDO) undo.current.shift();
    setCanUndo(true);
  };
  const down = (e) => {
    e.preventDefault();
    ref.current.setPointerCapture(e.pointerId);
    snapshot();
    state.current = { drawing: true, last: pos(e) };
    draw(e);
  };
  const draw = (e) => {
    if (!state.current.drawing) return;
    const c = ctx(), [x, y] = pos(e), [lx, ly] = state.current.last;
    c.lineCap = c.lineJoin = "round";
    c.lineWidth = eraser ? size * 1.6 : size;
    c.strokeStyle = eraser ? "#fff" : color;
    c.beginPath(); c.moveTo(lx, ly); c.lineTo(x + 0.01, y + 0.01); c.stroke();
    state.current.last = [x, y];
    setDirty(true);
  };
  const up = () => { state.current.drawing = false; };
  const doUndo = () => {
    const img = undo.current.pop();
    if (img) ctx().putImageData(img, 0, 0);
    setCanUndo(undo.current.length > 0);
    if (!undo.current.length) setDirty(false);
  };
  const clear = () => { snapshot(); const c = ctx(); c.fillStyle = "#fff"; c.fillRect(0, 0, W, H); setDirty(false); };
  const use = () => ref.current.toBlob((b) => {
    const f = new File([b], "drawing.jpg", { type: "image/jpeg" });
    onUse(f, URL.createObjectURL(f));
  }, "image/jpeg", 0.92);
  const pick = (e) => { const f = e.target.files?.[0]; if (f) onUse(f, URL.createObjectURL(f)); e.target.value = ""; };

  return (
    <div className="canvas-wrap">
      <canvas ref={ref} width={W} height={H} className="canvas" aria-label="لوحة الرسم"
        onPointerDown={down} onPointerMove={draw} onPointerUp={up} onPointerCancel={up} onPointerLeave={up} />
      <div className="swatches" role="group" aria-label="الألوان">
        {COLORS.map((c) => (
          <button key={c} className={"swatch" + (!eraser && color === c ? " on" : "")} style={{ background: c }}
            aria-label={`لون ${c}`} onClick={() => { setColor(c); setEraser(false); }} />))}
      </div>
      <div className="tools">
        {SIZES.map(([n, v]) => <button key={v} className={"tool" + (size === v ? " on" : "")} onClick={() => setSize(v)}>{n}</button>)}
        <button className={"tool" + (eraser ? " on" : "")} onClick={() => setEraser(!eraser)}>🧽 ممحاة</button>
        <button className="tool" disabled={!canUndo} onClick={doUndo}>↩️ تراجع</button>
        <button className="tool" disabled={!dirty} onClick={clear}>🗑️ مسح</button>
      </div>
      <button className="btn" disabled={!dirty} onClick={use}>✅ استخدمي هذه الرسمة</button>
      <div className="row">
        <label className="btn ghost filebtn">📁 من الألبوم<input type="file" accept="image/*" hidden onChange={pick} /></label>
        <label className="btn ghost filebtn">📷 تصوير<input type="file" accept="image/*" capture="environment" hidden onChange={pick} /></label>
      </div>
    </div>
  );
}
