"use client";
import { useEffect, useRef, useState } from "react";
import buildings from "@/data/buildings.json";

const GAP = 100, W = 82, GROUND = 540;
const full = [0, 0, 1660, 620];
export type Hit = { b: number; k: number } | null;

export default function Skyline({ active, hit, onBuilding, onWindow }: {
  active: number | null; hit: Hit; onBuilding: (i: number) => void; onWindow: (b: number, k: number) => void;
}) {
  const [vb, setVb] = useState<number[]>(full);
  const cur = useRef<number[]>(full);
  const raf = useRef(0);

  useEffect(() => {
    let target = full;
    if (active !== null) {
      const x = 40 + active * GAP, h = buildings[active].h;
      target = [x - 170, GROUND - h - 120, 420, Math.max(300, h + 210)];
    }
    const from = cur.current.slice(), t0 = performance.now();
    cancelAnimationFrame(raf.current);
    const step = (n: number) => {
      const p = Math.min(1, (n - t0) / 700), q = 1 - Math.pow(1 - p, 3);
      cur.current = from.map((v, i) => v + (target[i] - v) * q);
      setVb(cur.current);
      if (p < 1) raf.current = requestAnimationFrame(step);
    };
    raf.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf.current);
  }, [active]);

  const drone = hit ? { x: 40 + hit.b * GAP + 6 + hit.k * 25 + 11, y: GROUND - 48 + 15 - 26 } : { x: 830, y: 60 };

  return (
    <svg id="city" viewBox={vb.join(" ")} preserveAspectRatio="xMidYMid meet">
      <defs>
        <filter id="g" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="0" stdDeviation="6" floodColor="#F2B84B" /></filter>
      </defs>
      <rect x={0} y={GROUND} width={1660} height={80} fill="var(--ground)" />
      {buildings.map((b, i) => {
        const x = 40 + i * GAP, h = b.h, y = GROUND - h;
        const rows = Math.floor((h - 70) / 22);
        return (
          <g key={i} className={"bld" + (active === i ? " active" : "")} onClick={() => onBuilding(i)}>
            <polygon className="glow" points={`${x - 4},${y + 8} ${x + W + 18},${y - 10} ${x + W + 18},544 ${x - 4},544`} fill="none" stroke="#F2B84B" strokeWidth={4} filter="url(#g)" />
            <rect className="face" x={x} y={y} width={W} height={h} />
            <polygon className="side" points={`${x + W},${y} ${x + W + 14},${y - 14} ${x + W + 14},${GROUND - 14} ${x + W},${GROUND}`} />
            <polygon className="roof" points={`${x},${y} ${x + 14},${y - 14} ${x + W + 14},${y - 14} ${x + W},${y}`} />
            {Array.from({ length: rows * 4 }).map((_, n) => {
              const r = Math.floor(n / 4), c = n % 4;
              return <rect key={n} className={"w" + ((r * 3 + c + i) % 3 === 0 ? " lit" : "")} x={x + 8 + c * 18} y={y + 14 + r * 22} width={12} height={14} rx={1} />;
            })}
            {b.windows.map((t, k) => (
              <rect key={k} id={`fw${i}_${k}`} className={"fw" + (hit && hit.b === i && hit.k === k ? " hit" : "")}
                x={x + 6 + k * 25} y={GROUND - 48} width={22} height={30} rx={2}
                onClick={(e) => { e.stopPropagation(); onWindow(i, k); }}><title>{t}</title></rect>
            ))}
            <circle cx={x + W / 2} cy={y - 34} r={13} fill="#F2B84B" />
            <text className="num" x={x + W / 2} y={y - 29} textAnchor="middle">{b.no}</text>
            <text className="lbl" x={x + W / 2} y={575} textAnchor="middle">{b.short}</text>
            <text className="lbl" x={x + W / 2} y={590} textAnchor="middle">{b.sub.slice(0, 16)}</text>
          </g>
        );
      })}
      <g id="drone" style={{ transform: `translate(${drone.x}px,${drone.y}px)` }}>
        <ellipse cx={0} cy={0} rx={16} ry={6} fill="#0A1930" stroke="#F2B84B" strokeWidth={2} />
        <line x1={-22} y1={-8} x2={22} y2={-8} stroke="#F2B84B" strokeWidth={2} />
        <circle cx={0} cy={2} r={3} fill="#F2B84B" />
      </g>
    </svg>
  );
}
