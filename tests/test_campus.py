import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def c(tmp_path_factory):
    from app.config import settings
    settings.DB_PATH = str(tmp_path_factory.mktemp("d") / "t.db")
    from app.main import app
    with TestClient(app) as cl:
        yield cl


def login(c, email, pw):
    r = c.post("/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def ask(c, q, h=None):
    return c.post("/chat", json={"message": q}, headers=h or {}).json()


def test_public_reads(c):
    assert len(c.get("/buildings").json()["buildings"]) == 16
    assert c.get("/events").json()["events"]
    assert c.get("/calendar").json()["items"]
    assert len(c.get("/personas").json()["personas"]) == 9


def test_chat_events_calendar_campus_library(c):
    r = ask(c, "upcoming events")
    assert r["intent"] == "events_info" and r["persona"] == "EVENTRA" and r["ui"]["tower"] == "Events Hall"
    r = ask(c, "academic calendar")
    assert r["intent"] == "calendar_info" and r["persona"] == "ACADEMIX"
    r = ask(c, "where is the cafeteria")
    assert r["intent"] == "campus_info" and r["persona"] == "CAMPUSIA" and "placeholder" in r["reply"].lower()
    r = ask(c, "library timings")
    assert r["persona"] == "LIBRIA"
    r = ask(c, "hostel rules")
    assert r["intent"] == "knowledge"


def test_hostel_still_knowledge_and_faculty_gated(c):
    assert ask(c, "show my assigned classes")["intent"] != "faculty_info" or "log in" in ask(c, "show my assigned classes")["reply"].lower()


def test_admin_crud_and_prompts(c):
    adm = login(c, "admin@demo.edu", "Demo@123")
    r = c.post("/manage/events", json={"title": "Test Fest", "date": "2099-01-01", "category": "cultural"}, headers=adm)
    assert r.status_code == 201
    eid = r.json()["id"]
    assert any(e["id"] == eid for e in c.get("/events").json()["events"])
    c.delete(f"/manage/events/{eid}", headers=adm)
    # prompts
    assert len(c.get("/admin/agents", headers=adm).json()) == 9
    v = c.put("/admin/agents/ADMIRA/prompt", json={"prompt": "You are ADMIRA. Answer only from context about admissions."}, headers=adm).json()["version"]
    assert v == 2
    assert c.post("/admin/agents/ADMIRA/rollback/1", headers=adm).json()["active_version"] == 1
    assert c.put("/admin/agents/NOPE/prompt", json={"prompt": "x" * 30}, headers=adm).status_code == 404


def test_permissions(c):
    st = login(c, "student@demo.edu", "Demo@123")
    assert c.post("/manage/events", json={"title": "X", "date": "2099-01-01"}, headers=st).status_code == 403
    assert c.get("/admin/agents", headers=st).status_code == 403
    ev = c.get("/events").json()["events"][0]
    assert c.post(f"/events/{ev['id']}/register", headers=st).status_code == 201
    assert c.post(f"/events/{ev['id']}/register", headers=st).status_code == 409
    assert c.delete(f"/events/{ev['id']}/register", headers=st).status_code == 200
    assert c.post(f"/events/{ev['id']}/register").status_code in (401, 403)


def test_rate_limit(c):
    codes = [c.post("/auth/login", json={"email": "a@b.c", "password": "x"}).status_code for _ in range(12)]
    assert 429 in codes
