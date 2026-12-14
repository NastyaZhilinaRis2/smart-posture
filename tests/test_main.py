import sys
import os
import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from main import app
from app.services import compute_posture_seconds

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Posture server is running"}


def test_measure_ok():
    response = client.post("/measure", json={"distance": 40})
    assert response.status_code == 200
    assert response.json()["current"] == "ok"


def test_measure_warning():
    response = client.post("/measure", json={"distance": 10})
    assert response.status_code == 200
    assert response.json()["current"] == "warning"


def test_status():
    response = client.get("/status")
    assert response.status_code == 200
    data = response.json()
    assert "distance" in data
    assert "status" in data


def test_settings():
    response = client.get("/settings")
    assert response.status_code == 200
    data = response.json()
    assert "threshold" in data
    assert "duration" in data
    assert "calibrated" in data


def test_update_settings():
    client.post("/settings", json={"threshold": 15})
    response = client.get("/settings")
    assert response.json()["threshold"] == 15


def test_calibrate():
    client.post("/measure", json={"distance": 50})
    response = client.post("/calibrate")
    assert response.status_code == 200
    assert response.json()["distance"] == 50


def test_stats():
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["total_samples"] == 0
    assert data["good_minutes"] == 0
    assert data["bad_minutes"] == 0


def test_stats_counts_samples():
    client.post("/measure", json={"distance": 40})
    client.post("/measure", json={"distance": 41})
    data = client.get("/stats").json()
    assert data["total_samples"] == 2
    assert data["bad_seconds"] == 0


def test_compute_posture_seconds():
    t0 = datetime(2026, 12, 1, 12, 0, 0)

    def row(seconds, status):
        return SimpleNamespace(timestamp=t0 + timedelta(seconds=seconds), status=status)

    rows = [
        row(0, "ok"),  # 2 с до следующего замера
        row(2, "warning"),  # 3 с, warning считается хорошей осанкой
        row(5, "bad"),  # 2 с
        row(7, "bad"),  # 60 с до следующего, но засчитывается не больше 10 с
        row(67, "ok"),  # последний замер: 5 с до now
    ]
    result = compute_posture_seconds(rows, now=t0 + timedelta(seconds=72))
    assert result == {"good_seconds": 10, "bad_seconds": 12}


@patch("app.services.send_push_notification_stub")
def test_push_notification_stub_called(mock_send_push):
    client.post("/measure", json={"distance": 40})
    client.post("/calibrate")

    client.post("/settings", json={"threshold": 10, "duration": 1})

    client.post("/measure", json={"distance": 10})

    time.sleep(1.1)

    response = client.post("/measure", json={"distance": 10})
    assert response.status_code == 200
    assert response.json()["current"] == "bad"

    mock_send_push.assert_called_once_with("Плохая осанка! Пора выпрямиться.")


def test_alerts_empty():
    response = client.get("/alerts")
    assert response.status_code == 200
    assert response.json() == {"count": 0, "alerts": []}


@patch("app.services.send_push_notification_stub")
def test_alert_saved_once_per_bad_period(mock_send_push):
    client.post("/measure", json={"distance": 40})
    client.post("/calibrate")
    client.post("/settings", json={"threshold": 10, "duration": 1})

    client.post("/measure", json={"distance": 10})
    time.sleep(1.1)
    client.post("/measure", json={"distance": 10})
    client.post("/measure", json={"distance": 10})

    data = client.get("/alerts").json()
    assert data["count"] == 1
    alert = data["alerts"][0]
    assert alert["distance"] == 10
    assert alert["bad_seconds"] >= 1
    assert alert["message"] == "Плохая осанка! Пора выпрямиться."


def test_alerts_limit_validation():
    response = client.get("/alerts", params={"limit": 0})
    assert response.status_code == 422


def test_measure_validation():
    assert client.post("/measure", json={"distance": -1}).status_code == 422
    assert client.post("/measure", json={"distance": 501}).status_code == 422
    assert client.post("/measure", json={}).status_code == 422
    assert client.post("/measure", json={"distance": "abc"}).status_code == 422


def test_settings_validation():
    assert client.post("/settings", json={"threshold": -5}).status_code == 422
    assert client.post("/settings", json={"duration": 0}).status_code == 422
    assert client.post("/settings", json={"duration": 3601}).status_code == 422


def test_update_duration_keeps_threshold():
    client.post("/settings", json={"threshold": 15})
    response = client.post("/settings", json={"duration": 60})
    assert response.status_code == 200
    data = response.json()
    assert data["duration"] == 60
    assert data["threshold"] == 15


def test_status_after_measure():
    client.post("/measure", json={"distance": 10})
    data = client.get("/status").json()
    assert data["distance"] == 10
    assert data["status"] == "warning"
    assert data["bad_since"] is not None
    assert data["last_update"] is not None


def test_posture_recovers_to_ok():
    client.post("/measure", json={"distance": 10})
    response = client.post("/measure", json={"distance": 40})
    assert response.json()["current"] == "ok"
    assert client.get("/status").json()["bad_since"] is None


def test_measurements_saved_in_stats():
    for distance in (40, 10, 40):
        client.post("/measure", json={"distance": distance})
    assert client.get("/stats").json()["total_samples"] == 3
