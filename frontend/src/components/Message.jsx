import { pageUrl } from "../api.js";
import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { sourceTone } from "../palette.js";

// Reveals new answers progressively (about 2 seconds at most); older ones show instantly
function useReveal(text, enabled) {
  const [n, setN] = useState(enabled ? 0 : text.length);
  useEffect(() => {
    if (!enabled) return;
    const step = Math.max(2, Math.ceil(text.length / 120));
    const t = setInterval(() => {
      setN((v) => {
        if (v + step >= text.length) { clearInterval(t); return text.length; }
        return v + step;
      });
    }, 16);
    return () => clearInterval(t);
  }, [text, enabled]);
  return enabled ? text.slice(0, n) : text;
}

const Avatar = () => (
  <div className="mt-1 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#d8f3e4] text-sm text-[#1d7550]">✦</div>
);

export default function Message({ msg, onTick }) {
  const [open, setOpen] = useState(null);
  const [showSources, setShowSources] = useState(false);
  const [copied, setCopied] = useState(false);
  const refs = useRef({});
  const shown = useReveal(msg.text || "", !!msg.fresh && !msg.error && msg.role === "assistant");
  const done = shown.length === (msg.text || "").length;

  useEffect(() => { onTick?.(); }, [shown, done]);

  if (msg.role === "user") {
    return (
      <div className="rise flex justify-end">
        <div className="max-w-[80%] whitespace-pre-wrap rounded-3xl rounded-br-lg bg-[#e9e0ff] px-5 py-3 text-[15px] leading-relaxed">{msg.text}</div>
      </div>
    );
  }

  if (msg.error) {
    return (
      <div className="rise flex gap-3">
        <Avatar />
        <div className="rounded-2xl rounded-tl-md bg-[#ffe0ea] px-4 py-3 text-sm text-[#9e2f58]">{msg.text}</div>
      </div>
    );
  }

  const pages = [...new Set((msg.sources || []).map((x) => x.page))].sort((a, b) => a - b);
  const files = [...new Set((msg.sources || []).map((x) => x.file))].join(", ");
  const pageText = pages.length > 3 ? `pages ${pages[0]} to ${pages[pages.length - 1]}` : `page${pages.length > 1 ? "s" : ""} ${pages.join(", ")}`;

  // [1] and [1, 3] become clickable highlighter marks
  const text = shown.replace(/\[(\d+(?:\s*,\s*\d+)*)\](?!\()/g, (_, ids) =>
    ids.split(/\s*,\s*/).map((n) => `[${n}](#cite-${n})`).join("")
  );

  const jump = (id) => {
    setShowSources(true);
    setOpen(id);
    setTimeout(() => refs.current[id]?.scrollIntoView({ behavior: "smooth", block: "nearest" }), 350);
  };

  const copy = async () => {
    try { await navigator.clipboard.writeText(msg.text); setCopied(true); setTimeout(() => setCopied(false), 1500); } catch {}
  };

  const components = {
    a: ({ href, children }) => {
      if (!href?.startsWith("#cite-")) return <a href={href} target="_blank" rel="noreferrer" className="underline">{children}</a>;
      const id = Number(href.slice(6));
      const t = sourceTone(id);
      return (
        <button
          onClick={() => jump(id)}
          title={`Open source ${id}`}
          style={{ background: `linear-gradient(transparent 38%, ${t.mark} 38%)`, color: t.fg }}
          className="mx-0.5 rounded-sm px-1 align-baseline font-sans text-[13px] font-bold transition hover:brightness-95 active:scale-90"
        >
          {children}
        </button>
      );
    },
  };

  return (
    <div className="rise group flex gap-3">
      <Avatar />
      <div className="min-w-0 flex-1 space-y-3">
        <div className="relative rounded-3xl rounded-tl-md border border-white bg-white/85 px-6 py-5 shadow-[0_10px_30px_-18px_rgba(90,63,176,.35)]">
          <div className="md"><ReactMarkdown components={components}>{text}</ReactMarkdown></div>
          {done && msg.query && <p className="mt-3 font-serif text-sm italic text-muted">Searched for: {msg.query}</p>}
          {done && (
            <button onClick={copy} className="absolute -top-2 right-3 rounded-full bg-[#dcedff] px-2.5 py-0.5 text-xs font-medium text-[#23609b] opacity-0 transition group-hover:opacity-100 active:scale-90">
              {copied ? "Copied" : "Copy"}
            </button>
          )}
        </div>

        {done && msg.sources?.length > 0 && (
          <div className="rise rounded-2xl border border-white bg-white/60 text-sm">
            <button onClick={() => setShowSources((v) => !v)} className="flex w-full items-center gap-3 px-4 py-2.5 text-left">
              <span className="flex -space-x-1">
                {msg.sources.slice(0, 5).map((s) => (
                  <span key={s.id} className="h-3.5 w-3.5 rounded-full border-2 border-white" style={{ background: sourceTone(s.id).mark }} />
                ))}
              </span>
              <span className="font-semibold">{msg.sources.length} {msg.sources.length === 1 ? "source" : "sources"}</span>
              <span className="flex-1 truncate text-xs text-muted">{files}, {pageText}</span>
              <span className={`text-muted transition-transform duration-300 ${showSources ? "rotate-180" : ""}`}>▾</span>
            </button>
            <div className={`acc ${showSources ? "open" : ""}`}>
              <div>
                <div className="space-y-2 px-3 pb-3">
                  {msg.sources.map((src) => {
                    const t = sourceTone(src.id);
                    return (
                      <div key={src.id} ref={(el) => (refs.current[src.id] = el)} style={{ background: open === src.id ? t.bg : "rgba(255,255,255,.7)" }} className="overflow-hidden rounded-xl transition-colors duration-300">
                        <button onClick={() => setOpen(open === src.id ? null : src.id)} className="flex w-full items-center gap-2.5 px-3 py-2 text-left">
                          <span className="grid h-6 w-6 place-items-center rounded-md text-xs font-bold" style={{ background: t.mark, color: t.fg }}>{src.id}</span>
                          <span className="flex-1 truncate">{src.file}, page {src.page}</span>
                          {src.distance != null && <span className="text-xs text-muted">{Math.round((1 - src.distance) * 100)}% cosine</span>}
                          <span className={`text-muted transition-transform duration-300 ${open === src.id ? "rotate-180" : ""}`}>▾</span>
                        </button>
                        <div className={`acc ${open === src.id ? "open" : ""}`}>
                          <div><p className="whitespace-pre-wrap px-4 pb-3 font-serif text-[15px] leading-relaxed">{src.snippet}</p>
                            {open === src.id && src.chunk != null && src.doc_id.length === 64 && (
                              <a href={pageUrl(src)} target="_blank" rel="noreferrer" className="block px-4 pb-4 text-sm text-violet-800">
                                Open cited page ↗
                                <img className="mt-2 w-full rounded-lg" src={pageUrl(src)} alt={`Page ${src.page} of ${src.file}`} />
                              </a>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
