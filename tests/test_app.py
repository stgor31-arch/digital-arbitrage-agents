from fastapi.testclient import TestClient

from app.main import app
from app.services.scheduler import run_daily_scan


def test_health_check() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_daily_scan_stub_runs(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.services.scheduler.send_daily_report",
        lambda deal_matches: None,
    )

    assert run_daily_scan() == "No promising digital arbitrage deals found today."
