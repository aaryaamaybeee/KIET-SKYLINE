"""Role-based management API: students, faculty, uploads (CSV/XLSX) and files.

Access matrix
  student : read-only, own records only (existing /student/* and /chat endpoints)
  faculty : read + write for students inside their assignments (department / year / subject)
            read-only for their own profile; no access to other faculty, users, fees or roles
  admin   : read + write for students AND faculty, plus fees, assignments, files and knowledge base
Every write is audit-logged.
"""
import csv
import io
import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel, Field

from .agents import audit
from .agents.knowledge import knowledge_agent
from .config import BASE, settings
from .db import db, execute, query, query_one, utcnow
from .security import hash_password, optional_user, password_problem, require_role, require_user

router = APIRouter(tags=["management"])
staff = require_role("admin", "faculty")
admin_only = require_role("admin")

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE / "data" / "uploads")))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
ALLOWED_EXT = {".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg"}
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def _ip(r: Request) -> str:
    return r.client.host if r.client else ""


# ---------------------------------------------------------------- permissions
def assignments(user_id: int) -> list[dict]:
    return query("SELECT department,year,subject FROM faculty_assignments WHERE user_id=?", (user_id,))


def can_write_student(user: dict, student: dict, subject: str | None = None) -> bool:
    if user["role"] == "admin":
        return True
    if user["role"] != "faculty":
        return False
    for a in assignments(user["id"]):
        if a["department"].lower() != student["department"].lower():
            continue
        if a["year"] is not None and a["year"] != student["year"]:
            continue
        if subject and a["subject"] and a["subject"].lower() != subject.lower():
            continue
        return True
    return False


def can_read_student(user: dict, student: dict) -> bool:
    return can_write_student(user, student)  # faculty read scope == write scope


def get_student(sid: int) -> dict:
    s = query_one("SELECT * FROM students WHERE id=?", (sid,))
    if not s:
        raise HTTPException(404, "Student not found.")
    return s


def require_write(user: dict, student: dict, subject: str | None = None) -> None:
    if not can_write_student(user, student, subject):
        raise HTTPException(403, "You are not assigned to this student" + (f" / subject {subject}." if subject else "."))


def _notify(student_id: int, text: str) -> None:
    for u in query("SELECT id FROM users WHERE student_id=?", (student_id,)):
        execute("INSERT INTO notifications(user_id,text,kind,created_at) VALUES(?,?,?,?)", (u["id"], text, "academic", utcnow()))


# ---------------------------------------------------------------- students
class StudentIn(BaseModel):
    roll_no: str = Field(min_length=3, max_length=20)
    name: str = Field(min_length=2, max_length=80)
    department: str
    year: int = Field(ge=1, le=4)
    section: str | None = None
    cgpa: float | None = Field(None, ge=0, le=10)
    backlogs: int = Field(0, ge=0)
    email: str | None = None
    password: str | None = None  # if given together with email, a student login is created


class StudentPatch(BaseModel):
    name: str | None = None
    department: str | None = None
    year: int | None = Field(None, ge=1, le=4)
    section: str | None = None
    cgpa: float | None = Field(None, ge=0, le=10)
    backlogs: int | None = Field(None, ge=0)
    email: str | None = None


FACULTY_EDITABLE = {"section", "cgpa", "backlogs"}


@router.get("/manage/students")
def list_students(department: str | None = None, year: int | None = None, q: str | None = None,
                  limit: int = Query(100, le=500), user: dict = Depends(staff)):
    sql, args = "SELECT * FROM students WHERE 1=1", []
    if department:
        sql += " AND lower(department)=lower(?)"; args.append(department)
    if year:
        sql += " AND year=?"; args.append(year)
    if q:
        sql += " AND (roll_no LIKE ? OR name LIKE ?)"; args += [f"%{q}%", f"%{q}%"]
    rows = query(sql + " ORDER BY roll_no", tuple(args))
    return [r for r in rows if can_read_student(user, r)][:limit]


@router.get("/manage/students/{sid}")
def student_detail(sid: int, user: dict = Depends(staff)):
    s = get_student(sid)
    if not can_read_student(user, s):
        raise HTTPException(403, "You are not assigned to this student.")
    out = {"student": s,
           "attendance": query("SELECT subject,attended,total FROM attendance WHERE student_id=?", (sid,)),
           "marks": query("SELECT subject,exam,marks,max_marks FROM marks WHERE student_id=?", (sid,))}
    if user["role"] == "admin":
        out["fees"] = query("SELECT term,amount,paid,due_date FROM fees WHERE student_id=?", (sid,))
    return out


@router.post("/manage/students", status_code=201)
def create_student(body: StudentIn, request: Request, actor: dict = Depends(admin_only)):
    if query_one("SELECT 1 FROM students WHERE roll_no=?", (body.roll_no.upper(),)):
        raise HTTPException(409, "A student with this roll number already exists.")
    if body.password:
        if not body.email:
            raise HTTPException(422, "An email is required to create a login.")
        if (p := password_problem(body.password)):
            raise HTTPException(422, p)
        if query_one("SELECT 1 FROM users WHERE email=?", (body.email.lower(),)):
            raise HTTPException(409, "This email is already registered.")
    sid = execute("INSERT INTO students(roll_no,name,department,year,section,cgpa,backlogs,email,claimed) VALUES(?,?,?,?,?,?,?,?,?)",
                  (body.roll_no.upper(), body.name, body.department, body.year, body.section, body.cgpa, body.backlogs,
                   body.email, 1 if body.password else 0))
    if body.password:
        execute("INSERT INTO users(email,password_hash,role,name,student_id,created_at) VALUES(?,?,'student',?,?,?)",
                (body.email.lower(), hash_password(body.password), body.name, sid, utcnow()))
    audit.log("student_created", actor["id"], {"student_id": sid, "roll_no": body.roll_no}, _ip(request))
    return get_student(sid)


@router.patch("/manage/students/{sid}")
def update_student(sid: int, body: StudentPatch, request: Request, actor: dict = Depends(staff)):
    s = get_student(sid)
    require_write(actor, s)
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    if not changes:
        raise HTTPException(422, "Nothing to update.")
    if actor["role"] == "faculty":
        denied = set(changes) - FACULTY_EDITABLE
        if denied:
            raise HTTPException(403, f"Faculty can edit only: {', '.join(sorted(FACULTY_EDITABLE))}. Not allowed: {', '.join(sorted(denied))}.")
    execute(f"UPDATE students SET {','.join(k + '=?' for k in changes)} WHERE id=?", (*changes.values(), sid))
    audit.log("student_updated", actor["id"], {"student_id": sid, "changes": changes}, _ip(request))
    return get_student(sid)


@router.delete("/manage/students/{sid}")
def delete_student(sid: int, request: Request, actor: dict = Depends(admin_only)):
    get_student(sid)
    with db() as c:
        for u in c.execute("SELECT id FROM users WHERE student_id=?", (sid,)).fetchall():
            c.execute("DELETE FROM notifications WHERE user_id=?", (u["id"],))
            c.execute("UPDATE tickets SET user_id=NULL WHERE user_id=?", (u["id"],))
            c.execute("DELETE FROM users WHERE id=?", (u["id"],))
        for t in ("attendance", "marks", "fees", "applications", "placement_results"):
            c.execute(f"DELETE FROM {t} WHERE student_id=?", (sid,))
        c.execute("DELETE FROM students WHERE id=?", (sid,))
    audit.log("student_deleted", actor["id"], {"student_id": sid}, _ip(request))
    return {"deleted": sid}


# ---- single-record academic writes (faculty + admin)
class MarkIn(BaseModel):
    subject: str
    exam: str
    marks: float = Field(ge=0)
    max_marks: float = Field(gt=0)


class AttendanceIn(BaseModel):
    subject: str
    attended: int = Field(ge=0)
    total: int = Field(ge=0)


class FeeIn(BaseModel):
    term: str
    amount: float = Field(ge=0)
    paid: float = Field(ge=0)
    due_date: str


def _upsert_mark(sid, subject, exam, marks, max_marks):
    row = query_one("SELECT id FROM marks WHERE student_id=? AND lower(subject)=lower(?) AND lower(exam)=lower(?)", (sid, subject, exam))
    if row:
        execute("UPDATE marks SET marks=?,max_marks=? WHERE id=?", (marks, max_marks, row["id"]))
    else:
        execute("INSERT INTO marks(student_id,subject,exam,marks,max_marks) VALUES(?,?,?,?,?)", (sid, subject, exam, marks, max_marks))


def _upsert_att(sid, subject, attended, total):
    row = query_one("SELECT id FROM attendance WHERE student_id=? AND lower(subject)=lower(?)", (sid, subject))
    if row:
        execute("UPDATE attendance SET attended=?,total=? WHERE id=?", (attended, total, row["id"]))
    else:
        execute("INSERT INTO attendance(student_id,subject,attended,total) VALUES(?,?,?,?)", (sid, subject, attended, total))


@router.put("/manage/students/{sid}/marks")
def put_marks(sid: int, body: MarkIn, request: Request, actor: dict = Depends(staff)):
    s = get_student(sid)
    require_write(actor, s, body.subject)
    if body.marks > body.max_marks:
        raise HTTPException(422, "Marks cannot exceed the maximum marks.")
    _upsert_mark(sid, body.subject, body.exam, body.marks, body.max_marks)
    _notify(sid, f"New marks published: {body.subject} {body.exam} - {body.marks:g}/{body.max_marks:g}.")
    audit.log("marks_saved", actor["id"], {"student_id": sid, **body.model_dump()}, _ip(request))
    return {"ok": True}


@router.put("/manage/students/{sid}/attendance")
def put_attendance(sid: int, body: AttendanceIn, request: Request, actor: dict = Depends(staff)):
    s = get_student(sid)
    require_write(actor, s, body.subject)
    if body.attended > body.total:
        raise HTTPException(422, "Attended classes cannot exceed total classes.")
    _upsert_att(sid, body.subject, body.attended, body.total)
    audit.log("attendance_saved", actor["id"], {"student_id": sid, **body.model_dump()}, _ip(request))
    return {"ok": True}


@router.put("/manage/students/{sid}/fees")
def put_fee(sid: int, body: FeeIn, request: Request, actor: dict = Depends(admin_only)):
    get_student(sid)
    if body.paid > body.amount:
        raise HTTPException(422, "Paid amount cannot exceed the fee amount.")
    row = query_one("SELECT id FROM fees WHERE student_id=? AND lower(term)=lower(?)", (sid, body.term))
    if row:
        execute("UPDATE fees SET amount=?,paid=?,due_date=? WHERE id=?", (body.amount, body.paid, body.due_date, row["id"]))
    else:
        execute("INSERT INTO fees(student_id,term,amount,paid,due_date) VALUES(?,?,?,?,?)", (sid, body.term, body.amount, body.paid, body.due_date))
    audit.log("fee_saved", actor["id"], {"student_id": sid, **body.model_dump()}, _ip(request))
    return {"ok": True}


# ---------------------------------------------------------------- faculty (admin only for write)
class FacultyIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str
    password: str


class FacultyPatch(BaseModel):
    name: str | None = None
    email: str | None = None
    password: str | None = None


class AssignmentIn(BaseModel):
    department: str
    year: int | None = Field(None, ge=1, le=4)
    subject: str | None = None


def _faculty(fid: int) -> dict:
    f = query_one("SELECT id,name,email,role,created_at,last_login FROM users WHERE id=? AND role='faculty'", (fid,))
    if not f:
        raise HTTPException(404, "Faculty member not found.")
    return f


@router.get("/manage/faculty")
def list_faculty(_: dict = Depends(admin_only)):
    rows = query("SELECT id,name,email,created_at,last_login FROM users WHERE role='faculty' ORDER BY name")
    for r in rows:
        r["assignments"] = assignments(r["id"])
    return rows


@router.get("/manage/me/assignments")
def my_assignments(user: dict = Depends(staff)):
    return {"role": user["role"], "assignments": assignments(user["id"]) if user["role"] == "faculty" else "all"}


@router.post("/manage/faculty", status_code=201)
def create_faculty(body: FacultyIn, request: Request, actor: dict = Depends(admin_only)):
    if (p := password_problem(body.password)):
        raise HTTPException(422, p)
    if query_one("SELECT 1 FROM users WHERE email=?", (body.email.lower(),)):
        raise HTTPException(409, "This email is already registered.")
    fid = execute("INSERT INTO users(email,password_hash,role,name,created_at) VALUES(?,?,'faculty',?,?)",
                  (body.email.lower(), hash_password(body.password), body.name, utcnow()))
    audit.log("faculty_created", actor["id"], {"faculty_id": fid}, _ip(request))
    return _faculty(fid)


@router.patch("/manage/faculty/{fid}")
def update_faculty(fid: int, body: FacultyPatch, request: Request, actor: dict = Depends(admin_only)):
    _faculty(fid)
    if body.name:
        execute("UPDATE users SET name=? WHERE id=?", (body.name, fid))
    if body.email:
        if query_one("SELECT 1 FROM users WHERE email=? AND id<>?", (body.email.lower(), fid)):
            raise HTTPException(409, "This email is already registered.")
        execute("UPDATE users SET email=? WHERE id=?", (body.email.lower(), fid))
    if body.password:
        if (p := password_problem(body.password)):
            raise HTTPException(422, p)
        execute("UPDATE users SET password_hash=?, failed_attempts=0, locked_until=NULL WHERE id=?", (hash_password(body.password), fid))
    audit.log("faculty_updated", actor["id"], {"faculty_id": fid, "fields": [k for k, v in body.model_dump().items() if v]}, _ip(request))
    return _faculty(fid)


@router.delete("/manage/faculty/{fid}")
def delete_faculty(fid: int, request: Request, actor: dict = Depends(admin_only)):
    _faculty(fid)
    with db() as c:
        c.execute("DELETE FROM faculty_assignments WHERE user_id=?", (fid,))
        c.execute("DELETE FROM notifications WHERE user_id=?", (fid,))
        c.execute("UPDATE tickets SET user_id=NULL WHERE user_id=?", (fid,))
        c.execute("DELETE FROM users WHERE id=?", (fid,))
    audit.log("faculty_deleted", actor["id"], {"faculty_id": fid}, _ip(request))
    return {"deleted": fid}


@router.put("/manage/faculty/{fid}/assignments")
def set_assignments(fid: int, body: list[AssignmentIn], request: Request, actor: dict = Depends(admin_only)):
    _faculty(fid)
    with db() as c:
        c.execute("DELETE FROM faculty_assignments WHERE user_id=?", (fid,))
        for a in body:
            c.execute("INSERT INTO faculty_assignments(user_id,department,year,subject) VALUES(?,?,?,?)", (fid, a.department, a.year, a.subject))
    audit.log("faculty_assignments_set", actor["id"], {"faculty_id": fid, "count": len(body)}, _ip(request))
    return {"faculty_id": fid, "assignments": assignments(fid)}


# ---------------------------------------------------------------- bulk upload (CSV / XLSX)
KINDS = {
    "marks": ["roll_no", "subject", "exam", "marks", "max_marks"],
    "attendance": ["roll_no", "subject", "attended", "total"],
    "timetable": ["department", "year", "day", "slot", "subject", "room", "faculty"],
}
EXAMPLES = {
    "marks": "KT22CS001,DBMS,CT-1,25,30",
    "attendance": "KT22CS001,DBMS,43,45",
    "timetable": "CSE,4,Monday,09:00-10:00,DBMS,B-101,Dr. R. Mehta",
}


def _header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h or "").strip().lower()).strip("_")


def _read_rows(name: str, data: bytes) -> list[dict]:
    ext = Path(name).suffix.lower()
    if ext == ".csv":
        text = data.decode("utf-8-sig", errors="replace")
        raw = list(csv.reader(io.StringIO(text)))
    elif ext == ".xlsx":
        from openpyxl import load_workbook
        ws = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
        raw = [["" if v is None else str(v) for v in row] for row in ws.iter_rows(values_only=True)]
    else:
        raise HTTPException(415, "Upload a .csv or .xlsx file.")
    raw = [r for r in raw if any(str(x).strip() for x in r)]
    if len(raw) < 2:
        raise HTTPException(422, "The file has no data rows.")
    head = [_header(h) for h in raw[0]]
    return [{head[i]: (str(v).strip() if i < len(head) else "") for i, v in enumerate(r) if i < len(head)} for r in raw[1:]]


def _num(v, name, minimum=0.0):
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number")
    if x < minimum:
        raise ValueError(f"{name} must be at least {minimum:g}")
    return x


@router.get("/upload/templates/{kind}", response_class=PlainTextResponse)
def template(kind: str, _: dict = Depends(staff)):
    if kind not in KINDS:
        raise HTTPException(404, "Unknown template. Use marks, attendance or timetable.")
    return ",".join(KINDS[kind]) + "\n" + EXAMPLES[kind] + "\n"


@router.post("/upload/{kind}")
async def bulk_upload(kind: str, request: Request, file: UploadFile = File(...), dry_run: bool = Form(False),
                      mode: str = Form("append"), actor: dict = Depends(staff)):
    """Validate every row first. All-or-nothing: if any row fails, nothing is written. Use dry_run=true to only validate."""
    if kind not in KINDS:
        raise HTTPException(404, "Unknown upload type. Use marks, attendance or timetable.")
    if kind == "timetable" and mode not in ("append", "replace"):
        raise HTTPException(422, "mode must be append or replace.")
    data = await file.read()
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {MAX_UPLOAD_MB} MB.")
    rows = _read_rows(file.filename or "upload.csv", data)
    missing = [c for c in KINDS[kind] if c not in rows[0] and not (kind == "timetable" and c in ("room", "faculty"))]
    if missing:
        raise HTTPException(422, f"Missing columns: {', '.join(missing)}. Download the template from /upload/templates/{kind}.")

    errors, ops, cache = [], [], {}
    for n, r in enumerate(rows, start=2):  # row 1 is the header
        try:
            if kind == "timetable":
                dept, year = r["department"], int(_num(r["year"], "year", 1))
                day = next((d for d in DAYS if d.lower() == r["day"].lower()), None)
                if not day:
                    raise ValueError("day must be Monday to Saturday")
                if not r["slot"] or not r["subject"]:
                    raise ValueError("slot and subject are required")
                if actor["role"] == "faculty" and not can_write_student(actor, {"department": dept, "year": year}, r["subject"]):
                    raise PermissionError("you are not assigned to this department/year/subject")
                ops.append((dept, year, day, r["slot"], r["subject"], r.get("room", ""), r.get("faculty", "")))
                continue
            roll = r["roll_no"].upper()
            if roll not in cache:
                cache[roll] = query_one("SELECT * FROM students WHERE roll_no=?", (roll,))
            s = cache[roll]
            if not s:
                raise ValueError(f"unknown roll number {roll}")
            if not r["subject"]:
                raise ValueError("subject is required")
            if not can_write_student(actor, s, r["subject"]):
                raise PermissionError(f"you are not assigned to {roll} / {r['subject']}")
            if kind == "marks":
                m, mx = _num(r["marks"], "marks"), _num(r["max_marks"], "max_marks", 0.01)
                if m > mx:
                    raise ValueError("marks exceed max_marks")
                if not r["exam"]:
                    raise ValueError("exam is required")
                ops.append((s["id"], r["subject"], r["exam"], m, mx))
            else:
                a, t = int(_num(r["attended"], "attended")), int(_num(r["total"], "total"))
                if a > t:
                    raise ValueError("attended exceeds total")
                ops.append((s["id"], r["subject"], a, t))
        except (ValueError, PermissionError, KeyError) as e:
            errors.append({"row": n, "error": str(e).strip("'") if not isinstance(e, KeyError) else f"missing value {e}"})

    result = {"kind": kind, "rows": len(rows), "valid_rows": len(ops), "errors": errors[:50], "error_count": len(errors),
              "dry_run": dry_run, "applied": False}
    if errors or dry_run:
        return result
    touched = set()
    with db() as c:
        if kind == "timetable" and mode == "replace":
            for dept, year in {(o[0], o[1]) for o in ops}:
                c.execute("DELETE FROM timetable WHERE lower(department)=lower(?) AND year=?", (dept, year))
        for o in ops:
            if kind == "timetable":
                c.execute("INSERT INTO timetable(department,year,day,slot,subject,room,faculty) VALUES(?,?,?,?,?,?,?)", o)
            elif kind == "marks":
                row = c.execute("SELECT id FROM marks WHERE student_id=? AND lower(subject)=lower(?) AND lower(exam)=lower(?)", o[:3]).fetchone()
                if row:
                    c.execute("UPDATE marks SET marks=?,max_marks=? WHERE id=?", (o[3], o[4], row["id"]))
                else:
                    c.execute("INSERT INTO marks(student_id,subject,exam,marks,max_marks) VALUES(?,?,?,?,?)", o)
                touched.add(o[0])
            else:
                row = c.execute("SELECT id FROM attendance WHERE student_id=? AND lower(subject)=lower(?)", o[:2]).fetchone()
                if row:
                    c.execute("UPDATE attendance SET attended=?,total=? WHERE id=?", (o[2], o[3], row["id"]))
                else:
                    c.execute("INSERT INTO attendance(student_id,subject,attended,total) VALUES(?,?,?,?)", o)
                touched.add(o[0])
    if kind != "timetable":
        for sid in touched:
            _notify(sid, f"Your {kind} records were updated.")
    audit.log(f"bulk_upload_{kind}", actor["id"], {"file": file.filename, "rows": len(ops), "mode": mode}, _ip(request))
    return {**result, "applied": True, "students_notified": len(touched)}


# ---------------------------------------------------------------- files
MAGIC = {".pdf": b"%PDF", ".docx": b"PK", ".xlsx": b"PK", ".pptx": b"PK", ".png": b"\x89PNG", ".jpg": b"\xff\xd8", ".jpeg": b"\xff\xd8"}
AUDIENCES = {"public": 0, "students": 1, "staff": 2}


def _can_see(user: dict | None, f: dict) -> bool:
    if f["audience"] == "public":
        return True
    if not user:
        return False
    if user["role"] == "admin":
        return True
    if user["role"] == "faculty":
        return True
    return f["audience"] == "students"  # students see public + students files


def _extract_text(path: Path, ext: str) -> str:
    if ext in (".txt", ".md", ".csv"):
        return path.read_text(encoding="utf-8", errors="replace")
    if ext == ".pdf":
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    if ext == ".docx":
        import docx
        return "\n".join(p.text for p in docx.Document(str(path)).paragraphs)
    raise HTTPException(422, "Only .txt, .md, .pdf and .docx files can be added to the knowledge base.")


def _to_kb_markdown(title: str, text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    parts, cur = [], ""
    for para in text.split("\n\n"):
        if len(cur) + len(para) > 1200 and cur:
            parts.append(cur); cur = ""
        cur += para + "\n\n"
    if cur.strip():
        parts.append(cur)
    return f"# {title}\n\n" + "\n".join(f"## {title} - part {i}\n{p.strip()}\n" for i, p in enumerate(parts, 1))


@router.post("/files", status_code=201)
async def upload_file(request: Request, file: UploadFile = File(...), title: str = Form(...), category: str = Form("general"),
                      audience: str = Form("students"), department: str | None = Form(None), add_to_kb: bool = Form(False),
                      actor: dict = Depends(staff)):
    """Faculty and admin upload study material, notices, circulars. add_to_kb (admin, public files only) makes it searchable by the chatbot."""
    if audience not in AUDIENCES:
        raise HTTPException(422, "audience must be public, students or staff.")
    if actor["role"] == "faculty" and audience == "public":
        raise HTTPException(403, "Only admin can publish public files.")
    if add_to_kb and (actor["role"] != "admin" or audience != "public"):
        raise HTTPException(403, "Only admin can add public files to the knowledge base.")
    name = Path(file.filename or "").name
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(415, f"File type not allowed. Allowed: {', '.join(sorted(ALLOWED_EXT))}")
    data = await file.read()
    if not data:
        raise HTTPException(422, "The file is empty.")
    if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"File is larger than {MAX_UPLOAD_MB} MB.")
    if ext in MAGIC and not data.startswith(MAGIC[ext]):
        raise HTTPException(422, "File content does not match its extension.")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid.uuid4().hex}{ext}"
    path = UPLOAD_DIR / stored
    path.write_bytes(data)
    kb_text = None
    if add_to_kb:
        try:
            kb_text = _extract_text(path, ext)
        except HTTPException:
            path.unlink(missing_ok=True); raise
        if len(kb_text.strip()) < 50:
            path.unlink(missing_ok=True)
            raise HTTPException(422, "No readable text found in this file.")
    fid = execute("INSERT INTO uploaded_files(title,category,audience,department,filename,stored_name,size,uploaded_by,in_kb,created_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (title.strip(), category, audience, department, name, stored, len(data), actor["id"], 1 if add_to_kb else 0, utcnow()))
    chunks = None
    if add_to_kb:
        (settings.KB_DIR / f"uploaded_{fid}.md").write_text(_to_kb_markdown(title.strip(), kb_text), encoding="utf-8")
        chunks = knowledge_agent.reload()
    audit.log("file_uploaded", actor["id"], {"file_id": fid, "name": name, "audience": audience, "kb": add_to_kb}, _ip(request))
    return {"id": fid, "title": title, "filename": name, "audience": audience, "in_kb": add_to_kb, "kb_chunks_total": chunks}


@router.get("/files")
def list_files(category: str | None = None, department: str | None = None, user: dict | None = Depends(optional_user)):
    rows = query("SELECT id,title,category,audience,department,filename,size,uploaded_by,in_kb,created_at FROM uploaded_files ORDER BY id DESC")
    rows = [r for r in rows if _can_see(user, r)]
    if category:
        rows = [r for r in rows if r["category"] == category]
    if department:
        rows = [r for r in rows if not r["department"] or r["department"].lower() == department.lower()]
    return rows


@router.get("/files/{fid}/download")
def download_file(fid: int, user: dict | None = Depends(optional_user)):
    f = query_one("SELECT * FROM uploaded_files WHERE id=?", (fid,))
    if not f or not _can_see(user, f):
        raise HTTPException(404, "File not found.")  # same message for hidden files: do not reveal existence
    path = UPLOAD_DIR / f["stored_name"]
    if not path.exists():
        raise HTTPException(404, "File not found.")
    return FileResponse(path, filename=f["filename"])


@router.delete("/files/{fid}")
def delete_file(fid: int, request: Request, actor: dict = Depends(staff)):
    f = query_one("SELECT * FROM uploaded_files WHERE id=?", (fid,))
    if not f:
        raise HTTPException(404, "File not found.")
    if actor["role"] != "admin" and f["uploaded_by"] != actor["id"]:
        raise HTTPException(403, "You can delete only your own files.")
    (UPLOAD_DIR / f["stored_name"]).unlink(missing_ok=True)
    if f["in_kb"]:
        (settings.KB_DIR / f"uploaded_{fid}.md").unlink(missing_ok=True)
        knowledge_agent.reload()
    execute("DELETE FROM uploaded_files WHERE id=?", (fid,))
    audit.log("file_deleted", actor["id"], {"file_id": fid}, _ip(request))
    return {"deleted": fid}
