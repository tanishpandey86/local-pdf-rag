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

export const pageUrl = (src) =>
  `${API}/documents/${encodeURIComponent(src.doc_id)}/pages/${src.page}/${src.chunk}`;

export async function ask(question, docId, history, onDelta) {
  const response = await fetch(API + "/ask/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, doc_id: docId || null, history }),
  });
  if (!response.ok) throw new Error("Could not start answer");
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) throw new Error("Answer interrupted");
    pending += value;
    const lines = pending.split("\n");
    pending = lines.pop();
    for (const line of lines) {
      const event = JSON.parse(line);
      if (event.error) throw new Error(event.error);
      if ("answer" in event) return event;
      onDelta(event.delta);
    }
  }
}
