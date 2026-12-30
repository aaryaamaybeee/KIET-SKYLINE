import { useCallback, useEffect, useState } from "react";

let token = sessionStorage.getItem("sky_token");
export const setToken = (t) => { token = t; t ? sessionStorage.setItem("sky_token", t) : sessionStorage.removeItem("sky_token"); };
export const getToken = () => token;

export async function api(path, { method, body, form } = {}) {
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  if (body) headers["Content-Type"] = "application/json";
  let res;
  try {
    res = await fetch("/api" + path, { method: method || (body || form ? "POST" : "GET"), headers, body: form || (body && JSON.stringify(body)) });
  } catch { throw new Error("Server se connect nahi ho pa raha. Check karo ki backend chal raha hai."); }
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token) window.dispatchEvent(new Event("sky-expired"));
    const d = data?.detail;
    throw new Error(Array.isArray(d) ? d.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join(", ") : d || "Request failed.");
  }
  return data;
}

export function useLoad(path) {
  const [state, set] = useState({ data: null, error: "" });
  const load = useCallback(() => api(path).then((data) => set({ data, error: "" })).catch((e) => set({ data: null, error: e.message })), [path]);
  useEffect(() => { load(); }, [load]);
  return { ...state, reload: load };
}

/** Renders children once data has arrived; shows loading and error states otherwise. */
export function Load({ q, children }) {
  if (q.error) return <p className="msg err">{q.error} <button className="btn soft" onClick={q.reload}>Retry</button></p>;
  return q.data ? children(q.data) : <p className="muted">Loading…</p>;
}

/** Runs an action and shows its result or error next to it. */
export function useAction() {
  const [note, setNote] = useState(null);
  const run = async (fn, ok) => {
    try { await fn(); setNote(ok ? { text: ok } : null); return true; } catch (e) { setNote({ text: e.message, err: true }); return false; }
  };
  return [note && <p className={"msg" + (note.err ? " err" : "")} role="status">{note.text}</p>, run];
}

export const Card = ({ title, children }) => <section className="card">{title && <h3>{title}</h3>}{children}</section>;

export function Table({ head, rows, empty = "Nothing here yet." }) {
  if (!rows.length) return <p className="muted">{empty}</p>;
  return <div className="scroll"><table><thead><tr>{head.map((h, i) => <th key={i}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table></div>;
}

export function Tabs({ tabs }) {
  const names = Object.keys(tabs);
  const [tab, setTab] = useState(names[0]);
  return <>
    <div className="tabs" role="tablist">{names.map((n) => <button key={n} role="tab" aria-selected={n === tab} onClick={() => setTab(n)}>{n}</button>)}</div>
    {tabs[tab]()}
  </>;
}

export const Stats = ({ items }) => <div className="grid four">{items.map(([v, l], i) => <div key={l} className={`tint t${i % 4}`}><b className="big">{v}</b><span>{l}</span></div>)}</div>;

/** Simple form: fields = [[name, label, type, options]] */
export function Form({ fields, submit, onSubmit }) {
  return <form className="form" onSubmit={async (e) => {
    e.preventDefault(); const el = e.currentTarget;
    if (await onSubmit(Object.fromEntries(new FormData(el)))) el.reset();
  }}>
    {fields.map(([name, label, type = "text", options]) => <label key={name}>{label}
      {options ? <select name={name}>{options.map((o) => <option key={o}>{o}</option>)}</select>
        : <input name={name} type={type} required step={type === "number" ? "any" : undefined} />}</label>)}
    <button className="btn">{submit}</button>
  </form>;
}
