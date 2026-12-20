"""Permission and persistence tests run against SQLite or PostgreSQL."""
import os
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.models import Base, SessionToken, User, make_engine, session_factory
from app.security import hash_password, token_digest
from app.rules import SLA_HOURS

PASSWORD = "sample-password-123"
PASSWORD_HASH = hash_password(PASSWORD)


@pytest.fixture
def env(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    engine = make_engine(url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = session_factory(engine)
    with factory() as db:
        db.add_all([User(name=name, email=email, role=role, password_hash=PASSWORD_HASH) for name, email, role in [
            ("Admin", "admin@example.test", "admin"), ("Tech", "tech@example.test", "technician"),
            ("Employee A", "a@example.test", "employee"), ("Employee B", "b@example.test", "employee"),
        ]])
        db.commit()
    with TestClient(create_app(url)) as client:
        yield client, factory
    Base.metadata.drop_all(engine)
    engine.dispose()


def sign_in(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    result = response.json()
    assert "password_hash" not in result["user"]
    return {"Authorization": f"Bearer {result['token']}"}


def ticket(client, headers, **changes):
    data = {"subject": "VPN unavailable", "description": "Connection failed during login.", "category": "network", "priority": "normal"}
    data.update(changes)
    response = client.post("/api/tickets", json=data, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_auth_required_and_bad_password(env):
    client, _ = env
    assert client.get("/api/tickets").status_code == 401
    assert client.post("/api/auth/login", json={"email":"missing@example.test","password":"wrong"}).status_code == 401
    assert client.post("/api/auth/login", json={"email":"admin@example.test","password":"wrong"}).status_code == 401


def test_token_hash_and_logout(env):
    client, factory = env
    header = sign_in(client, "admin@example.test")
    raw = header["Authorization"].split()[1]
    with factory() as db:
        session = db.scalar(select(SessionToken))
        assert session.digest == token_digest(raw)
        assert session.digest != raw
    assert client.get("/api/auth/me", headers=header).json()["role"] == "admin"
    assert client.post("/api/auth/logout", headers=header).status_code == 200
    assert client.get("/api/auth/me", headers=header).status_code == 401


def test_token_expiry(env):
    client, factory = env
    header = sign_in(client, "tech@example.test")
    with factory() as db:
        db.scalar(select(SessionToken)).expires_at = int(time.time()) - 1
        db.commit()
    assert client.get("/api/auth/me", headers=header).status_code == 401


def test_employee_isolation(env):
    client, _ = env
    a, b = sign_in(client, "a@example.test"), sign_in(client, "b@example.test")
    one, two = ticket(client, a), ticket(client, b)
    assert [t["id"] for t in client.get("/api/tickets", headers=a).json()] == [one["id"]]
    assert client.get(f"/api/tickets/{two['id']}", headers=a).status_code == 404
    assert client.post(f"/api/tickets/{two['id']}/comments", headers=a, json={"body":"Not mine"}).status_code == 404
    assert client.patch(f"/api/tickets/{one['id']}", headers=a, json={"status":"resolved"}).status_code == 403
    assert client.get("/api/assets", headers=a).status_code == 403
    assert client.get("/api/audit", headers=a).status_code == 403
    assert client.get("/api/users", headers=a).status_code == 403


def test_sla_and_lifecycle(env):
    client, _ = env
    employee, tech = sign_in(client, "a@example.test"), sign_in(client, "tech@example.test")
    item = ticket(client, employee, priority="urgent")
    assert item["due_at"] - item["created_at"] == SLA_HOURS["urgent"] * 3600
    path = f"/api/tickets/{item['id']}"
    people = client.get("/api/users", headers=tech).json()
    tech_id = next(u["id"] for u in people if u["role"] == "technician")
    employee_id = next(u["id"] for u in people if u["role"] == "employee")
    assert client.patch(path, headers=tech, json={"status":"closed"}).status_code == 409
    assert client.patch(path, headers=tech, json={"assignee_id": employee_id}).status_code == 422
    updated = client.patch(path, headers=tech, json={"status":"in_progress","assignee_id":tech_id,"priority":"high"}).json()
    assert updated["assignee"]["id"] == tech_id
    assert updated["due_at"] - updated["created_at"] == 12 * 3600
    assert client.patch(path, headers=tech, json={"assignee_id":None}).json()["assignee"] is None
    assert client.patch(path, headers=tech, json={"status":"resolved"}).json()["resolved_at"] is not None
    assert client.patch(path, headers=tech, json={"status":"in_progress"}).json()["resolved_at"] is None
    assert client.patch(path, headers=tech, json={"status":"resolved"}).status_code == 200
    assert client.patch(path, headers=tech, json={"status":"closed"}).status_code == 200
    assert client.patch(path, headers=tech, json={"status":"in_progress"}).status_code == 409
    assert client.post(path+"/comments", headers=employee, json={"body":"More info"}).status_code == 409
    assert any(e["action"] == "updated" for e in client.get("/api/audit", headers=tech).json())


def test_comments_and_filters(env):
    client, _ = env
    tech = sign_in(client, "tech@example.test")
    one = ticket(client, tech, subject="VPN 100% failed", priority="high")
    ticket(client, tech, subject="VPN 1000 failed")
    body = client.post(f"/api/tickets/{one['id']}/comments", headers=tech, json={"body":"Collected error message."}).json()
    assert body["comments"][0]["author"]["name"] == "Tech"
    assert len(client.get("/api/tickets", headers=tech, params={"q":"100%"}).json()) == 1
    assert len(client.get("/api/tickets", headers=tech, params={"priority":"high"}).json()) == 1
    assert client.post("/api/tickets", headers=tech, json={"subject":" ", "description":"invalid"}).status_code == 422


def test_asset_inventory(env):
    client, _ = env
    tech, employee = sign_in(client, "tech@example.test"), sign_in(client, "a@example.test")
    data = {"tag":"lt-001", "name":"Workstation", "type":"laptop","location":"Office","status":"available"}
    new = client.post("/api/assets", headers=tech, json=data)
    assert new.status_code == 201 and new.json()["tag"] == "LT-001"
    assert client.post("/api/assets", headers=tech, json=data).status_code == 409
    aid = new.json()["id"]
    assert client.patch(f"/api/assets/{aid}", headers=tech, json={"status":"maintenance"}).json()["status"] == "maintenance"
    assert client.patch(f"/api/assets/{aid}", headers=tech, json={"status":None}).status_code == 422
    assert client.post("/api/tickets", headers=employee, json={"subject":"Laptop issue", "description":"Laptop not working", "asset_id":aid}).status_code == 403
    assert ticket(client, tech, asset_id=aid)["asset_id"] == aid


def test_admin_user_creation_and_knowledge(env):
    client, _ = env
    admin, tech, employee = (sign_in(client, x) for x in ["admin@example.test", "tech@example.test", "a@example.test"])
    data = {"name":"New Employee","email":"New@example.test","role":"employee","password":"sample-password-123"}
    assert client.post("/api/users", headers=tech, json=data).status_code == 403
    result = client.post("/api/users", headers=admin, json=data)
    assert result.status_code == 201 and result.json()["email"] == "new@example.test" and "password_hash" not in result.json()
    assert client.post("/api/users", headers=admin, json=data).status_code == 409
    assert sign_in(client, "new@example.test")
    article = {"title":"Reset a test application","category":"software","body":"Restart the application and record the error."}
    assert client.post("/api/articles", headers=employee, json=article).status_code == 403
    assert client.post("/api/articles", headers=tech, json=article).status_code == 201
    assert client.get("/api/articles", headers=employee).json()[0]["title"] == article["title"]
