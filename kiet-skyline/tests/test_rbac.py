import tempfile

import pathlib  # noqa: E402
import shutil  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import manage  # noqa: E402
from app.agents.knowledge import knowledge_agent  # noqa: E402
from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    """Isolated DB, upload dir and KB dir so tests never touch real data."""
    old = (settings.DB_PATH, settings.KB_DIR, manage.UPLOAD_DIR)
    tmp = pathlib.Path(tempfile.mkdtemp())
    kb = tmp / "kb"
    shutil.copytree(pathlib.Path(__file__).parent.parent / "data" / "kb", kb)
    settings.DB_PATH, settings.KB_DIR, manage.UPLOAD_DIR = str(tmp / "rbac.db"), kb, tmp / "uploads"
    try:
        with TestClient(app) as cl:
            yield cl
    finally:
        settings.DB_PATH, settings.KB_DIR, manage.UPLOAD_DIR = old
        knowledge_agent.reload()


def H(c, email):
    t = c.post("/auth/login", json={"email": email, "password": "Demo@123"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}


def sid(c, h, roll):
    return c.get("/manage/students", params={"q": roll}, headers=h).json()[0]["id"]


def csvf(text, name="d.csv"):
    return {"file": (name, text.encode(), "text/csv")}


def test_student_is_read_only(c):
    h = H(c, "student@demo.edu")
    assert c.get("/manage/students", headers=h).status_code == 403
    assert c.patch("/manage/students/1", json={"cgpa": 10}, headers=h).status_code == 403
    assert c.put("/manage/students/1/marks", json={"subject": "DBMS", "exam": "CT-1", "marks": 30, "max_marks": 30}, headers=h).status_code == 403
    assert c.post("/upload/marks", files=csvf("x"), headers=h).status_code == 403
    assert c.post("/manage/faculty", json={"name": "X Y", "email": "x@y.com", "password": "Abcdef12"}, headers=h).status_code == 403


def test_faculty_scope_read_write(c):
    f, a = H(c, "faculty@demo.edu"), H(c, "admin@demo.edu")
    cse = sid(c, a, "KT22CS001")
    me = sid(c, a, "KT22ME001")
    assert c.get(f"/manage/students/{cse}", headers=f).status_code == 200
    assert c.get(f"/manage/students/{me}", headers=f).status_code == 403          # ME not assigned
    assert c.put(f"/manage/students/{cse}/marks", json={"subject": "DBMS", "exam": "CT-9", "marks": 18, "max_marks": 20}, headers=f).status_code == 200
    assert c.put(f"/manage/students/{me}/marks", json={"subject": "DBMS", "exam": "CT-9", "marks": 18, "max_marks": 20}, headers=f).status_code == 403
    assert c.put(f"/manage/students/{cse}/attendance", json={"subject": "DBMS", "attended": 50, "total": 40}, headers=f).status_code == 422
    assert c.patch(f"/manage/students/{cse}", json={"section": "B"}, headers=f).status_code == 200
    assert c.patch(f"/manage/students/{cse}", json={"name": "Hacked"}, headers=f).status_code == 403   # identity is admin-only
    assert c.put(f"/manage/students/{cse}/fees", json={"term": "T", "amount": 1, "paid": 0, "due_date": "2027-01-01"}, headers=f).status_code == 403
    assert c.get("/manage/faculty", headers=f).status_code == 403
    assert c.delete(f"/manage/students/{cse}", headers=f).status_code == 403
    assert "fees" not in c.get(f"/manage/students/{cse}", headers=f).json()


def test_student_sees_updated_marks_and_notification(c):
    s = H(c, "student@demo.edu")
    r = c.post("/chat", json={"message": "show my marks in dbms ct-9"}, headers=s).json()
    assert "18" in r["reply"]
    assert any("CT-9" in n["text"] for n in c.get("/notifications", headers=s).json())


def test_admin_full_control(c):
    a = H(c, "admin@demo.edu")
    r = c.post("/manage/students", json={"roll_no": "kt24cs777", "name": "New Student", "department": "CSE", "year": 1,
                                         "email": "new@demo.edu", "password": "Abcdef12"}, headers=a)
    assert r.status_code == 201 and r.json()["roll_no"] == "KT24CS777"
    assert c.post("/auth/login", json={"email": "new@demo.edu", "password": "Abcdef12"}).status_code == 200
    assert c.post("/manage/students", json={"roll_no": "KT24CS777", "name": "Dup", "department": "CSE", "year": 1}, headers=a).status_code == 409
    nid = r.json()["id"]
    assert c.patch(f"/manage/students/{nid}", json={"name": "Renamed", "year": 2}, headers=a).json()["name"] == "Renamed"
    assert c.put(f"/manage/students/{nid}/fees", json={"term": "Sem 3", "amount": 1000, "paid": 400, "due_date": "2027-02-01"}, headers=a).status_code == 200
    assert c.delete(f"/manage/students/{nid}", headers=a).status_code == 200
    assert c.post("/auth/login", json={"email": "new@demo.edu", "password": "Abcdef12"}).status_code == 401


def test_admin_manages_faculty_and_assignments(c):
    a = H(c, "admin@demo.edu")
    r = c.post("/manage/faculty", json={"name": "Prof Test", "email": "prof@demo.edu", "password": "Abcdef12"}, headers=a)
    assert r.status_code == 201
    fid = r.json()["id"]
    pf = {"Authorization": "Bearer " + c.post("/auth/login", json={"email": "prof@demo.edu", "password": "Abcdef12"}).json()["token"]}
    me = sid(c, a, "KT22ME001")
    assert c.get(f"/manage/students/{me}", headers=pf).status_code == 403          # no assignment -> no access
    c.put(f"/manage/faculty/{fid}/assignments", json=[{"department": "ME", "year": 4, "subject": "Thermodynamics"}], headers=a)
    assert c.get(f"/manage/students/{me}", headers=pf).status_code == 200
    ok = c.put(f"/manage/students/{me}/marks", json={"subject": "Thermodynamics", "exam": "CT-1", "marks": 10, "max_marks": 30}, headers=pf)
    bad = c.put(f"/manage/students/{me}/marks", json={"subject": "Other", "exam": "CT-1", "marks": 10, "max_marks": 30}, headers=pf)
    assert ok.status_code == 200 and bad.status_code == 403
    assert c.delete(f"/manage/faculty/{fid}", headers=a).status_code == 200


def test_bulk_upload_marks_atomic_and_dry_run(c):
    f = H(c, "faculty@demo.edu")
    good = "roll_no,subject,exam,marks,max_marks\nKT22CS001,AI,CT-5,21,25\nKT23CS001,AI,CT-5,19,25\n"
    r = c.post("/upload/marks", files=csvf(good), data={"dry_run": "true"}, headers=f).json()
    assert r["valid_rows"] == 2 and not r["applied"]
    r = c.post("/upload/marks", files=csvf(good), headers=f).json()
    assert r["applied"] and r["students_notified"] == 2
    bad = good + "KT22ME001,AI,CT-5,5,25\nKT22CS001,AI,CT-6,30,25\nNOPE,AI,CT-5,1,2\n"
    r = c.post("/upload/marks", files=csvf(bad), headers=f).json()
    assert not r["applied"] and r["error_count"] == 3
    assert {e["row"] for e in r["errors"]} == {4, 5, 6}
    assert c.post("/upload/marks", files=csvf("a,b\n1,2\n"), headers=f).status_code == 422   # missing columns


def test_bulk_upload_timetable_and_attendance(c):
    a, f = H(c, "admin@demo.edu"), H(c, "faculty@demo.edu")
    tt = "department,year,day,slot,subject,room,faculty\nCSE,4,monday,09:00-10:00,Special Lab,B-1,Dr. R. Mehta\n"
    assert c.post("/upload/timetable", files=csvf(tt), data={"mode": "replace"}, headers=f).json()["applied"]
    s = H(c, "student@demo.edu")
    assert "Special Lab" in c.post("/chat", json={"message": "monday timetable"}, headers=s).json()["reply"]
    me_tt = "department,year,day,slot,subject,room,faculty\nME,4,Monday,09:00-10:00,X,B-1,Y\n"
    assert c.post("/upload/timetable", files=csvf(me_tt), headers=f).json()["error_count"] == 1   # faculty not assigned to ME
    assert c.post("/upload/timetable", files=csvf(me_tt), headers=a).json()["applied"]
    att = "roll_no,subject,attended,total\nKT22CS001,AI,30,40\n"
    assert c.post("/upload/attendance", files=csvf(att), headers=f).json()["applied"]
    assert c.get("/upload/templates/marks", headers=f).text.startswith("roll_no,subject")


def test_files_visibility_and_kb(c):
    a, f, s = H(c, "admin@demo.edu"), H(c, "faculty@demo.edu"), H(c, "student@demo.edu")
    note = ("Hostel night curfew rule: students must be inside the hostel campus by ten thirty at night every day. "
            "Late entry requires written permission from the warden.\n").encode()
    up = lambda h, aud, **k: c.post("/files", files={"file": ("rules.txt", note, "text/plain")},
                                   data={"title": "Hostel Curfew Policy", "audience": aud, **k}, headers=h)
    assert up(s, "public").status_code == 403                                   # students cannot upload
    assert up(f, "public").status_code == 403                                   # faculty cannot publish public
    sf = up(f, "students"); assert sf.status_code == 201
    stf = up(f, "staff").json()["id"]
    pub = up(a, "public", add_to_kb="true").json()
    assert pub["in_kb"] and pub["kb_chunks_total"] > 0
    ids = {x["id"] for x in c.get("/files", headers=s).json()}
    assert sf.json()["id"] in ids and stf not in ids and pub["id"] in ids
    assert {x["id"] for x in c.get("/files").json()} == {pub["id"]}              # guest sees public only
    assert c.get(f"/files/{stf}/download", headers=s).status_code == 404         # hidden file not revealed
    assert c.get(f"/files/{pub['id']}/download").status_code == 200
    r = c.post("/chat", json={"message": "what is the hostel night curfew rule"}).json()
    assert "ten thirty" in r["reply"].lower() or "curfew" in r["reply"].lower()
    assert c.delete(f"/files/{pub['id']}", headers=f).status_code == 403         # faculty cannot delete admin's file
    assert c.delete(f"/files/{pub['id']}", headers=a).status_code == 200
    bad = c.post("/files", files={"file": ("x.exe", b"MZ", "application/octet-stream")}, data={"title": "t"}, headers=a)
    assert bad.status_code == 415
    fake = c.post("/files", files={"file": ("x.pdf", b"not a pdf", "application/pdf")}, data={"title": "t"}, headers=a)
    assert fake.status_code == 422


def test_audit_trail_written(c):
    a = H(c, "admin@demo.edu")
    actions = {x["action"] for x in c.get("/admin/logs?limit=300", headers=a).json()}
    assert {"marks_saved", "student_created", "bulk_upload_marks", "file_uploaded"} <= actions
