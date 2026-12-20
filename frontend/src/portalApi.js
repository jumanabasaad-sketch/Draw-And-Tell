// واجهة الحسابات. الرمز يُحفظ في sessionStorage (يزول بإغلاق التبويب).
const BASE = import.meta.env.VITE_API_URL || "http://127.0.0.1:8002";
let token = "";
try { token = sessionStorage.getItem("dt_token") || ""; } catch { /* قد يكون التخزين محظوراً */ }

export const hasToken = () => !!token;
export function logout() { token = ""; try { sessionStorage.removeItem("dt_token"); } catch { /* */ } }

async function call(path, { method = "GET", body, raw } = {}) {
  const res = await fetch(`${BASE}${path}`, {
    method,
    headers: { ...(body ? { "Content-Type": "application/json" } : {}), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const e = await res.json().catch(() => ({}));
    const err = new Error(e.detail || `خطأ ${res.status}`); err.status = res.status; throw err;
  }
  return raw ? res : res.json();
}

export async function login(username, password) {
  const r = await call("/auth/login", { method: "POST", body: { username, password } });
  token = r.token; try { sessionStorage.setItem("dt_token", token); } catch { /* */ }
  return r.user;
}
export const register = (username, display_name, role, password) =>
  call("/auth/register", { method: "POST", body: { username, display_name, role, password } });
export const me = () => call("/me");
export const myChildren = () => call("/my/children");
export const addChild = (c) => call("/my/children", { method: "POST", body: c });
export const childProfile = (id) => call(`/my/children/${id}/profile`);
export const shareChild = (id, username) => call(`/my/children/${id}/share/${encodeURIComponent(username)}`, { method: "POST" });
export const setCommProfile = (id, pid) => call(`/my/children/${id}/comm-profile/${pid}`, { method: "PUT" });
export const addNote = (id, text) => call(`/my/children/${id}/notes`, { method: "POST", body: { text } });
export const exportChild = (id) => call(`/my/children/${id}/export`);
export const deleteChild = (id) => call(`/my/children/${id}`, { method: "DELETE" });
export const postActivity = (id, activity, correct, total, sessionId = null) =>
  call(`/my/children/${id}/activity`, { method: "POST", body: { activity, correct, total, session_id: sessionId } });
export async function uploadDrawing(id, file, emotion = "") {
  const form = new FormData(); form.append("image", file);
  const res = await fetch(`${BASE}/my/children/${id}/drawings?emotion=${encodeURIComponent(emotion)}`,
    { method: "POST", headers: { Authorization: `Bearer ${token}` }, body: form });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || `خطأ ${res.status}`);
}
export async function drawingUrl(id, did) {
  const res = await call(`/my/children/${id}/drawings/${did}`, { raw: true });
  return URL.createObjectURL(await res.blob());
}
