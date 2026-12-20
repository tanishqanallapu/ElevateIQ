"""FastAPI + WebSocket server unifying IntelligentElevator and Lift Control Room."""

from __future__ import annotations

import asyncio
import json
import os
import time

# Prevent OpenBLAS from failing to allocate large multi-threaded buffers on low-memory Windows machines.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

load_dotenv()

from config import (
    DOOR_TIME,
    MAX_FLOOR,
    MAX_WAIT_TIME,
    MIN_FLOOR,
    MODEL_NAME,
    TRAVEL_TIME_PER_FLOOR,
    WEIGHT_PROFILES,
)
from live_controller import (
    VALID_MODES,
    LiveController,
    compute_backend_decision,
)
from metrics import calculate_improvement, calculate_metrics, passenger_details
from models import Direction, ElevatorState, PassengerRequest
from scenarios import get_scenarios
from simulator import simulate

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"


class ConnectionManager:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def broadcast(self, message: dict[str, Any]) -> None:
        if not self.clients:
            return
        payload = json.dumps(message)
        stale: list[WebSocket] = []
        for ws in list(self.clients):
            try:
                await ws.send_text(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.clients.discard(ws)


controller = LiveController(initial_mode="RULE_BASED")
manager = ConnectionManager()


async def _run_decision_worker(epoch: int, state: ElevatorState, mode: str) -> None:
    try:
        result = await asyncio.to_thread(compute_backend_decision, state, mode)
        controller.apply_decision(epoch, result)
    except Exception as exc:
        controller.clear_decision_wait(epoch, exc)
    await manager.broadcast(controller.snapshot())


async def _simulation_loop() -> None:
    last = time.monotonic()
    last_broadcast = 0.0
    decision_task: asyncio.Task[None] | None = None

    while True:
        await asyncio.sleep(0.05)
        now = time.monotonic()
        dt = min(0.1, max(0.0, now - last))
        last = now

        controller.advance(dt, resolve_inline=False)

        # Dispatch pending scheduler decision asynchronously so AI calls never block ticks.
        if decision_task is None or decision_task.done():
            pending = controller.prepare_decision()
            if pending is not None:
                epoch, state, mode = pending
                decision_task = asyncio.create_task(
                    _run_decision_worker(epoch, state, mode)
                )

        # Broadcast immediately on events, or ~10 Hz while active.
        is_dirty = controller.consume_dirty()
        is_active = (
            controller.car["state"] != "idle"
            or bool(controller.pending)
            or controller.traffic is not None
        )
        should_send = is_dirty or (is_active and (now - last_broadcast) >= 0.09)
        if should_send and manager.clients:
            last_broadcast = now
            await manager.broadcast(controller.snapshot())


@asynccontextmanager
async def lifespan(_: FastAPI):
    task = asyncio.create_task(_simulation_loop())
    try:
        yield
    finally:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title="IntelligentElevator Control Room API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- REST schemas ----------

class CustomRequestInput(BaseModel):
    request_id: str | None = None
    source: int = Field(ge=MIN_FLOOR, le=MAX_FLOOR)
    destination: int = Field(ge=MIN_FLOOR, le=MAX_FLOOR)
    arrival_time: float = Field(default=0.0, ge=0.0)


class ComparePayload(BaseModel):
    scenario: str | None = None
    initial_floor: int = Field(default=MIN_FLOOR, ge=MIN_FLOOR, le=MAX_FLOOR)
    initial_direction: str = "IDLE"
    initial_time: float = Field(default=0.0, ge=0.0)
    requests: list[CustomRequestInput] | None = None
    modes: list[str] | None = None


def _clean_json(value: Any) -> Any:
    """Replace NaN/Inf floats (from pandas) with None for valid JSON."""
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            return None
        return value
    if isinstance(value, dict):
        return {k: _clean_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean_json(v) for v in value]
    return value


def _serialize_scenario(name: str, state: ElevatorState) -> dict[str, Any]:
    return {
        "name": name,
        "current_floor": state.current_floor,
        "direction": state.direction.value,
        "current_time": state.current_time,
        "passenger_count": len(state.requests),
        "requests": [
            {
                "request_id": r.request_id,
                "source": r.source,
                "destination": r.destination,
                "arrival_time": r.arrival_time,
            }
            for r in state.requests
        ],
    }


def _run_compare_sync(payload: ComparePayload) -> dict[str, Any]:
    scenarios = get_scenarios()
    if payload.scenario:
        if payload.scenario not in scenarios:
            raise HTTPException(status_code=404, detail=f"Unknown scenario: {payload.scenario}")
        initial_state = scenarios[payload.scenario]
        label = payload.scenario
    elif payload.requests is not None:
        try:
            direction = Direction(payload.initial_direction.upper())
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid initial_direction")
        reqs = [
            PassengerRequest(
                request_id=r.request_id or f"P{i + 1}",
                source=r.source,
                destination=r.destination,
                arrival_time=r.arrival_time,
            )
            for i, r in enumerate(payload.requests)
        ]
        initial_state = ElevatorState(
            current_floor=payload.initial_floor,
            direction=direction,
            current_time=payload.initial_time,
            requests=reqs,
        )
        label = "Custom Scenario"
    else:
        default_name = "Mixed Directions"
        initial_state = scenarios[default_name]
        label = default_name

    modes = payload.modes or list(VALID_MODES)
    for m in modes:
        if m not in VALID_MODES:
            raise HTTPException(status_code=400, detail=f"Invalid mode: {m}")

    results_out: list[dict[str, Any]] = []
    metrics_by_mode: dict[str, dict[str, Any]] = {}

    for mode in modes:
        started = time.perf_counter()
        sim_result = simulate(initial_state, mode=mode)
        elapsed = round(time.perf_counter() - started, 4)
        m = calculate_metrics(sim_result)
        m["execution_time"] = elapsed
        m["dynamic_interruptions"] = sum(
            1 for ev in sim_result["history"] if ev.get("replanned", False)
        )
        m["route"] = sim_result["route"]
        m["completed"] = sim_result["completed"]
        metrics_by_mode[mode] = m

        pax_rows = passenger_details(sim_result).to_dict(orient="records")
        results_out.append(
            _clean_json(
                {
                    "mode": mode,
                    "metrics": m,
                    "route": sim_result["route"],
                    "completed": sim_result["completed"],
                    "passengers": pax_rows,
                }
            )
        )

    improvements: dict[str, dict[str, Any]] = {}
    if "FIXED" in metrics_by_mode:
        baseline = metrics_by_mode["FIXED"]
        for mode in modes:
            if mode == "FIXED":
                continue
            improvements[mode] = calculate_improvement(baseline, metrics_by_mode[mode])

    return _clean_json(
        {
            "scenario": label,
            "initial_state": _serialize_scenario(label, initial_state),
            "results": results_out,
            "improvements_vs_fixed": improvements,
        }
    )


# ---------- REST endpoints ----------

@app.get("/api/health")
def api_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "min_floor": MIN_FLOOR,
        "max_floor": MAX_FLOOR,
        "floors": MAX_FLOOR - MIN_FLOOR + 1,
        "travel_time_per_floor": TRAVEL_TIME_PER_FLOOR,
        "door_time": DOOR_TIME,
        "max_wait_time": MAX_WAIT_TIME,
        "modes": list(VALID_MODES),
        "weight_profiles": WEIGHT_PROFILES,
        "ai_configured": bool(os.getenv("OPENAI_API_KEY")),
        "model_name": MODEL_NAME,
        "frontend_bundled": FRONTEND_DIST.is_dir(),
    }


@app.get("/api/state")
def api_state() -> dict[str, Any]:
    return controller.snapshot()


@app.get("/api/scenarios")
def api_scenarios() -> dict[str, Any]:
    scenarios = get_scenarios()
    return {
        "scenarios": [
            _serialize_scenario(name, state) for name, state in scenarios.items()
        ]
    }


@app.post("/api/compare")
async def api_compare(payload: ComparePayload) -> dict[str, Any]:
    return await asyncio.to_thread(_run_compare_sync, payload)


# ---------- WebSocket endpoint ----------

async def _handle_ws_message(msg: dict[str, Any]) -> None:
    msg_type = msg.get("type")
    if msg_type == "call":
        from_floor = int(msg["from"])
        direction = int(msg["dir"])
        dest = msg.get("dest")
        dest = int(dest) if dest is not None else None
        source = str(msg.get("source") or "manual")
        controller.create_call(from_floor, direction, dest=dest, source=source)
    elif msg_type == "call_batch":
        rows = msg.get("passengers") or []
        source = str(msg.get("source") or "studio")
        controller.queue_batch(rows, source=source)
    elif msg_type == "set_dest":
        passenger_id = str(msg["id"])
        floor = int(msg["floor"])
        controller.set_dest(passenger_id, floor)
    elif msg_type == "no_show":
        passenger_id = str(msg["id"])
        controller.mark_no_show(passenger_id)
    elif msg_type == "set_config":
        controller.set_config(
            strat=msg.get("strat"),
            dmode=msg.get("dmode"),
            spd=msg.get("spd"),
            no_entry_timeout=msg.get("no_entry_timeout"),
        )
    elif msg_type == "set_initial":
        floor = int(msg["floor"])
        direction = str(msg.get("direction") or "IDLE")
        controller.set_initial(floor, direction)
    elif msg_type == "set_traffic":
        controller.set_traffic(msg.get("traffic"))
    elif msg_type == "load_scenario":
        name = str(msg["name"])
        controller.load_scenario(name)
    elif msg_type == "reset":
        controller.reset(keep_settings=bool(msg.get("keep_settings", True)))
    elif msg_type == "pause":
        controller.set_paused(bool(msg.get("paused", False)))
    elif msg_type == "ping":
        return
    else:
        raise ValueError(f"Unknown message type: {msg_type}")


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await manager.connect(ws)
    try:
        await ws.send_text(json.dumps(controller.snapshot()))
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
                if not isinstance(msg, dict):
                    raise ValueError("WebSocket message must be a JSON object")
                await _handle_ws_message(msg)
                await manager.broadcast(controller.snapshot())
            except Exception as exc:
                await ws.send_text(
                    json.dumps(
                        {
                            "type": "error",
                            "message": str(exc),
                        }
                    )
                )
    except WebSocketDisconnect:
        manager.disconnect(ws)
    except Exception:
        manager.disconnect(ws)


# ---------- Single-port production frontend serving ----------

if FRONTEND_DIST.is_dir():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "ws":
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(FRONTEND_DIST.resolve())):
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
