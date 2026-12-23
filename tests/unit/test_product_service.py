import importlib.util
import os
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
def product_client(tmp_path):
    mod = _load_service("product-service", str(tmp_path / "products.db"))
    with TestClient(mod.app) as client:
        yield client


def test_product_health_and_seeded_catalog(product_client):
    assert product_client.get("/health").status_code == 200
    resp = product_client.get("/products")
    assert resp.status_code == 200
    products = resp.json()
    assert len(products) >= 5


def test_product_create_filter_and_stock_update(product_client):
    create_resp = product_client.post(
        "/products",
        json={"name": "Docker CLI Guide", "category": "Books", "price": 34.5, "stock": 10},
    )
    assert create_resp.status_code == 201
    prod_id = create_resp.json()["id"]

    filter_resp = product_client.get("/products", params={"category": "Books"})
    assert filter_resp.status_code == 200
    assert any(p["id"] == prod_id for p in filter_resp.json())

    dec_resp = product_client.patch(f"/products/{prod_id}/stock", json={"delta": -4})
    assert dec_resp.status_code == 200
    assert dec_resp.json()["stock"] == 6

    over_resp = product_client.patch(f"/products/{prod_id}/stock", json={"delta": -100})
    assert over_resp.status_code == 400


def test_product_recommendations_and_validation(product_client):
    rec = product_client.get("/products/recommendations", params={"intensity": 200})
    assert rec.status_code == 200
    assert rec.json()["count"] >= 5

    bad_price = product_client.post(
        "/products",
        json={"name": "Free Invalid", "category": "Test", "price": -5.0, "stock": 10},
    )
    assert bad_price.status_code == 422

    assert product_client.get("/products/999999").status_code == 404
