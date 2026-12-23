import importlib.util
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


def _load_service(service_name: str, db_path: str):
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    app_path = ROOT / "services" / service_name / "app.py"
    spec = importlib.util.spec_from_file_location(f"{service_name.replace('-', '_')}_app", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def user_client(tmp_path):
    mod = _load_service("user-service", str(tmp_path / "users.db"))
    with TestClient(mod.app) as client:
        yield client


def test_user_health_and_metrics(user_client):
    resp = user_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"
    assert resp.json()["service"] == "user-service"

    metrics = user_client.get("/metrics")
    assert metrics.status_code == 200
    assert "http_requests_total" in metrics.text


def test_list_seeded_users(user_client):
    resp = user_client.get("/users")
    assert resp.status_code == 200
    users = resp.json()
    assert len(users) >= 3
    assert any(u["email"] == "aimen@shopflow.edu" for u in users)


def test_create_get_delete_user(user_client):
    create_resp = user_client.post(
        "/users",
        json={"name": "Bilal Ahmed", "email": "bilal@shopflow.edu", "role": "customer"},
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "Bilal Ahmed"

    get_resp = user_client.get(f"/users/{created['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["email"] == "bilal@shopflow.edu"

    del_resp = user_client.delete(f"/users/{created['id']}")
    assert del_resp.status_code == 204

    missing_resp = user_client.get(f"/users/{created['id']}")
    assert missing_resp.status_code == 404


def test_user_duplicate_email_and_invalid_input(user_client):
    dup_resp = user_client.post(
        "/users",
        json={"name": "Duplicate", "email": "aimen@shopflow.edu", "role": "customer"},
    )
    assert dup_resp.status_code == 409

    bad_email = user_client.post(
        "/users",
        json={"name": "Invalid Email", "email": "not-an-email", "role": "customer"},
    )
    assert bad_email.status_code == 422

    bad_role = user_client.post(
        "/users",
        json={"name": "Bad Role", "email": "new@shopflow.edu", "role": "superroot"},
    )
    assert bad_role.status_code == 422
