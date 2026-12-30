import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, getToken, setToken } from "./lib.jsx";
import { Home, Events, Login } from "./public.jsx";
import CampusMap from "./map.jsx";
import Chat from "./chat.jsx";
import { Student, Faculty, Admin } from "./portals.jsx";
import "./style.css";

const IDLE_MS = 5 * 60 * 1000;
export const PALETTES = {
  student: ["mint", "peach", "lavender", "sunflower", "rose"],
  faculty: ["beige", "nude", "almond"],
  admin: ["stone", "sage"],
};
const read = (k) => localStorage.getItem(k);

function App() {
  const [route, setRoute] = useState(location.hash.slice(1) || "home");
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(!getToken());
  const [chat, setChat] = useState({ open: false, ask: null });
  const [theme, setTheme] = useState({});
  const [notice, setNotice] = useState("");
  const go = (r) => { location.hash = r; };
  const openChat = (ask) => setChat({ open: true, ask: ask ? { text: ask, at: Date.now() } : null });

  const signOut = useCallback((why = "") => {
    setToken(null); sessionStorage.removeItem("sky_seen"); setUser(null); setChat({ open: false, ask: null });
    setNotice(why); location.hash = why ? "login" : "home";
  }, []);

  useEffect(() => {
    const onHash = () => { setRoute(location.hash.slice(1) || "home"); window.scrollTo(0, 0); };
    const onExpired = () => signOut("Session expire ho gaya. Dobara sign in karo.");
    addEventListener("hashchange", onHash); addEventListener("sky-expired", onExpired);
    if (getToken()) api("/auth/me").then(setUser).catch(() => setToken(null)).finally(() => setReady(true));
    return () => { removeEventListener("hashchange", onHash); removeEventListener("sky-expired", onExpired); };
  }, [signOut]);

  // Students and faculty are signed out after 5 minutes without activity.
  useEffect(() => {
    if (!user || user.role === "admin") return;
    const expired = () => Date.now() - Number(sessionStorage.getItem("sky_seen") || Date.now()) >= IDLE_MS;
    const out = () => signOut("5 minute tak koi activity nahi thi, isliye logout kar diya gaya.");
    const touch = () => (expired() ? out() : sessionStorage.setItem("sky_seen", Date.now()));
    touch();
    const events = ["pointerdown", "pointermove", "keydown", "wheel", "touchstart"];
    events.forEach((e) => addEventListener(e, touch, true));
    const timer = setInterval(() => expired() && out(), 5000);
    return () => { clearInterval(timer); events.forEach((e) => removeEventListener(e, touch, true)); };
  }, [user, signOut]);

  // Each role has its own saved palette; students can also pick light or dark.
  const role = user?.role;
  const palette = (role && (theme.palette || read("sky_palette_" + role))) || (role ? PALETTES[role][0] : "mint");
  const mode = role === "student" ? theme.mode || read("sky_mode") || "light" : "light";
  useEffect(() => { document.documentElement.dataset.palette = palette; document.documentElement.dataset.mode = mode; }, [palette, mode]);
  useEffect(() => setTheme({}), [role]);

  if (!ready) return <p className="muted center">Loading…</p>;
  const nav = [["home", "Home"], ["map", "Campus Map"], ["events", "Events & Calendar"], ...(user ? [["portal", role === "admin" ? "Admin" : "My Portal"]] : [])];
  const [page, arg] = route.split("/");
  const Portal = { student: Student, faculty: Faculty, admin: Admin }[role];
  const signedIn = (u) => { sessionStorage.setItem("sky_seen", Date.now()); setUser(u); setNotice(""); go("portal"); };

  return <>
    <header><div className="wrap bar">
      <a className="brand" href="#home"><span className="logo">K</span><span><b>KIET Skyline</b><small>Deemed to be University</small></span></a>
      <nav>{nav.map(([k, l]) => <a key={k} href={"#" + k} className={page === k ? "on" : ""}>{l}</a>)}</nav>
      {user ? <button className="btn soft" onClick={() => signOut()}>Sign out</button> : <a className="btn" href="#login">Sign in</a>}
    </div></header>
    <main className="wrap">
      {page === "map" ? <CampusMap initial={arg} openChat={openChat} />
        : page === "events" ? <Events user={user} />
        : page === "login" && !user ? <Login notice={notice} onSignedIn={signedIn} />
        : page === "portal" && Portal ? <>
          <div className="themebar" aria-label="Portal colours">
            {PALETTES[role].map((p) => <button key={p} className="swatch" data-p={p} title={p} aria-label={p + " colours"} aria-pressed={p === palette}
              onClick={() => { localStorage.setItem("sky_palette_" + role, p); setTheme((t) => ({ ...t, palette: p })); }} />)}
            {role === "student" && <button className="btn soft" onClick={() => {
              const m = mode === "dark" ? "light" : "dark"; localStorage.setItem("sky_mode", m); setTheme((t) => ({ ...t, mode: m }));
            }}>{mode === "dark" ? "☀ Light" : "☾ Dark"}</button>}
          </div>
          <Portal user={user} /></>
        : <Home openChat={openChat} />}
    </main>
    <footer><div className="wrap bar"><span><b>KIET Skyline</b> · Ghaziabad-Meerut Road, Ghaziabad 201206</span><span>+91-7949335337 · admissions@kiet.edu</span></div></footer>
    <Chat key={user?.id ?? "guest"} user={user} state={chat} open={openChat} close={() => setChat({ open: false, ask: null })} />
  </>;
}
createRoot(document.getElementById("root")).render(<StrictMode><App /></StrictMode>);
