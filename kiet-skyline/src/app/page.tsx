"use client";
import { useEffect, useState } from "react";
import Skyline, { Hit } from "@/components/Skyline";
import Modal from "@/components/Modal";
import Chat from "@/components/Chat";
import buildings from "@/data/buildings.json";

const COMMON = ["Location & floor map", "Opening hours", "Contact / help desk", "Notices & FAQs"];

export default function Home() {
  const [night, setNight] = useState(false);
  const [active, setActive] = useState<number | null>(null);
  const [hit, setHit] = useState<Hit>(null);
  const [modal, setModal] = useState<{ b: number; k: number } | null>(null);
  useEffect(() => { document.body.classList.toggle("night", night); }, [night]);

  const open = (b: number, k: number) => { setHit(null); setModal({ b, k }); };
  const guide = (b: number, k: number) => {
    setActive(b); setHit({ b, k });
    setTimeout(() => open(b, k), 1900);
  };
  const back = () => { setActive(null); setHit(null); };
  const bd = active !== null ? buildings[active] : null;

  return (
    <>
      <header>
        <h1>KIET SKYLINE</h1>
        <p>Tap a building. Get your answer. · AI-powered campus query portal · Multi-agent workflow + RAG | Powered by SAGE AI</p>
        <button className={"btn" + (night ? " on" : "")} onClick={() => setNight(!night)}>{night ? "☀ Day mode" : "☾ Night mode"}</button>
      </header>
      <main>
        <section id="stage">
          <Skyline active={active} hit={hit} onBuilding={(i) => { setHit(null); setActive(i); }} onWindow={open} />
          {bd && <div className="crumb"><button className="btn" onClick={back}>← Back to skyline</button></div>}
          {bd && (
            <div id="info">
              <b>{bd.no}. {bd.name}</b><small>{bd.about}</small>
              {bd.windows.map((t, k) => <button key={t} onClick={() => open(active!, k)}>▸ {t}</button>)}
              <small style={{ marginTop: 8 }}>+ {COMMON.join(" · ")}</small>
            </div>
          )}
          <div className="hint">Hover = glow | Click = camera zoom | Window = data modal | Night mode lights live offices | Chat answer flies a guide drone to the window</div>
        </section>
        <Chat onGuide={guide} />
      </main>
      {modal && <Modal b={modal.b} k={modal.k} onClose={() => setModal(null)} />}
    </>
  );
}
