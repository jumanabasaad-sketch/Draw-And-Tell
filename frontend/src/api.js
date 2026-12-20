// جسر الاتصال بين الواجهة والخلفية. كل شاشة تستدعي هذه الدوال فقط.
const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8002";

async function check(res) {
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `خطأ ${res.status}`);
  }
  return res;
}

// 1) تسجيل صوت الطفل -> نص (blob من MediaRecorder)
export async function transcribe(blob) {
  const form = new FormData();
  form.append("audio_file", blob, "child.webm");
  const res = await check(await fetch(`${BASE}/transcribe`, { method: "POST", body: form }));
  return (await res.json()).text;
}

// 2) اقتراحات من كلام الطفل (+ رسمة اختيارية). اقتراحات فقط.
export async function suggest(childText, imageFile) {
  const form = new FormData();
  form.append("child_text", childText);
  if (imageFile) form.append("image", imageFile);
  const res = await check(await fetch(`${BASE}/suggest`, { method: "POST", body: form }));
  return res.json(); // { from_text: {emotion, confidence, cause}, from_drawing: {emotion, confidence, elements} | null }
}

// 3) ملف الطفل بموافقة ولي الأمر (إن كان الحفظ مغلقاً يرجع child_id = null)
export async function createChild({ pseudonym, age, gender, closePerson, prefers, consent }) {
  const res = await check(await fetch(`${BASE}/children`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pseudonym, age, gender, close_person: closePerson, prefers, consent }),
  }));
  return res.json();
}

// 4) القصة، بعد أن يؤكد البالغ المشاعر والسبب والحاجة
let lastEmotion = "";
let lastName = "";   // نتذكر اسم الطفل ليبقى بلا تشكيل عند قراءة القصة
let lastProfile = "standard";
export async function makeStory(p) {
  lastName = p.name || "";
  lastEmotion = p.emotion || "";
  lastProfile = p.profile || "standard";
  const res = await check(await fetch(`${BASE}/story`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      emotion: p.emotion, cause: p.cause, need: p.need || "", name: p.name,
      gender: p.gender, close: p.close, elements: p.elements || [], variant: p.variant || 0,
      child_id: p.childId ?? null, child_text: p.childText || "",
      suggested_emotion: p.suggestedEmotion || "", adult_note: p.adultNote || "", profile: p.profile || "standard",
    }),
  }));
  return res.json(); // { ok, scenes, problems, session_id }
}

// 5) صوت القصة -> رابط يصلح لعنصر <audio src=...>
export async function storyAudio(scenes, gender) {
  const res = await check(await fetch(`${BASE}/audio`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenes, gender, name: lastName, emotion: lastEmotion, profile: lastProfile }),
  }));
  return URL.createObjectURL(await res.blob());
}

// 6) تقييم (1 إلى 3)
export async function sendFeedback(sessionId, rating, comment = "") {
  const res = await check(await fetch(`${BASE}/feedback`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, rating, comment }),
  }));
  return res.json();
}

// 7) لوحة المشرف
export async function adminSessions(token) {
  const res = await check(await fetch(`${BASE}/admin/sessions`, { headers: { "X-Admin-Token": token } }));
  return res.json();
}
