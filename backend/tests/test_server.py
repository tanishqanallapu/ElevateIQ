import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from fastapi.testclient import TestClient

from config import MAX_FLOOR, MIN_FLOOR
from live_controller import LiveController
from server import app, controller


@pytest.fixture(autouse=True)
def reset_global_controller():
    controller.reset(keep_settings=False)
    yield
    controller.reset(keep_settings=False)


def test_health_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["min_floor"] == MIN_FLOOR
        assert data["max_floor"] == MAX_FLOOR
        assert data["floors"] == MAX_FLOOR - MIN_FLOOR + 1
        assert set(["FIXED", "ADAPTIVE", "RULE_BASED", "AI"]).issubset(set(data["modes"]))
        # Never expose API secret
        assert "OPENAI_API_KEY" not in str(data)


def test_scenarios_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/scenarios")
        assert res.status_code == 200
        scenarios = res.json()["scenarios"]
        assert len(scenarios) == 12
        names = {s["name"] for s in scenarios}
        assert "Mixed Directions" in names
        assert "Long Waiting" in names


def test_compare_endpoint_deterministic_modes():
    with TestClient(app) as client:
        res = client.post(
            "/api/compare",
            json={
                "scenario": "Mixed Directions",
                "modes": ["FIXED", "ADAPTIVE", "RULE_BASED"],
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["scenario"] == "Mixed Directions"
        assert len(data["results"]) == 3
        for item in data["results"]:
            assert item["completed"] is True
            assert len(item["route"]) >= 2
            assert len(item["passengers"]) == 5
        assert "ADAPTIVE" in data["improvements_vs_fixed"]
        assert "RULE_BASED" in data["improvements_vs_fixed"]


def test_compare_endpoint_invalid_scenario():
    with TestClient(app) as client:
        res = client.post("/api/compare", json={"scenario": "Nonexistent"})
        assert res.status_code == 404


def test_websocket_call_ack_and_validation():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws:
            initial = ws.receive_json()
            assert initial["type"] == "snapshot"
            assert initial["config"]["floors"] == MAX_FLOOR - MIN_FLOOR + 1

            # Valid passenger call
            ws.send_json({"type": "call", "from": 0, "dir": 1, "source": "test"})
            snap = ws.receive_json()
            assert snap["type"] == "snapshot"
            assert len(snap["pax"]) == 1
            assert snap["pax"][0]["status"] == "waiting"
            # Destination must stay hidden until boarding
            assert snap["pax"][0]["dest"] is None
            assert any(ev["kind"] == "ack" for ev in snap["log"])

            # Invalid call returns structured error without dropping socket
            ws.send_json({"type": "call", "from": MAX_FLOOR, "dir": 1})
            err = ws.receive_json()
            assert err["type"] == "error"

            # Switch mode and reset
            ws.send_json({"type": "set_config", "strat": "ADAPTIVE", "spd": 4})
            snap2 = ws.receive_json()
            assert snap2["config"]["strat"] == "ADAPTIVE"
            assert snap2["config"]["spd"] == 4

            ws.send_json({"type": "reset"})
            snap3 = ws.receive_json()
            assert snap3["pax"] == []
            assert snap3["metrics"]["served"] == 0


def test_live_controller_serves_passenger_end_to_end():
    lc = LiveController(initial_mode="RULE_BASED")
    lc.set_config(dmode="auto")
    lc.create_call(from_floor=2, direction=1, dest=5, source="unit-test")

    for _ in range(400):
        lc.advance(0.1, resolve_inline=True)
        snap = lc.snapshot()
        if snap["metrics"]["served"] == 1:
            break

    snap = lc.snapshot()
    assert snap["metrics"]["served"] == 1
    assert snap["pax"][0]["status"] == "done"
    assert snap["pax"][0]["dest"] == 5
    assert snap["car"]["y"] == 5.0
    assert snap["decision"]["strategy"] != "Idle"


def test_live_controller_default_prompts_for_destination_and_handles_no_show():
    lc = LiveController(initial_mode="RULE_BASED")
    assert lc.snapshot()["config"]["dmode"] == "manual"
    lc.set_config(no_entry_timeout=5.0)
    # P01 calls on floor 0, P02 calls on floor 4 with auto destination
    lc.create_call(from_floor=0, direction=1, source="manual")
    lc.create_call(from_floor=4, direction=-1, dest=1, source="other", auto_dest=True)

    # Advance until P01 boards and holds for cab destination
    for _ in range(20):
        lc.advance(0.1, resolve_inline=True)
        if lc.snapshot()["pax"][0]["status"] == "riding":
            break
    p1 = lc.snapshot()["pax"][0]
    assert p1["status"] == "riding"
    assert p1["dest"] is None
    assert p1["hold_remaining"] is not None and p1["hold_remaining"] <= 5.0

    # Let P01 exceed the 5s no-entry timeout without pressing a floor
    for _ in range(80):
        lc.advance(0.1, resolve_inline=True)
        if lc.snapshot()["metrics"]["no_shows"] == 1:
            break

    mid = lc.snapshot()
    assert mid["metrics"]["no_shows"] == 1
    assert mid["metrics"]["served"] == 0
    assert mid["pax"][0]["status"] == "no_show"
    assert mid["pax"][0]["dest"] is None
    assert any(
        ev["kind"] == "no_show" and "never entered inside" in ev["msg"]
        for ev in mid["log"]
    )

    # Elevator should close doors and continue serving P02
    for _ in range(400):
        lc.advance(0.1, resolve_inline=True)
        if lc.snapshot()["metrics"]["served"] == 1:
            break
    final = lc.snapshot()
    assert final["metrics"]["served"] == 1
    assert final["metrics"]["no_shows"] == 1
    assert final["pax"][1]["status"] == "done"


def test_websocket_manual_no_show_action():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws:
            initial = ws.receive_json()
            assert initial["config"]["dmode"] == "manual"
            ws.send_json({"type": "call", "from": 0, "dir": 1, "source": "manual"})
            ws.receive_json()
            # Advance controller inline to board P01 at floor 0
            controller.advance(0.5, resolve_inline=True)
            ws.send_json({"type": "no_show", "id": "P01"})
            snap = ws.receive_json()
            assert snap["metrics"]["no_shows"] == 1
            assert snap["pax"][0]["status"] == "no_show"
            assert any(ev["kind"] == "no_show" for ev in snap["log"])


def test_live_controller_manual_cab_destination():
    lc = LiveController(initial_mode="FIXED")
    lc.set_config(dmode="manual")
    pax = lc.create_call(from_floor=0, direction=1, source="manual")

    # Advance until passenger boards at floor 0 and awaits cab selection
    for _ in range(30):
        lc.advance(0.1, resolve_inline=True)
        p = lc.snapshot()["pax"][0]
        if p["status"] == "riding":
            break

    assert lc.snapshot()["pax"][0]["status"] == "riding"
    assert lc.snapshot()["pax"][0]["dest"] is None

    # User selects floor 3 inside the cab
    lc.set_dest(pax["id"], 3)

    for _ in range(300):
        lc.advance(0.1, resolve_inline=True)
        if lc.snapshot()["metrics"]["served"] == 1:
            break

    snap = lc.snapshot()
    assert snap["metrics"]["served"] == 1
    assert snap["pax"][0]["dest"] == 3
    assert snap["car"]["y"] == 3.0


def test_live_controller_load_scenario_and_delayed_arrivals():
    lc = LiveController(initial_mode="ADAPTIVE")
    lc.load_scenario("Dynamic Arrivals")
    snap = lc.snapshot()
    assert snap["scenario"] == "Dynamic Arrivals"
    assert len(snap["pax"]) == 2
    assert snap["pending_count"] == 2

    for _ in range(1000):
        lc.advance(0.1, resolve_inline=True)
        if lc.snapshot()["metrics"]["served"] == 4:
            break

    final = lc.snapshot()
    assert final["metrics"]["served"] == 4
    assert final["pending_count"] == 0
    assert final["metrics"]["waiting"] == 0
    assert final["metrics"]["onboard"] == 0


def test_live_controller_batch_delays():
    lc = LiveController(initial_mode="RULE_BASED")
    lc.queue_batch(
        [
            {"from": 0, "dir": 1, "delay": 0},
            {"from": 3, "dir": -1, "delay": 1.0},
        ],
        source="studio",
    )
    assert len(lc.snapshot()["pax"]) == 1
    assert lc.snapshot()["pending_count"] == 1

    lc.advance(1.2, resolve_inline=True)
    assert len(lc.snapshot()["pax"]) == 2
    assert lc.snapshot()["pending_count"] == 0
