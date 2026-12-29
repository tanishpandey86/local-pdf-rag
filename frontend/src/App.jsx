import { useCallback, useEffect, useState } from "react";
import { ask, deleteDoc, getHealth, listDocs, uploadPdf } from "./api.js";
import Chat from "./components/Chat.jsx";
import Sidebar from "./components/Sidebar.jsx";

const STORAGE_KEY = "pdfqa.chat.v1";

// Restore the chat after a page reload (kept only in this browser)
function loadChat() {
  try {
    const d = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
    return {
      messages: (d?.messages || []).map((m) => ({ ...m, fresh: false })),
      docId: d?.docId || "",
    };
  } catch {
    return { messages: [], docId: "" };
  }
}

export default function App() {
  const [saved] = useState(loadChat);
  const [docs, setDocs] = useState([]);
  const [docId, setDocId] = useState(saved.docId);
  const [partial, setPartial] = useState("");
  const [messages, setMessages] = useState(saved.messages);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [health, setHealth] = useState(null);
  const [notice, setNotice] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(true);

  const refresh = useCallback(async () => {
    try {
      setHealth(await getHealth());
      const list = await listDocs();
      setDocs(list);
      // forget a saved selection if that document no longer exists
      setDocId((cur) => (list.some((d) => d.doc_id === cur) ? cur : ""));
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    refresh();
    const t = setInterval(() => getHealth().then(setHealth).catch(() => setHealth(null)), 15000);
    return () => clearInterval(t);
  }, [refresh]);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ messages: messages.slice(-50), docId }));
    } catch {}
  }, [messages, docId]);

  useEffect(() => {
    if (!notice) return;
    const t = setTimeout(() => setNotice(""), 6000);
    return () => clearTimeout(t);
  }, [notice]);

  const onUpload = async (file) => {
    setUploading(true);
    setNotice("");
    try {
      const info = await uploadPdf(file);
      await refresh();
      setDocId(info.doc_id);
      setNotice(`Indexed "${info.filename}": ${info.pages} pages, ${info.chunks} chunks.`);
    } catch (e) {
      setNotice(`Upload failed: ${e.message}`);
    } finally {
      setUploading(false);
    }
  };

  const onDelete = async (id) => {
    try {
      await deleteDoc(id);
      if (docId === id) setDocId("");
      await refresh();
    } catch (e) {
      setNotice(`Delete failed: ${e.message}`);
    }
  };

  const onAsk = async (question) => {
    const history = messages
      .filter((m) => !m.error)
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.text }));
    setMessages((m) => [...m, { role: "user", text: question }]);
    setLoading(true);
    try {
      const res = await ask(question, docId, history, (delta) => setPartial((prev) => prev + delta));
      setMessages((m) => [...m, { role: "assistant", text: res.answer, sources: res.sources, query: res.query, fresh: false }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "assistant", error: true, text: e.message }]);
    } finally {
      setPartial("");
      setLoading(false);
    }
  };

  const scopeLabel = docId ? docs.find((d) => d.doc_id === docId)?.file ?? "the selected document" : "all documents";

  return (
    <div className="flex h-dvh overflow-hidden">
      <Sidebar docs={docs} docId={docId} setDocId={setDocId} onUpload={onUpload} onDelete={onDelete} uploading={uploading} health={health} open={sidebarOpen} />
      <div className="relative flex min-h-0 min-w-0 flex-1 flex-col">
        {notice && (
          <div key={notice} className="drop absolute inset-x-0 top-0 z-10 mx-auto mt-3 flex w-fit max-w-[90%] items-center gap-4 rounded-full bg-[#d8f3e4] px-5 py-2 text-sm text-[#1d7550] shadow-md">
            <span>{notice}</span>
            <button onClick={() => setNotice("")} className="opacity-70 transition hover:opacity-100">✕</button>
          </div>
        )}
        <Chat
          messages={partial ? [...messages, { role: "assistant", text: partial.replace(/<think>[\s\S]*?(?:<\/think>|$)/g, "") }] : messages}
          loading={loading}
          onAsk={onAsk}
          onClear={() => setMessages([])}
          disabled={docs.length === 0 || !health}
          scopeLabel={scopeLabel}
          sidebarOpen={sidebarOpen}
          toggleSidebar={() => setSidebarOpen((o) => !o)}
        />
      </div>
    </div>
  );
}
