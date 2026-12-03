"""End-to-end API tests against an in-memory SQLite database.

They are skipped automatically when FastAPI, SQLAlchemy or httpx are not installed.
"""
from datetime import date, timedelta

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("sqlalchemy")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.ai import NotConfigured  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.routers.ai import get_tips_generator  # noqa: E402


class FakeTips:
    def __init__(self):
        self.seen = None

    def tips(self, job_description, resume):
        self.seen = (job_description, resume)
        return "- add Docker\n- mention FastAPI"


class UnconfiguredTips:
    def tips(self, job_description, resume):
        raise NotConfigured("GEMINI_API_KEY is not set on the server.")


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def signup(client, email="a@example.com", password="password123", name="Asha"):
    r = client.post("/auth/register", json={"name": name, "email": email, "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def add(client, headers, company="Acme", role="Dev", **extra):
    r = client.post("/applications", json={"company": company, "role": role, **extra}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def board(client, headers):
    rows = client.get("/applications", headers=headers).json()
    columns = {}
    for row in rows:
        columns.setdefault(row["status"], []).append(row["company"])
    return columns


# ---------- auth ----------

def test_register_login_me(client):
    headers = signup(client)
    assert client.get("/auth/me", headers=headers).json()["email"] == "a@example.com"
    r = client.post("/auth/login", json={"email": "A@Example.com", "password": "password123"})
    assert r.status_code == 200 and r.json()["user"]["name"] == "Asha"


def test_duplicate_email_and_bad_credentials(client):
    signup(client)
    dup = client.post("/auth/register", json={"name": "X", "email": "a@example.com", "password": "password123"})
    assert dup.status_code == 409
    assert client.post("/auth/login", json={"email": "a@example.com", "password": "nope"}).status_code == 401
    assert client.post("/auth/login", json={"email": "who@example.com", "password": "nope"}).status_code == 401


def test_register_validation(client):
    bad = {"name": "X", "email": "not-an-email", "password": "password123"}
    assert client.post("/auth/register", json=bad).status_code == 422
    short = {"name": "X", "email": "b@example.com", "password": "short"}
    assert client.post("/auth/register", json=short).status_code == 422


def test_endpoints_require_login(client):
    assert client.get("/applications").status_code == 401
    assert client.get("/stats").status_code == 401
    bad = {"Authorization": "Bearer garbage"}
    assert client.get("/applications", headers=bad).status_code == 401


# ---------- applications ----------

def test_create_and_validation(client):
    h = signup(client)
    a = add(client, h, "Deloitte", "Analyst", status="applied", job_url="https://example.com/job")
    assert a["status"] == "applied" and a["applied_date"] == date.today().isoformat()
    for bad in [
        {"company": "X", "role": "Y", "status": "hired"},
        {"company": "X", "role": "Y", "job_url": "javascript:alert(1)"},
        {"company": "", "role": "Y"},
    ]:
        assert client.post("/applications", json=bad, headers=h).status_code == 422


def test_users_cannot_see_or_change_each_others_data(client):
    h1, h2 = signup(client, "a@example.com"), signup(client, "b@example.com")
    app_id = add(client, h1)["id"]
    assert client.get("/applications", headers=h2).json() == []
    assert client.get(f"/applications/{app_id}", headers=h2).status_code == 404
    assert client.patch(f"/applications/{app_id}", json={"notes": "x"}, headers=h2).status_code == 404
    assert client.delete(f"/applications/{app_id}", headers=h2).status_code == 404
    move = client.post(f"/applications/{app_id}/move", json={"status": "offer", "position": 0}, headers=h2)
    assert move.status_code == 404


def test_update_and_required_fields_cannot_be_cleared(client):
    h = signup(client)
    app_id = add(client, h)["id"]
    r = client.patch(f"/applications/{app_id}", json={"notes": "called HR", "company": "NewCo"}, headers=h)
    assert r.json()["notes"] == "called HR" and r.json()["company"] == "NewCo"
    assert client.patch(f"/applications/{app_id}", json={"company": None}, headers=h).status_code == 422


def test_move_within_and_across_columns(client):
    h = signup(client)
    ids = {n: add(client, h, n)["id"] for n in ["A", "B", "C"]}
    assert board(client, h)["wishlist"] == ["A", "B", "C"]

    client.post(f"/applications/{ids['C']}/move", json={"status": "wishlist", "position": 0}, headers=h)
    assert board(client, h)["wishlist"] == ["C", "A", "B"]

    r = client.post(f"/applications/{ids['A']}/move", json={"status": "applied", "position": 0}, headers=h)
    assert r.json()["applied_date"] == date.today().isoformat()
    cols = board(client, h)
    assert cols["wishlist"] == ["C", "B"] and cols["applied"] == ["A"]

    rows = {x["company"]: x["position"] for x in client.get("/applications", headers=h).json()}
    assert rows == {"C": 0, "B": 1, "A": 0}  # positions are renumbered with no gaps

    events = client.get(f"/applications/{ids['A']}", headers=h).json()["events"]
    assert [(e["from_status"], e["to_status"]) for e in events] == [(None, "wishlist"), ("wishlist", "applied")]


def test_delete_closes_the_gap(client):
    h = signup(client)
    ids = [add(client, h, n)["id"] for n in ["A", "B", "C"]]
    assert client.delete(f"/applications/{ids[0]}", headers=h).status_code == 204
    rows = {x["company"]: x["position"] for x in client.get("/applications", headers=h).json()}
    assert rows == {"B": 0, "C": 1}


# ---------- stats and reminders ----------

def test_stats_reflect_moves(client):
    h = signup(client)
    a, b = add(client, h, "A")["id"], add(client, h, "B")["id"]
    client.post(f"/applications/{a}/move", json={"status": "applied", "position": 0}, headers=h)
    client.post(f"/applications/{a}/move", json={"status": "interview", "position": 0}, headers=h)
    client.post(f"/applications/{a}/move", json={"status": "rejected", "position": 0}, headers=h)
    client.post(f"/applications/{b}/move", json={"status": "applied", "position": 0}, headers=h)
    s = client.get("/stats", headers=h).json()
    assert s["total"] == 2
    assert s["funnel"] == {"applied": 2, "interview": 1, "offer": 0}
    assert s["interview_rate"] == 50.0
    assert s["weekly_applications"][-1]["count"] == 2


def test_reminders(client):
    h = signup(client)
    today = date.today()
    add(client, h, "Late", reminder_date=(today - timedelta(days=2)).isoformat())
    add(client, h, "Soon", reminder_date=(today + timedelta(days=3)).isoformat())
    add(client, h, "Far", reminder_date=(today + timedelta(days=60)).isoformat())
    add(client, h, "NoReminder")
    r = client.get("/reminders", headers=h).json()
    assert [(x["company"], x["reminder_state"]) for x in r] == [("Late", "overdue"), ("Soon", "upcoming")]


# ---------- AI tips ----------

def test_resume_tips_uses_the_job_description(client):
    h = signup(client)
    fake = FakeTips()
    app.dependency_overrides[get_tips_generator] = lambda: fake
    app_id = add(client, h, job_description="We need Python, FastAPI and Docker experience.")["id"]
    r = client.post("/ai/resume-tips", json={"application_id": app_id, "resume_text": "x" * 80}, headers=h)
    assert r.status_code == 200 and "Docker" in r.json()["tips"]
    assert fake.seen[0].startswith("We need Python")


def test_resume_tips_errors(client):
    h = signup(client)
    app.dependency_overrides[get_tips_generator] = lambda: FakeTips()
    no_jd = add(client, h)["id"]
    body = {"application_id": no_jd, "resume_text": "x" * 80}
    assert client.post("/ai/resume-tips", json=body, headers=h).status_code == 422
    assert client.post("/ai/resume-tips", json={**body, "application_id": 9999}, headers=h).status_code == 404

    app.dependency_overrides[get_tips_generator] = lambda: UnconfiguredTips()
    with_jd = add(client, h, job_description="Python role")["id"]
    r = client.post("/ai/resume-tips", json={**body, "application_id": with_jd}, headers=h)
    assert r.status_code == 503
