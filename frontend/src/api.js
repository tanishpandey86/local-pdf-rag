const API = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function req(path, opts) {
  const r = await fetch(API + path, opts);
  if (!r.ok) {
    let detail = "Request failed";
    try {
      const d = (await r.json()).detail;
      detail = typeof d === "string" ? d : JSON.stringify(d);
    } catch {}
    throw new Error(detail);
  }
  return r.json();
}

export const getHealth = () => req("/health");
export const listDocs = () => req("/documents");
export const deleteDoc = (id) => req(`/documents/${id}`, { method: "DELETE" });

export const uploadPdf = (file) => {
  const form = new FormData();
  form.append("file", file);
  return req("/upload", { method: "POST", body: form });
};

export const ask = (question, docId, history = []) =>
  req("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, doc_id: docId || null, history }),
  });
