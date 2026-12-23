import importlib.util
import os
from pathlib import Path
from unittest.mock import patch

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
def order_module_and_client(tmp_path):
    mod = _load_service("order-service", str(tmp_path / "orders.db"))
    with TestClient(mod.app) as client:
        yield mod, client


def test_order_health_and_version(order_module_and_client):
    _mod, client = order_module_and_client
    assert client.get("/health").status_code == 200
    v = client.get("/version")
    assert v.status_code == 200
    assert v.json()["service"] == "order-service"


def test_create_order_and_update_status(order_module_and_client):
    mod, client = order_module_and_client
    fake_user = {"id": 1, "name": "Aimen Shahzad", "email": "aimen@shopflow.edu", "role": "admin"}
    fake_product = {"id": 2, "name": "Mechanical DevOps Keyboard", "price": 129.50, "stock": 50}

    with (
        patch.object(mod, "fetch_user", return_value=fake_user),
        patch.object(mod, "fetch_product", return_value=fake_product),
        patch.object(mod, "reserve_product_stock", return_value=None),
    ):
        resp = client.post("/orders", json={"user_id": 1, "product_id": 2, "quantity": 2})
        assert resp.status_code == 201
        order = resp.json()
        assert order["total_price"] == 259.0
        assert order["status"] == "CONFIRMED"

    list_resp = client.get("/orders")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    patch_resp = client.patch(f"/orders/{order['id']}/status", json={"status": "SHIPPED"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "SHIPPED"


def test_order_insufficient_stock_and_validation(order_module_and_client):
    mod, client = order_module_and_client
    fake_user = {"id": 1, "name": "Aimen Shahzad", "email": "aimen@shopflow.edu", "role": "admin"}
    low_stock_product = {"id": 3, "name": "Rare Item", "price": 50.0, "stock": 1}

    with (
        patch.object(mod, "fetch_user", return_value=fake_user),
        patch.object(mod, "fetch_product", return_value=low_stock_product),
    ):
        resp = client.post("/orders", json={"user_id": 1, "product_id": 3, "quantity": 5})
        assert resp.status_code == 400

    invalid_qty = client.post("/orders", json={"user_id": 1, "product_id": 3, "quantity": 0})
    assert invalid_qty.status_code == 422

    assert client.get("/orders/999999").status_code == 404
