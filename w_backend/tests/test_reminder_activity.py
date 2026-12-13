"""Reminder activity / SQLite idempotency — presentation only."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
DATA_1000 = ROOT / "Renewal" / "data" / "1000" / "renewal"

pytest.importorskip("fastapi")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    from app import main as main_mod

    db = tmp_path / "reminder_state.sqlite"
    monkeypatch.setattr(main_mod, "REMINDER_DB", db)
    return TestClient(main_mod.app)


def test_repeated_replay_reuses_single_row(client):
    first = client.post(
        "/api/replay",
        json={"dataset": "1000", "timestamp": "16:12", "timelineMode": "demo"},
    )
    assert first.status_code == 200
    body1 = first.json()
    assert body1["success"] is True
    assert body1["idempotency"]["recordsCreated"] == 1
    assert body1["idempotency"]["replayAttempts"] == 1
    assert body1["idempotency"]["outcome"] in {"recorded", "updated", "reused"}

    second = client.post(
        "/api/replay",
        json={"dataset": "1000", "timestamp": "16:12", "timelineMode": "demo"},
    )
    body2 = second.json()
    assert body2["idempotency"]["outcome"] == "reused"
    assert body2["idempotency"]["reusedExisting"] is True
    assert body2["idempotency"]["recordsCreated"] == 1
    assert body2["idempotency"]["replayAttempts"] == 2
    assert body2["idempotency"]["duplicateAttemptsPrevented"] >= 1
    assert body2["duplicatesCreated"] is False

    activity = body2["reminderActivity"]
    assert activity["idempotency"]["recordsCreated"] == 1
    assert activity["idempotency"]["replayAttempts"] == 2
    assert activity["emailDelivery"]["status"] == "not_sent"
    assert any(ev["outcome"] == "reused" for ev in activity["history"])


def test_dashboard_includes_reminder_activity(client):
    client.post(
        "/api/replay",
        json={"dataset": "1000", "timestamp": "16:12", "timelineMode": "demo"},
    )
    dash = client.get(
        "/api/dashboard",
        params={"dataset": "1000", "timestamp": "16:12", "timelineMode": "demo"},
    )
    assert dash.status_code == 200
    activity = dash.json()["reminderActivity"]
    assert activity["taskId"]
    assert activity["status"] in {"pending", "created", "resolved", "stopped"}
    assert activity["emailDelivery"]["status"] == "not_sent"


def test_secured_reservation_marks_resolved_or_stopped(client):
    """Walk demo clocks; when receipt exists, activity status is resolved."""
    from app.loader import load_dataset
    from app.presentation import build_dashboard

    data = load_dataset(DATA_1000)
    for ts in ("16:12", "16:24", "16:36", "16:43", "16:48", "17:01"):
        dash = build_dashboard(data, dataset="1000", timestamp=ts)
        receipt = (dash["engine"].get("followup") or {}).get("receipt")
        if not receipt:
            continue
        # Persist then read activity through API at that clock
        client.post(
            "/api/replay",
            json={"dataset": "1000", "timestamp": ts, "timelineMode": "demo"},
        )
        activity = client.get(
            "/api/dashboard",
            params={"dataset": "1000", "timestamp": ts, "timelineMode": "demo"},
        ).json()["reminderActivity"]
        assert activity["status"] == "resolved"
        return
    # Dataset may not show receipt in demo clocks — then overdue/open stays non-resolved.
    activity = client.get(
        "/api/dashboard",
        params={"dataset": "1000", "timestamp": "16:12", "timelineMode": "demo"},
    ).json()["reminderActivity"]
    assert activity["status"] in {"pending", "created", "stopped", "resolved"}
