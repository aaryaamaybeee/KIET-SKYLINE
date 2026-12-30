import { useState } from "react";
import { api, setToken, Card, Form, Load, Stats, Tabs, useAction, useLoad } from "./lib.jsx";
import { Building, Tree } from "./art.jsx";

const day = (d) => new Date(d + "T00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

export function Home({ openChat }) {
  const events = useLoad("/events");
  const cards = [["Academic blocks", "Engineering, pharmacy, computer science and management blocks.", "c"],
    ["Central library", "Reading halls, book lending and digital resources.", "library"],
    ["Placement cell", "Training, drives and recruiter coordination at CRPC.", "crpc"],
    ["Hostels and campus life", "Residences, playground, clubs and the MPC.", "hostels"]];
  return <>
    <div className="hero">
      <div><h1>Explore our campus, get answers in one place.</h1>
        <p className="muted">Your virtual guide to campus buildings, admissions, academics, events and student services.</p>
        <a className="btn" href="#map">Explore campus</a></div>
      <a className="card art" href="#map" aria-label="Open the campus map">
        <svg viewBox="0 0 520 250"><rect width="520" height="250" rx="12" fill="#fdebd6" /><circle cx="440" cy="52" r="24" fill="#ffc857" />
          <ellipse cx="90" cy="45" rx="42" ry="12" fill="#fff" /><ellipse cx="300" cy="30" rx="30" ry="9" fill="#fff" />
          <rect y="185" width="520" height="65" fill="#b9d99a" /><path d="M235 188h50l45 62h-140z" fill="#f4e6c8" />
          <Building x={75} y={190} w={120} h={90} wall="#cfe6d2" roof="#3f7a55" /><Building x={260} y={188} w={90} h={95} wall="#f6d9bf" roof="#b9553f" kind="tower" />
          <Building x={375} y={190} w={100} h={65} wall="#fdf3df" roof="#c98f4e" kind="columns" /><Building x={478} y={192} w={60} h={110} wall="#d6ecea" roof="#2f7a6a" />
          {[20, 150, 195, 325, 440, 505].map((x, i) => <Tree key={x} x={x} y={205 + (i % 3) * 8} />)}</svg>
        <b>16 campus destinations</b><small className="muted">Tap to view buildings and directions</small></a>
    </div>
    <Stats items={[["1998", "Established"], ["10,000+", "Students"], ["26,000+", "Global alumni"], ["2,100+", "Recruiters"]]} />
    <h3>Campus buildings and facilities</h3>
    <div className="grid four">{cards.map(([t, d, id], i) => <a key={t} className={`tint t${i}`} href={"#map/" + id}><b>{t}</b><span>{d}</span><strong>Show on map →</strong></a>)}</div>
    <div className="grid two">
      <div className="tint t0 join"><h2>Planning to join KIET?</h2><p>Ask about programmes, scholarships, accreditation and how to apply.</p>
        <button className="btn" onClick={() => openChat("How do I apply for admission?")}>Ask about admissions</button></div>
      <Card title="Coming up on campus"><Load q={events}>{(d) => d.events.slice(0, 3).map((e) =>
        <a className="row" href="#events" key={e.id}><span className="date">{day(e.date).replace(/ \d{4}$/, "")}</span><span><b>{e.title}</b><small className="muted">{e.venue}</small></span></a>)}</Load></Card>
    </div>
  </>;
}

export function Events({ user }) {
  const events = useLoad("/events"), cal = useLoad("/calendar");
  const mine = useLoad(user?.role === "student" ? "/events/mine" : "/personas");
  const [note, run] = useAction();
  const joined = new Set(Array.isArray(mine.data) ? mine.data.map((e) => e.id) : []);
  const toggle = (e) => run(async () => {
    await api(`/events/${e.id}/register`, { method: joined.has(e.id) ? "DELETE" : "POST" }); await mine.reload(); await events.reload();
  }, joined.has(e.id) ? "Registration cancel ho gaya." : "Registered!");
  return <>
    <h2>Events and calendar</h2><p className="muted">Sample listings. Check official notices for confirmed dates.</p>{note}
    <Tabs tabs={{
      Events: () => <Load q={events}>{(d) => <div className="grid three">{d.events.map((e, i) => <article key={e.id} className={`tint t${i % 4}`}>
        <small>{day(e.date)}{e.start_time && ", " + e.start_time}</small><b>{e.title}</b><span>{e.description}</span>
        <small className="muted">{e.venue} · {e.registered_count}{e.capacity ? "/" + e.capacity : ""} seats filled</small>
        {user?.role === "student" && !!e.registration_open && <button className="btn soft" onClick={() => toggle(e)}>{joined.has(e.id) ? "Cancel registration" : "Register"}</button>}
      </article>)}</div>}</Load>,
      "Academic calendar": () => <Card><Load q={cal}>{(d) => d.items.map((c) => <div className="row" key={c.id}>
        <span className="date">{day(c.date).replace(/ \d{4}$/, "")}</span><span><b>{c.title}</b><small className="muted">{c.kind}{c.end_date ? " · till " + day(c.end_date) : ""}</small></span></div>)}</Load></Card>,
    }} />
  </>;
}

export function Login({ onSignedIn, notice }) {
  const [isNew, setNew] = useState(false);
  const [note, run] = useAction();
  const submit = (f) => run(async () => {
    if (isNew) await api("/auth/register", { body: f });
    const r = await api("/auth/login", { body: { email: f.email, password: f.password } });
    setToken(r.token);
    onSignedIn(await api("/auth/me"));
  });
  return <div className="login card">
    <h2>{isNew ? "Create student account" : "Sign in"}</h2>
    {notice && <p className="msg err">{notice}</p>}{note}
    <Form key={String(isNew)} submit={isNew ? "Create account" : "Sign in"} onSubmit={submit}
      fields={[...(isNew ? [["roll_no", "Roll number"]] : []), ["email", "Email", "email"], ["password", "Password", "password"]]} />
    <button className="link" onClick={() => setNew(!isNew)}>{isNew ? "Already have an account? Sign in" : "New student? Create an account"}</button>
    <p className="muted small">Demo: student@demo.edu, faculty@demo.edu, admin@demo.edu</p>
  </div>;
}
