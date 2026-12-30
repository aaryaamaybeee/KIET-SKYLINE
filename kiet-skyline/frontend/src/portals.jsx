import { useState } from "react";
import { api, getToken, Card, Form, Load, Stats, Table, Tabs, useAction, useLoad } from "./lib.jsx";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const nice = (s) => (s || "").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
const Head = ({ title, sub }) => <div className="portalhead"><h2>{title}</h2><p>{sub}</p></div>;
const Bar = ({ label, value, max, text }) => <div className="hbar"><span>{label}</span><i><b style={{ width: `${max ? (100 * value) / max : 0}%` }} /></i><em>{text ?? value}</em></div>;
const Del = ({ onClick }) => <button className="btn soft" onClick={() => confirm("Pakka delete karna hai?") && onClick()}>Delete</button>;

function Week({ path }) {
  const q = useLoad(path);
  const today = DAYS[new Date().getDay() - 1];
  const [day, setDay] = useState(today || "Monday");
  return <Card><div className="chips">{DAYS.map((d) => <button key={d} aria-pressed={d === day} onClick={() => setDay(d)}>{d}{d === today && " (today)"}</button>)}</div>
    <Load q={q}>{(rows) => <Table head={["Time", "Subject", "Room", "Details"]} empty="No classes on this day." rows={rows.filter((r) => r.day === day).map((r) => [r.slot, <b>{r.subject}</b>, r.room, r.detail])} />}</Load></Card>;
}

function Files({ user }) {
  const q = useLoad("/files");
  const [note, run] = useAction();
  const download = (f) => run(async () => {
    const res = await fetch(`/api/files/${f.id}/download`, { headers: { Authorization: `Bearer ${getToken()}` } });
    if (!res.ok) throw new Error("Download nahi ho paya.");
    const url = URL.createObjectURL(await res.blob());
    Object.assign(document.createElement("a"), { href: url, download: f.filename }).click(); URL.revokeObjectURL(url);
  });
  const upload = (e) => {
    e.preventDefault(); const el = e.currentTarget;
    run(async () => { await api("/files", { form: new FormData(el) }); el.reset(); await q.reload(); }, "File upload ho gayi.");
  };
  return <>{note}
    {user.role !== "student" && <Card title="Upload a file"><form className="form" onSubmit={upload}>
      <label>Title<input name="title" required /></label><label>File<input name="file" type="file" required /></label>
      <label>Visible to<select name="audience">{(user.role === "admin" ? ["students", "staff", "public"] : ["students", "staff"]).map((o) => <option key={o}>{o}</option>)}</select></label>
      <button className="btn">Upload</button></form></Card>}
    <Card title="Files"><Load q={q}>{(rows) => <Table head={["Title", "File", "Visible to", ""]} empty="No files shared yet." rows={rows.map((f) => [f.title, f.filename, f.audience,
      <span className="tools"><button className="btn soft" onClick={() => download(f)}>Download</button>{(user.role === "admin" || f.uploaded_by === user.id) && <Del onClick={() => run(async () => { await api(`/files/${f.id}`, { method: "DELETE" }); await q.reload(); })} />}</span>])} />}</Load></Card></>;
}

/* ------------------------------------------------------------ student */
function Records() {
  const q = useLoad("/student/dashboard");
  return <Load q={q}>{({ attendance, marks, fees }) => <>
    <Stats items={[[(attendance?.overall?.percent ?? "-") + "%", "Attendance"], [(marks?.overall_percent ?? "-") + "%", "Marks"], ["₹" + (fees?.total_due ?? 0).toLocaleString("en-IN"), "Fee due"]]} />
    <div className="grid two">
      <Card title="Attendance by subject">{attendance?.subjects.map((s) => <Bar key={s.subject} label={s.subject} value={s.percent} max={100} text={s.percent + "%" + (s.status === "short" ? " (short)" : "")} />)}</Card>
      <Card title="Marks"><Table head={["Subject", "Scores"]} rows={(marks?.subjects || []).map((s) => [s.subject, s.exams.map((e) => `${e.exam}: ${e.marks}/${e.max}`).join(", ")])} /></Card>
    </div>
    <Card title="Fees"><Table head={["Term", "Amount", "Paid", "Due date", "Status"]} rows={(fees?.items || []).map((f) => [f.term, "₹" + f.amount.toLocaleString("en-IN"), "₹" + f.paid.toLocaleString("en-IN"), f.due_date, nice(f.status)])} /></Card>
  </>}</Load>;
}

function Placements() {
  const q = useLoad("/placements/drives");
  const [note, run] = useAction();
  return <>{note}<Card><Load q={q}>{(rows) => <Table head={["Company", "Role", "Package", "Last date", ""]} rows={rows.map((d) => [<b>{d.company}</b>, d.role, d.ctc_lpa + " LPA", d.last_date,
    d.status !== "open" ? "Closed" : d.eligible ? <button className="btn" onClick={() => run(() => api(`/placements/apply/${d.id}`, { method: "POST" }), `${d.company} ke liye apply ho gaya.`)}>Apply</button> : <small className="muted">{d.reasons?.join("; ")}</small>])} />}</Load></Card></>;
}

function Help() {
  const q = useLoad("/tickets");
  const [note, run] = useAction();
  return <>{note}<div className="grid two">
    <Card title="New help request"><Form submit="Send request" fields={[["subject", "Subject (min 3 letters)"], ["description", "What is the problem?"]]}
      onSubmit={(f) => run(async () => { await api("/tickets", { body: f }); await q.reload(); }, "Request bhej di gayi.")} /></Card>
    <Card title="My requests"><Load q={q}>{(rows) => <Table head={["ID", "Subject", "Status"]} empty="No requests yet." rows={rows.map((t) => [t.code, t.subject, nice(t.status)])} />}</Load></Card>
  </div></>;
}

function Notices() {
  const q = useLoad("/notifications");
  return <Card><Load q={q}>{(rows) => rows.length ? rows.map((n) => <p className="row" key={n.id}>{n.text}</p>) : <p className="muted">No notifications.</p>}</Load></Card>;
}

export function Student({ user }) {
  const s = user.student || {};
  return <><Head title={user.name} sub={`${s.roll_no} · ${s.department}, year ${s.year}, section ${s.section} · CGPA ${s.cgpa}`} />
    <Tabs tabs={{ Overview: () => <Records />, Timetable: () => <Week path="/student/timetable" />, Placements: () => <Placements />, "Help requests": () => <Help />, Files: () => <Files user={user} />, Notifications: () => <Notices /> }} /></>;
}

/* ------------------------------------------------------------ faculty */
function Marks() {
  const list = useLoad("/manage/students?limit=500");
  const [sid, setSid] = useState(""), [detail, setDetail] = useState(null);
  const [note, run] = useAction();
  const open = (id) => { setSid(id); setDetail(null); if (id) run(async () => setDetail(await api("/manage/students/" + id))); };
  return <Card><Load q={list}>{(rows) => <label className="pick">Student<select value={sid} onChange={(e) => open(e.target.value)}><option value="">Select a student</option>{rows.map((s) => <option key={s.id} value={s.id}>{s.roll_no} · {s.name}</option>)}</select></label>}</Load>{note}
    {detail && <><Table head={["Subject", "Exam", "Marks"]} rows={detail.marks.map((m) => [m.subject, m.exam, `${m.marks}/${m.max_marks}`])} />
      <h3>Add or update marks</h3>
      <Form key={sid} submit="Save marks" fields={[["subject", "Subject", "text", [...new Set(detail.attendance.map((a) => a.subject))]], ["exam", "Exam", "text", ["CT-1", "CT-2", "PUT"]], ["marks", "Marks", "number"], ["max_marks", "Out of", "number"]]}
        onSubmit={(f) => run(async () => { await api(`/manage/students/${sid}/marks`, { method: "PUT", body: { ...f, marks: +f.marks, max_marks: +f.max_marks } }); setDetail(await api("/manage/students/" + sid)); }, "Marks save ho gaye.")} /></>}
  </Card>;
}

export function Faculty({ user }) {
  return <><Head title={user.name} sub="Faculty portal" />
    <Tabs tabs={{ "My schedule": () => <Week path="/faculty/timetable" />, "Students and marks": () => <Marks />, "Share files": () => <Files user={user} /> }} /></>;
}

/* ------------------------------------------------------------ admin */
function Overview() {
  const q = useLoad("/admin/overview");
  return <Load q={q}>{(d) => {
    const top = (rows) => Math.max(1, ...rows.map((r) => r.n));
    return <>
      <Stats items={[[d.students, "Students"], [d.faculty, "Faculty"], [d.questions, "Questions, 14 days"], [d.open_requests, "Open help requests"]]} />
      <div className="grid two">
        <Card title="Questions per day"><div className="cols">{d.daily.map((r) => <div key={r.label}><em>{r.n}</em><b style={{ height: (110 * r.n) / top(d.daily) }} /><small>{r.label.slice(8)}</small></div>)}</div></Card>
        <Card title="Students by department">{d.departments.map((r) => <Bar key={r.label} label={r.label} value={r.n} max={top(d.departments)} />)}</Card>
        <Card title="Agents working"><Table head={["Agent", "Status", "Answers", "Speed"]} rows={d.agents.map((a) => [a.name, <span className="pill">{a.answers ? "Working" : "Ready"}</span>, a.answers, a.ms != null ? a.ms + " ms" : "-"])} /></Card>
        <div>
          <Card title="System health"><Table head={["Part", "State"]} rows={[["Server", `Running ${d.health.uptime_min} min`], ["Database", d.health.database], ["Knowledge base", d.health.kb_sections + " sections"], ["Answer mode", d.health.answer_mode]]} /></Card>
          <Card title="Help requests by status">{d.requests.map((r) => <Bar key={r.label} label={nice(r.label)} value={r.n} max={top(d.requests)} />)}</Card>
        </div>
      </div>
      <p className="muted small">Figures include the sample data that ships with the project.</p>
    </>;
  }}</Load>;
}

function People({ kind }) {
  const isStudent = kind === "students";
  const q = useLoad(isStudent ? "/manage/students?limit=500" : "/manage/faculty");
  const [note, run] = useAction();
  const [find, setFind] = useState("");
  const remove = (id) => run(async () => { await api(`/manage/${kind}/${id}`, { method: "DELETE" }); await q.reload(); }, "Delete ho gaya.");
  const add = (f) => run(async () => {
    const body = isStudent ? { ...f, year: +f.year, email: undefined, password: undefined } : f;
    const made = await api("/manage/" + kind, { body });
    if (!isStudent && f.department) await api(`/manage/faculty/${made.id}/assignments`, { method: "PUT", body: [{ department: f.department }] });
    await q.reload();
  }, "Add ho gaya.");
  const depts = ["CSE", "CSE-AIML", "IT", "ECE", "EE", "ME", "CE"];
  return <>{note}
    <Card title={isStudent ? "Add student" : "Add faculty"}><Form submit="Add" onSubmit={add} fields={isStudent
      ? [["roll_no", "Roll number"], ["name", "Name"], ["department", "Department", "text", depts], ["year", "Year", "text", [1, 2, 3, 4]]]
      : [["name", "Name"], ["email", "Email", "email"], ["password", "Password (8+, letters and digits)", "password"], ["department", "Department", "text", depts]]} /></Card>
    <Card><input placeholder="Search" aria-label="Search" value={find} onChange={(e) => setFind(e.target.value)} />
      <Load q={q}>{(rows) => <Table head={isStudent ? ["Roll number", "Name", "Department", "Year", ""] : ["Name", "Email", "Departments", ""]}
        rows={rows.filter((r) => (r.name + (r.roll_no || r.email)).toLowerCase().includes(find.toLowerCase())).map((r) => isStudent
          ? [r.roll_no, r.name, r.department, r.year, <Del onClick={() => remove(r.id)} />]
          : [r.name, r.email, [...new Set(r.assignments.map((a) => a.department))].join(", "), <Del onClick={() => remove(r.id)} />])} />}</Load></Card></>;
}

function Requests() {
  const q = useLoad("/admin/tickets");
  const [note, run] = useAction();
  const set = (code, status) => run(async () => { await api("/admin/tickets/" + code, { method: "PATCH", body: { status } }); await q.reload(); }, code + " update ho gaya.");
  return <>{note}<Card><Load q={q}>{(rows) => <Table head={["ID", "Subject", "From", "Priority", "Status"]} rows={rows.map((t) => [t.code, t.subject, t.requester || "Guest", nice(t.priority),
    <select aria-label={"Status of " + t.code} value={t.status} onChange={(e) => set(t.code, e.target.value)}>{["open", "in_progress", "waiting_user", "resolved", "closed"].map((s) => <option key={s} value={s}>{nice(s)}</option>)}</select>])} />}</Load></Card></>;
}

function Dates() {
  const ev = useLoad("/events"), cal = useLoad("/calendar");
  const [note, run] = useAction();
  const add = (path, q) => (f) => run(async () => { await api(path, { body: f }); await q.reload(); }, "Add ho gaya.");
  const del = (path, q) => run(async () => { await api(path, { method: "DELETE" }); await q.reload(); }, "Delete ho gaya.");
  return <>{note}<div className="grid two">
    <div><Card title="Add event"><Form submit="Add event" onSubmit={add("/manage/events", ev)} fields={[["title", "Title"], ["date", "Date", "date"], ["venue", "Venue"]]} /></Card>
      <Card title="Events"><Load q={ev}>{(d) => <Table head={["Title", "Date", ""]} rows={d.events.map((e) => [e.title, e.date, <Del onClick={() => del("/manage/events/" + e.id, ev)} />])} />}</Load></Card></div>
    <div><Card title="Add calendar date"><Form submit="Add date" onSubmit={add("/manage/calendar", cal)} fields={[["title", "Title"], ["date", "Date", "date"], ["kind", "Type", "text", ["academic", "exam", "holiday", "deadline", "result"]]]} /></Card>
      <Card title="Academic calendar"><Load q={cal}>{(d) => <Table head={["Title", "Date", ""]} rows={d.items.map((c) => [c.title, c.date, <Del onClick={() => del("/manage/calendar/" + c.id, cal)} />])} />}</Load></Card></div>
  </div></>;
}

export function Admin({ user }) {
  return <><Head title="Admin" sub="College overview and day-to-day management" />
    <Tabs tabs={{ Overview: () => <Overview />, Students: () => <People key="s" kind="students" />, Faculty: () => <People key="f" kind="faculty" />, "Help requests": () => <Requests />, "Events and dates": () => <Dates />, Documents: () => <Files user={user} /> }} /></>;
}
