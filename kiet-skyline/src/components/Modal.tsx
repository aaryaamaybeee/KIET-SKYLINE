"use client";
import { useEffect, useState } from "react";
import buildings from "@/data/buildings.json";
import docs from "@/data/docs.json";
import placements from "@/data/placements.json";
import Bars from "./Bars";

const COMMON = ["Location & floor map", "Opening hours", "Contact / help desk", "Notices & FAQs"];

export default function Modal({ b, k, onClose }: { b: number; k: number; onClose: () => void }) {
  const bd = buildings[b], title = bd.windows[k];
  const tabs = [title, ...COMMON];
  const [a, setA] = useState(0);
  useEffect(() => setA(0), [b, k]);
  const doc = docs.find((d) => d.building === b && d.window === k && d.id.includes("-w"));
  const chart = title === "Placement charts" ? placements.rows.map((r) => ({ label: r.branch, value: r.placed, unit: "% placed" }))
    : title === "Branch stats" ? placements.rows.map((r) => ({ label: r.branch, value: r.avgLpa, unit: "LPA avg" })) : null;
  return (
    <div id="modal" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div id="box" role="dialog" aria-label={title}>
        <button className="x" onClick={onClose} aria-label="Close">×</button>
        <h3>{title}</h3>
        <div className="sub">{bd.name} · {bd.about}</div>
        <div className="tabs">{tabs.map((t, i) => <button key={t} className={i === a ? "on" : ""} onClick={() => setA(i)}>{t}</button>)}</div>
        {a === 0 ? (
          <div>
            <p>{doc?.text}</p>
            {chart && <><div className="serif" style={{ color: "var(--gold)" }}>Chart from agent JSON spec ({placements.note})</div><Bars rows={chart} /></>}
          </div>
        ) : <p>{tabs[a]} for {bd.name}. Demo information. Verify with the college office.</p>}
      </div>
    </div>
  );
}
