"use client";
import { useEffect, useRef, useState } from "react";
import Bars from "./Bars";
import type { ChatResult } from "@/lib/agents";
import buildings from "@/data/buildings.json";

type Msg = { role: "u" | "a" | "e"; text: string; res?: ChatResult; steps?: number };
const SUGGEST = ["Where is the AI department?", "Admission ka process kya hai?", "Hostel fees kitna hai?", "Placement stats", "Library timings", "Which clubs can I join?"];

export default function Chat({ onGuide }: { onGuide: (b: number, k: number) => void }) {
  const [msgs, setMsgs] = useState<Msg[]>([{ role: "a", text: "Namaste! Ask in English, Hindi or Hinglish, or tap a building." }]);
  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs]);

  async function ask(text: string) {
    if (!text.trim() || busy) return;
    setBusy(true);
    setMsgs((m) => [...m, { role: "u", text }]);
    try {
      const r = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: text }) });
      const res: ChatResult = await r.json();
      if (!r.ok) throw new Error((res as any).error || "Request failed");
      const idx = await new Promise<number>((resolve) => setMsgs((m) => { resolve(m.length); return [...m, { role: "a", text: "", res, steps: 0 }]; }));
      for (let s = 1; s <= res.trace.length; s++) {
        await new Promise((ok) => setTimeout(ok, 350));
        setMsgs((m) => m.map((x, i) => (i === idx ? { ...x, steps: s } : x)));
      }
      if (res.action) onGuide(res.action.building, res.action.window);
    } catch (e: any) {
      setMsgs((m) => [...m, { role: "e", text: e.message || "Something went wrong. Check that the server is running and try again." }]);
    }
    setBusy(false);
  }

  return (
    <aside>
      <h2>Ask SAGE AI<span>Hindi / Hinglish / English</span></h2>
      <div id="msgs">
        {msgs.map((m, i) => m.res ? (
          <div key={i} style={{ display: "contents" }}>
            <div className="m trace">{m.res.trace.slice(0, m.steps).map((t, j) => <div key={j}>{j + 1 === m.res!.trace.length ? "✓ " : "→ "}{t}</div>)}</div>
            {(m.steps || 0) >= m.res.trace.length && (
              <div className="m a">
                {m.res.answer}
                {m.res.chart && <Bars rows={m.res.chart} />}
                <div>{m.res.sources.map((s) => <span className="cite" key={s.id}>📄 {s.title}</span>)}</div>
                {m.res.action && <button className="go" onClick={() => onGuide(m.res!.action!.building, m.res!.action!.window)}>✈ Show me: {buildings[m.res.action.building].windows[m.res.action.window]}</button>}
              </div>
            )}
          </div>
        ) : <div key={i} className={"m " + (m.role === "u" ? "u" : m.role === "e" ? "a err" : "a")}>{m.text}</div>)}
        <div ref={end} />
      </div>
      <div className="chips">{SUGGEST.map((s) => <button key={s} onClick={() => ask(s)}>{s}</button>)}</div>
      <form onSubmit={(e) => { e.preventDefault(); const v = q; setQ(""); ask(v); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. hostel fees kitna hai?" autoComplete="off" aria-label="Ask a question" />
        <button className="btn on" disabled={busy}>{busy ? "…" : "Send"}</button>
      </form>
    </aside>
  );
}
