import { lazy, Suspense, useEffect, useState } from "react";
import { Building, Tree } from "./art.jsx";
import { GATE, PLACES } from "./places.js";
const Map3D = lazy(() => import("./map3d.jsx"));

const TREES = [[40, 90], [120, 80], [210, 75], [565, 70], [860, 120], [880, 250], [60, 190], [45, 330], [95, 420], [250, 450], [300, 510], [360, 465], [545, 470], [600, 520], [870, 390], [858, 460], [400, 200], [502, 290], [670, 450], [190, 130]];
const byDepth = [...PLACES].sort((a, b) => a.y - b.y);

export default function CampusMap({ initial, openChat }) {
  const [sel, setSel] = useState(() => PLACES.find((p) => p.id === initial) || PLACES.find((p) => p.id === "library"));
  const [three, setThree] = useState(false), [labels, setLabels] = useState(true), [q, setQ] = useState(""), [reset, setReset] = useState(0);
  useEffect(() => { const p = PLACES.find((x) => x.id === initial); if (p) setSel(p); }, [initial]);
  const found = PLACES.filter((p) => (p.name + " " + p.type).toLowerCase().includes(q.toLowerCase()));
  const step = (n) => setSel(PLACES[(PLACES.indexOf(sel) + n + PLACES.length) % PLACES.length]);
  const lane = sel.y + 16;
  return <>
    <div className="maphead">
      <div><h2>Campus map</h2><p className="muted">Pick a building to see its details and the way from the main gate. The layout is illustrative, not to scale.</p></div>
      <div className="tools">
        <span className="seg"><button aria-pressed={!three} onClick={() => setThree(false)}>2D</button><button aria-pressed={three} onClick={() => setThree(true)}>3D</button></span>
        <button className="btn soft" onClick={() => setLabels(!labels)}>{labels ? "Hide labels" : "Show labels"}</button>
        <button className="btn soft" onClick={() => { setSel(PLACES.find((p) => p.id === "library")); setQ(""); setReset(reset + 1); }}>Reset</button>
      </div>
    </div>
    <div className="mapgrid">
      <aside className="card list"><input placeholder="Search buildings" aria-label="Search buildings" value={q} onChange={(e) => setQ(e.target.value)} />
        <div>{found.map((p) => <button key={p.id} aria-pressed={p === sel} onClick={() => setSel(p)}><i style={{ background: p.wall }}>{PLACES.indexOf(p) + 1}</i><span>{p.name}<small>{p.type}</small></span></button>)}
          {!found.length && <p className="muted">No building found.</p>}</div></aside>
      <div>
        {three ? <Suspense fallback={<div className="mapbox muted center">Loading 3D view…</div>}><Map3D key={reset} sel={sel} labels={labels} onPick={setSel} /></Suspense>
          : <svg className="mapbox" viewBox="0 0 900 570" role="group" aria-label="2D campus map">
            <rect width="900" height="570" fill="#d6ebbb" />
            <path d="M450 545V120M130 181H840M110 286H790M160 391H830M250 500H800" stroke="#f6ead0" strokeWidth="17" strokeLinecap="round" fill="none" />
            {sel !== GATE && <path d={`M450 ${GATE.y - 30}V${lane}H${sel.x}`} stroke="#d9603b" strokeWidth="5" strokeDasharray="7 7" fill="none" />}
            {TREES.map(([x, y]) => <Tree key={x + "-" + y} x={x} y={y} />)}
            {byDepth.map((p) => <g key={p.id} className={"place" + (p === sel ? " sel" : "")} role="button" tabIndex="0" aria-label={p.name} onClick={() => setSel(p)} onKeyDown={(e) => e.key === "Enter" && setSel(p)}>
              {p.kind === "field" ? <><rect x={p.x - 90} y={p.y - 85} width="180" height="90" rx="45" fill={p.roof} /><rect x={p.x - 68} y={p.y - 70} width="136" height="60" rx="28" fill={p.wall} stroke="#fff" strokeWidth="2" /><circle cx={p.x} cy={p.y - 40} r="14" fill="none" stroke="#fff" strokeWidth="2" /></>
                : <Building {...p} />}
            </g>)}
            {labels && byDepth.map((p) => <g key={p.id} className={"place" + (p === sel ? " sel" : "")} onClick={() => setSel(p)}>
              <rect className="tag" x={p.x - p.label.length * 4 - 9} y={p.y + 3} width={p.label.length * 8 + 18} height="19" rx="9.5" /><text x={p.x} y={p.y + 16.5} textAnchor="middle">{p.label}</text></g>)}
          </svg>}
        {three && <p className="muted small">Drag to rotate, scroll to zoom.</p>}
        <div className="card info"><div><h3>{sel.name}</h3><p className="muted">{sel.about}</p></div>
          <div className="tools"><button className="btn soft" aria-label="Previous building" onClick={() => step(-1)}>‹</button><button className="btn soft" aria-label="Next building" onClick={() => step(1)}>›</button>
            <button className="btn" onClick={() => openChat(`Where is ${sel.name}?`)}>Ask about it</button></div></div>
      </div>
    </div>
  </>;
}
