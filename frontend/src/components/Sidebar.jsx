import { useState } from "react";
import { docTone } from "../palette.js";

export default function Sidebar({ docs, docId, setDocId, onUpload, onDelete, uploading, health, open }) {
  const [drag, setDrag] = useState(false);
  const pick = (files) => files?.[0] && onUpload(files[0]);

  return (
    <aside className={`shrink-0 overflow-hidden border-r border-line bg-white/60 backdrop-blur transition-[width] duration-300 ease-in-out ${open ? "w-72" : "w-0 border-r-0"}`}>
      <div className="flex h-full w-72 flex-col">
        <div className="flex items-center gap-3 px-5 pb-4 pt-5">
          <div className="grid h-10 w-10 place-items-center rounded-2xl bg-[#e9e0ff] font-serif text-xl font-medium text-[#5a3fb0]">Q</div>
          <div>
            <h1 className="font-serif text-xl font-medium leading-tight">PDF Q&amp;A</h1>
            <p className="flex items-center gap-1.5 text-xs text-muted">
              <span className={`h-2 w-2 rounded-full ${health ? "bg-[#6fd3a1]" : "bg-[#ff9bb3]"}`} />
              {health ? `Running on ${health.llm_provider}` : "Backend offline"}
            </p>
          </div>
        </div>

        <div className="px-4">
          <label
            onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files); }}
            className={`relative flex cursor-pointer flex-col items-center gap-1 overflow-hidden rounded-2xl border-2 border-dashed px-3 py-5 text-center text-sm transition-all duration-200
              ${drag ? "scale-[1.03] border-[#9b82ec] bg-[#e9e0ff]" : "border-[#d6c6ff] bg-[#f3eeff]/70 hover:bg-[#e9e0ff]/80"}
              ${uploading ? "pointer-events-none" : ""}`}
          >
            <span className="text-lg leading-none text-[#5a3fb0]">{uploading ? "…" : "↑"}</span>
            <span className="font-medium">{uploading ? "Reading your PDF" : drag ? "Release to add it" : "Add a PDF"}</span>
            <span className="text-xs text-muted">{uploading ? "Larger files take a minute" : "Drop it here or click to browse"}</span>
            {uploading && <span className="absolute inset-x-0 bottom-0 h-1 animate-pulse bg-[#9b82ec]" />}
            <input type="file" accept="application/pdf" className="hidden" onChange={(e) => { pick(e.target.files); e.target.value = ""; }} />
          </label>
        </div>

        <p className="px-5 pb-2 pt-6 text-sm font-semibold text-muted">Your documents</p>
        <nav className="flex-1 space-y-1.5 overflow-y-auto px-3 pb-4">
          <button
            onClick={() => setDocId("")}
            className={`w-full rounded-xl px-3 py-2 text-left text-sm transition-colors ${docId === "" ? "bg-white font-semibold shadow-sm" : "text-muted hover:bg-white/70"}`}
          >
            All documents <span className="text-muted">({docs.length})</span>
          </button>
          {docs.map((d, i) => {
            const t = docTone(i);
            const active = docId === d.doc_id;
            return (
              <div key={d.doc_id} style={active ? { background: t.bg } : undefined} className={`group flex items-center rounded-xl transition-colors ${active ? "" : "hover:bg-white/70"}`}>
                <span className="ml-2 h-8 w-1.5 shrink-0 rounded-full" style={{ background: t.mark }} />
                <button onClick={() => setDocId(d.doc_id)} className="min-w-0 flex-1 px-2.5 py-2 text-left text-sm">
                  <div className="truncate font-medium" style={active ? { color: t.fg } : undefined}>{d.file}</div>
                  <div className="text-xs text-muted">{d.chunks} passages</div>
                </button>
                <button
                  onClick={() => window.confirm(`Delete "${d.file}"?`) && onDelete(d.doc_id)}
                  className="px-2.5 text-muted opacity-0 transition hover:scale-125 hover:text-[#c24668] group-hover:opacity-100"
                  title="Delete document"
                >✕</button>
              </div>
            );
          })}
          {docs.length === 0 && <p className="px-3 py-2 text-sm text-muted">Nothing here yet. Add a PDF to begin.</p>}
        </nav>
      </div>
    </aside>
  );
}
