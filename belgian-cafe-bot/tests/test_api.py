from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import dashboard_api
from app.main import app

client = TestClient(app)  # "with" istifadə olunmur: lifespan (botlar) işə düşmür


def test_health_is_public():
    assert client.get("/health").json() == {"status": "ok"}


def test_api_requires_key():
    assert client.get("/api/dashboard/biz-1").status_code == 401


def test_api_rejects_wrong_key():
    assert client.get("/api/dashboard/biz-1", headers={"X-API-Key": "wrong"}).status_code == 401


def test_api_disabled_without_configured_key():
    with patch.object(dashboard_api, "settings", SimpleNamespace(api_key="", business_id="biz-1")):
        assert client.get("/api/dashboard/biz-1", headers={"X-API-Key": "x"}).status_code == 503
