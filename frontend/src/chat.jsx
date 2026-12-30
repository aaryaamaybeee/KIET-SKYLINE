import { useEffect, useRef, useState } from "react";
import { api } from "./lib.jsx";

const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

export default function Chat({ user, state, open, close }) {
  const key = "sky_chat_" + (user?.id ?? "guest");
  const [saved, setSaved] = useState(() => { try { return JSON.parse(localStorage.getItem(key)) || { msgs: [] }; } catch { return { msgs: [] }; } });
  const [text, setText] = useState(""), [busy, setBusy] = useState(false), [listening, setListening] = useState(false), [hint, setHint] = useState("");
  const end = useRef(null), mic = useRef(null), asked = useRef(0), sending = useRef(false);
  const { msgs } = saved;
  useEffect(() => { localStorage.setItem(key, JSON.stringify({ ...saved, msgs: msgs.slice(-40) })); }, [saved, key, msgs]);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [msgs, busy, state.open]);
  useEffect(() => () => mic.current?.abort(), []);

  const send = async (q) => {
    q = q.trim(); if (!q || sending.current) return;
    sending.current = true; setBusy(true); setText(""); setHint("");
    setSaved((s) => ({ ...s, msgs: [...s.msgs, { me: true, text: q }] }));
    try {
      const r = await api("/chat", { body: { message: q, session_id: saved.session, lang: "auto" } });
      setSaved((s) => ({ session: r.session_id, msgs: [...s.msgs, { text: r.reply, id: r.message_id, next: r.suggestions }] }));
    } catch (e) { setSaved((s) => ({ ...s, msgs: [...s.msgs, { text: e.message, err: true }] })); }
    finally { sending.current = false; setBusy(false); }
  };
  useEffect(() => { if (state.ask && state.ask.at !== asked.current) { asked.current = state.ask.at; send(state.ask.text); } }, [state.ask]);

  const speak = () => {
    if (listening) return mic.current.stop();
    if (!Recognition) return setHint("Voice typing Chrome ya Edge mein chalta hai.");
    const r = new Recognition(); mic.current = r; r.lang = "en-IN"; r.interimResults = true;
    r.onresult = (e) => setText([...e.results].map((x) => x[0].transcript).join(""));
    r.onerror = (e) => setHint(e.error === "not-allowed" ? "Browser mein microphone allow karo." : "Voice samajh nahi aayi, dobara try karo.");
    r.onend = () => setListening(false);
    setHint(""); setListening(true); r.start();
  };
  const rate = (m, rating) => { api("/chat/feedback", { body: { message_id: m.id, rating } }).catch(() => {}); setSaved((s) => ({ ...s, msgs: s.msgs.map((x) => (x === m ? { ...x, rating } : x)) })); };
  const last = msgs[msgs.length - 1];
  const chips = !msgs.length ? (user?.role === "student" ? ["Meri attendance dikhao", "Which drives am I eligible for?", "Hostel ke rules kya hain"] : ["Hostel ke rules kya hain", "Bonafide certificate kaise milega?", "How do I apply for admission?"]) : last?.next || [];

  if (!state.open) return <button className="btn fab" onClick={() => open()}>Ask SAGE</button>;
  return <aside className="chat" aria-label="SAGE chat">
    <div className="chathead"><span><b>SAGE</b><small>Campus assistant · English or Hinglish</small></span>
      <button title="New chat" aria-label="New chat" onClick={() => setSaved({ msgs: [] })}>+</button><button aria-label="Close chat" onClick={close}>×</button></div>
    <div className="msgs" aria-live="polite">
      <p className="bubble">Hi{user ? " " + user.name.split(" ")[0] : ""}! Campus, admissions ya apni padhai se related kuch bhi poochho.</p>
      {msgs.map((m, i) => <div key={i} className={m.me ? "mine" : ""}><p className={"bubble" + (m.err ? " err" : "")}>{m.text}</p>
        {m.id && <span className="rate">{[[1, "👍"], [-1, "👎"]].map(([v, s]) => <button key={v} aria-label={v > 0 ? "Helpful" : "Not helpful"} disabled={!!m.rating} aria-pressed={m.rating === v} onClick={() => rate(m, v)}>{s}</button>)}</span>}</div>)}
      {busy && <p className="muted">SAGE likh raha hai…</p>}
      {!busy && <div className="chips">{chips.slice(0, 3).map((c) => <button key={c} onClick={() => send(c)}>{c}</button>)}</div>}
      <div ref={end} />
    </div>
    {hint && <p className="msg err">{hint}</p>}
    <form onSubmit={(e) => { e.preventDefault(); mic.current?.abort(); send(text); }}>
      <button type="button" className={"mic" + (listening ? " live" : "")} aria-label={listening ? "Stop voice typing" : "Voice typing"} onClick={speak}>
        <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2"><rect x="9" y="3" width="6" height="12" rx="3" /><path d="M5 11a7 7 0 0014 0M12 18v3" /></svg></button>
      <input value={text} maxLength="2000" onChange={(e) => setText(e.target.value)} placeholder={listening ? "Bolo, sun rahi hoon…" : "Type or speak your question"} aria-label="Your question" />
      <button className="btn" disabled={busy || !text.trim()}>Send</button>
    </form>
  </aside>;
}
