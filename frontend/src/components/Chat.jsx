import { useEffect, useRef, useState } from "react";
import Message from "./Message.jsx";
import { TONES } from "../palette.js";

const SUGGESTIONS = ["Summarize this document", "What are the key points?", "List important dates or numbers"];

export default function Chat({ messages, loading, onAsk, onClear, disabled, scopeLabel, sidebarOpen, toggleSidebar }) {
  const [input, setInput] = useState("");
  const scroller = useRef(null);
  const bottom = useRef(null);
  const area = useRef(null);
  const pinned = useRef(true);
  const raf = useRef(0);

  const onScroll = () => {
    const el = scroller.current;
    if (el) pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  // Instant scrolling, once per frame, only while the reader is at the bottom
  const stick = () => {
    if (!pinned.current || raf.current) return;
    raf.current = requestAnimationFrame(() => {
      raf.current = 0;
      const el = scroller.current;
      if (el) el.scrollTop = el.scrollHeight;
    });
  };

  useEffect(() => { pinned.current = true; stick(); }, [messages.length, loading]);

  const grow = (el) => {
    el.style.height = "auto";
    el.style.height = Math.min(el.scrollHeight, 160) + "px";
  };

  const send = (text) => {
    const q = (text ?? input).trim();
    if (!q || loading || disabled) return;
    setInput("");
    if (area.current) area.current.style.height = "auto";
    onAsk(q);
  };

  return (
    <main className="flex min-h-0 min-w-0 flex-1 flex-col">
      <header className="flex shrink-0 items-center gap-3 px-5 py-3">
        <button onClick={toggleSidebar} className="rounded-xl bg-white/70 p-2 text-muted transition hover:bg-white active:scale-90" title={sidebarOpen ? "Hide sidebar" : "Show sidebar"}>
          <span className={`inline-block text-xs transition-transform duration-300 ${sidebarOpen ? "" : "rotate-180"}`}>◀</span>
        </button>
        <p className="min-w-0 flex-1 truncate text-sm text-muted">Asking <span className="font-semibold text-ink">{scopeLabel}</span></p>
        <button onClick={onClear} disabled={loading || messages.length === 0} className="rounded-xl px-3 py-1.5 text-sm text-muted transition hover:bg-white/80 active:scale-95 disabled:opacity-30">
          Clear chat
        </button>
      </header>

      <div ref={scroller} onScroll={onScroll} className="min-h-0 flex-1 overflow-y-auto px-5 pb-6">
        <div className="mx-auto w-full max-w-[46rem] space-y-6">
          {messages.length === 0 && (
            <div className="rise mx-auto mt-[14vh] max-w-lg text-center">
              <h2 className="font-serif text-4xl font-medium leading-tight">What would you like to know?</h2>
              <p className="mt-3 text-muted">
                {disabled ? "Add a PDF from the sidebar and ask away." : "Every answer points back to the page it came from."}
              </p>
              {!disabled && (
                <div className="mt-7 flex flex-wrap justify-center gap-2.5">
                  {SUGGESTIONS.map((s, i) => (
                    <button key={s} onClick={() => send(s)} style={{ background: TONES[(i + 1) % TONES.length].bg, color: TONES[(i + 1) % TONES.length].fg }}
                      className="rounded-full px-4 py-2 text-sm font-medium transition hover:-translate-y-0.5 hover:shadow-md active:scale-95">
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {messages.map((m, i) => <Message key={i} msg={m} onTick={stick} />)}

          {loading && messages.at(-1)?.role !== "assistant" && (
            <div className="rise flex gap-3">
              <div className="mt-1 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#d8f3e4] text-sm text-[#1d7550]">✦</div>
              <div className="inline-flex items-center gap-1.5 rounded-3xl rounded-tl-md bg-white/85 px-5 py-4">
                <span className="dot" /><span className="dot" /><span className="dot" />
              </div>
            </div>
          )}
          <div ref={bottom} />
        </div>
      </div>

      <div className="shrink-0 px-5 pb-5 pt-2">
        <div className="mx-auto flex max-w-[46rem] items-end gap-2 rounded-[1.75rem] border border-white bg-white/90 p-2 shadow-[0_12px_40px_-16px_rgba(90,63,176,.4)] transition-shadow focus-within:shadow-[0_0_0_3px_rgba(155,130,236,.3),0_12px_40px_-16px_rgba(90,63,176,.4)]">
          <textarea
            ref={area}
            rows={1}
            value={input}
            disabled={disabled}
            onChange={(e) => { setInput(e.target.value); grow(e.target); }}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }}
            placeholder={disabled ? "Add a PDF to start" : "Ask about your documents"}
            className="max-h-40 flex-1 resize-none bg-transparent px-4 py-2.5 text-[15px] outline-none placeholder:text-muted/70 disabled:cursor-not-allowed"
          />
          <button
            onClick={() => send()}
            disabled={loading || disabled || !input.trim()}
            title="Send"
            className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-[#7c5cd6] text-lg text-white transition-all duration-200 hover:bg-[#6a49c4] active:scale-90 disabled:scale-90 disabled:bg-[#d6c6ff]"
          >↑</button>
        </div>
      </div>
    </main>
  );
}
