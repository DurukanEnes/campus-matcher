import asyncio

from fastapi.testclient import TestClient

from app import main


def test_app_starts_and_stops_the_end_of_day_scheduler(monkeypatch):
    events = []

    async def fake_run_forever():
        events.append("started")
        try:
            await asyncio.sleep(3600)
        finally:
            events.append("stopped")

    monkeypatch.setattr(main.cleanup, "run_forever", fake_run_forever)

    with TestClient(main.app) as client:
        assert client.get("/health").json() == {"status": "ok"}

    assert events == ["started", "stopped"]
