"""Integration tests for real-time HTTP and dashboard WebSocket adapters."""

from evacuation_router.main import create_app
from evacuation_router.settings import Settings
from fastapi.testclient import TestClient


def telemetry(sequence: int = 1, temperature: float = 25.0) -> dict[str, object]:
    """Return a JSON telemetry payload accepted by strict transport validation."""

    return {
        "node_id": "room-a",
        "sequence_number": sequence,
        "device_uptime_ms": 1000,
        "observed_at": "2026-07-26T00:00:00+00:00",
        "temperature_c": temperature,
        "smoke_ppm": 5.0,
        "flame_intensity": 0.0,
        "occupancy": 10,
        "sensor_health": "HEALTHY",
        "communication_health": "ONLINE",
    }


def test_state_telemetry_route_reset_and_existing_apis() -> None:
    app = create_app(Settings(enable_background_freshness_refresh=False))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/api/facility").status_code == 200
        assert (
            client.post("/api/routes/evaluate", json={"origin": "room-a"}).status_code
            == 200
        )

        initial = client.get("/api/state")
        assert initial.status_code == 200
        accepted = client.post("/api/telemetry", json=telemetry())
        assert accepted.status_code == 200
        assert accepted.json()["accepted"] is True
        assert client.get("/api/routes/room-a").status_code == 200

        duplicate = client.post("/api/telemetry", json=telemetry())
        assert duplicate.status_code == 422
        assert duplicate.json()["detail"]["code"] == "duplicate_sequence"
        assert client.get("/api/routes/not-a-node").status_code == 404

        reset = client.post("/api/reset")
        assert reset.status_code == 200
        assert reset.json()["snapshot_version"] == 1


def test_rejected_packet_does_not_prevent_corrected_retransmission() -> None:
    app = create_app(Settings(enable_background_freshness_refresh=False))
    with TestClient(app) as client:
        invalid = client.post("/api/telemetry", json=telemetry(10, 999.0))
        assert invalid.status_code == 422
        accepted = client.post("/api/telemetry", json=telemetry(10, 25.0))
        assert accepted.status_code == 200
        assert accepted.json()["accepted_sequence"] == 10


def test_dashboard_receives_initial_and_updated_snapshot() -> None:
    app = create_app(Settings(enable_background_freshness_refresh=False))
    with TestClient(app) as client, client.websocket_connect("/ws/dashboard") as socket:
        initial = socket.receive_json()
        assert initial["snapshot_version"] == 1
        assert client.post("/api/telemetry", json=telemetry()).status_code == 200
        updated = socket.receive_json()
        assert updated["snapshot_version"] == 2
        assert (
            next(
                node for node in updated["node_states"] if node["node_id"] == "room-a"
            )["telemetry_state"]["last_accepted_sequence_number"]
            == 1
        )


def test_reset_can_be_disabled_and_declared_body_size_is_bounded() -> None:
    app = create_app(
        Settings(
            enable_background_freshness_refresh=False,
            enable_reset_endpoint=False,
            maximum_request_body_bytes=32,
        )
    )
    with TestClient(app) as client:
        reset = client.post("/api/reset")
        assert reset.status_code == 403
        assert reset.json()["detail"]["code"] == "reset_disabled"

        oversized = client.post(
            "/api/telemetry",
            content=b"x" * 33,
            headers={"content-type": "application/json"},
        )
        assert oversized.status_code == 413
