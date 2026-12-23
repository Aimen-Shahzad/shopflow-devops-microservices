import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]


def _load_frontend():
    app_path = ROOT / "services" / "frontend-service" / "app.py"
    spec = importlib.util.spec_from_file_location("frontend_service_app", app_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_frontend_home_and_health():
    mod = _load_frontend()
    with TestClient(mod.app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["service"] == "frontend-service"

        page = client.get("/")
        assert page.status_code == 200
        assert "ShopFlow Microservices Platform" in page.text
        assert "Place New Order" in page.text
