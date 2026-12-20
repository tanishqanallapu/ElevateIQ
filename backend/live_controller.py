"""Real-time continuous elevator simulation controller.

Wraps the existing scheduling core (fixed_look, optimizer/beam_search,
agent/LangGraph, dynamic_scheduler, rules, scenarios) so a live WebSocket
frontend can animate car movement smoothly while every scheduling decision,
replan, metric, and AI call comes directly from the Python backend.
"""

from __future__ import annotations

import math
import os
import random
import threading
from dataclasses import dataclass, field
from typing import Any

from agent import default_profile, run_agent
from config import (
    DOOR_TIME,
    MAX_FLOOR,
    MAX_WAIT_TIME,
    MIN_FLOOR,
    MODEL_NAME,
    TRAVEL_TIME_PER_FLOOR,
    WEIGHT_PROFILES,
)
from dynamic_scheduler import get_dynamic_target
from fixed_look import fixed_look
from models import Direction, ElevatorState, PassengerRequest, RequestStatus
from optimizer import optimize
from rules import can_dropoff, can_pickup, get_direction, is_valid_floor, validate_state
from scenarios import get_scenarios

VALID_MODES = ("FIXED", "ADAPTIVE", "RULE_BASED", "AI")
DEFAULT_NO_ENTRY_TIMEOUT = 10.0
MAX_LOG_ENTRIES = 140


def floor_label(floor: int) -> str:
    return "G" if floor == 0 else str(floor)


def _dir_to_int(direction: Direction) -> int:
    if direction == Direction.UP:
        return 1
    if direction == Direction.DOWN:
        return -1
    return 0


def _int_to_dir(value: int) -> Direction:
    if value > 0:
        return Direction.UP
    if value < 0:
        return Direction.DOWN
    return Direction.IDLE


@dataclass
class LivePassenger:
    id: str
    from_floor: int
    dir: int
    intended_dest: int
    tc: float
    dest: int | None = None
    status: str = "waiting"  # waiting | riding | done | no_show
    tb: float | None = None
    td: float | None = None
    td0: float | None = None
    source: str = "manual"
    from_scenario: bool = False
    auto_dest: bool = False
    hold_started: float | None = None

    def to_request(self, current_time: float) -> PassengerRequest:
        destination = self.dest if self.dest is not None else self.intended_dest
        if self.status == "waiting":
            status = RequestStatus.WAITING
            pickup_time = None
            dropoff_time = None
        elif self.status == "riding":
            status = RequestStatus.ONBOARD
            pickup_time = self.tb if self.tb is not None else min(self.tc, current_time)
            dropoff_time = None
        else:
            status = RequestStatus.COMPLETED
            pickup_time = self.tb if self.tb is not None else self.tc
            dropoff_time = self.td if self.td is not None else pickup_time

        # Guard timestamps against tiny float drift
        if pickup_time is not None:
            pickup_time = max(self.tc, min(pickup_time, current_time))
        if dropoff_time is not None:
            dropoff_time = max(pickup_time or self.tc, min(dropoff_time, current_time))

        return PassengerRequest(
            request_id=self.id,
            source=self.from_floor,
            destination=destination,
            arrival_time=min(self.tc, current_time) if status != RequestStatus.WAITING else self.tc,
            status=status,
            pickup_time=pickup_time,
            dropoff_time=dropoff_time,
        )

    def to_dict(self, current_time: float = 0.0, no_entry_timeout: float = DEFAULT_NO_ENTRY_TIMEOUT) -> dict[str, Any]:
        # Hide destination until the passenger boards (matches frontend UX).
        visible_dest = self.dest if self.status in ("riding", "done") else None
        hold_remaining: float | None = None
        if self.status == "riding" and self.dest is None and self.hold_started is not None:
            hold_remaining = round(max(0.0, no_entry_timeout - (current_time - self.hold_started)), 2)
        return {
            "id": self.id,
            "from": self.from_floor,
            "dir": self.dir,
            "dest": visible_dest,
            "status": self.status,
            "tc": round(self.tc, 3),
            "tb": round(self.tb, 3) if self.tb is not None else None,
            "td": round(self.td, 3) if self.td is not None else None,
            "td0": round(self.td0, 3) if self.td0 is not None else None,
            "source": self.source,
            "hold_remaining": hold_remaining,
        }


@dataclass
class PendingArrival:
    at: float
    from_floor: int
    dir: int
    dest: int | None = None
    source: str = "studio"
    passenger_id: str | None = None
    from_scenario: bool = False
    auto_dest: bool = False


@dataclass
class DecisionSnapshot:
    strategy: str = "Idle"
    profile: str = "NORMAL"
    reason: str = "Waiting for passenger requests"
    cost: float | None = None
    projected_route: list[int] = field(default_factory=list)
    decision_source: str = "IDLE"
    ai_used: bool = False
    fallback: bool = False
    replanned: bool = False
    floor: int | None = None
    direction: str = "IDLE"
    updated_at: float = 0.0
    thinking: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "strategy": self.strategy,
            "profile": self.profile,
            "reason": self.reason,
            "cost": round(self.cost, 4) if self.cost is not None else None,
            "projected_route": list(self.projected_route),
            "decision_source": self.decision_source,
            "ai_used": self.ai_used,
            "fallback": self.fallback,
            "replanned": self.replanned,
            "floor": self.floor,
            "direction": self.direction,
            "updated_at": round(self.updated_at, 2),
            "thinking": self.thinking,
        }


def compute_backend_decision(
    state: ElevatorState,
    mode: str,
) -> dict[str, Any]:
    """Execute the real Python scheduling strategy for the given state."""
    valid, message = validate_state(state)
    if not valid:
        raise ValueError(message)

    waiting = state.waiting_requests
    onboard = state.onboard_requests
    if not waiting and not onboard:
        return {
            "floor": None,
            "direction": Direction.IDLE,
            "strategy": "Idle",
            "profile": "NORMAL",
            "reason": "No active passenger requests",
            "cost": None,
            "projected_route": [],
            "ai_used": False,
            "fallback": False,
            "decision_source": "IDLE",
            "replanned": False,
            "planned_floor": None,
        }

    profile = "NOT_APPLICABLE"
    reason = ""
    cost: float | None = None
    fallback = False
    projected_route: list[int] = []
    ai_used = False
    decision_source = "RULE_BASED"

    if mode == "FIXED":
        floor, direction = fixed_look(state)
        strategy = "Fixed LOOK"
        profile = "BASELINE"
        if floor is not None:
            reason = (
                f"Fixed LOOK moves {direction.value.lower()} from {floor_label(state.current_floor)} "
                f"to serve {floor_label(floor)} next."
            )
        else:
            reason = "No pending stops."
    elif mode == "ADAPTIVE":
        best, _ = optimize(state)
        if best is None:
            raise RuntimeError("No feasible adaptive action")
        floor = best["floor"]
        direction = best["direction"]
        strategy = best["strategy"]
        cost = best["cost"]
        projected_route = list(best["route"])
        profile = "NORMAL"
        reason = (
            f"Balanced optimization chose {floor_label(floor)} ({direction.value.lower()}) "
            f"with lowest weighted route cost ({cost:.3f})."
        )
    elif mode == "RULE_BASED":
        profile = default_profile(state)
        weights = WEIGHT_PROFILES[profile]
        best, _ = optimize(state, weights=weights)
        if best is None:
            raise RuntimeError("No feasible rule-based action")
        floor = best["floor"]
        direction = best["direction"]
        strategy = best["strategy"]
        cost = best["cost"]
        projected_route = list(best["route"])
        profile_names = {
            "NORMAL": "Normal Traffic",
            "PEAK_TRAFFIC": "Heavy Traffic",
            "LONG_WAITING": "Long-Wait Priority",
            "LOW_TRAFFIC": "Low Traffic",
        }
        max_w = max((r.waiting_time(state.current_time) for r in waiting), default=0.0)
        reason = (
            f"{profile_names.get(profile, profile)} ({len(waiting)} waiting, longest wait {max_w:.1f}s) "
            f"selected {floor_label(floor)} ({direction.value.lower()})."
        )
        decision_source = "RULE_BASED"
    elif mode == "AI":
        result = run_agent(state)
        best = result["best"]
        if best is None:
            raise RuntimeError("No feasible AI action")
        floor = best["floor"]
        direction = best["direction"]
        strategy = best["strategy"]
        cost = best["cost"]
        projected_route = list(best["route"])
        profile = result["profile"]
        reason = result["reason"]
        fallback = bool(result["fallback"])
        ai_used = bool(result.get("ai_used", False))
        decision_source = result.get("decision_source", "UNKNOWN")
    else:
        raise ValueError(f"Invalid scheduling mode: {mode}")

    if floor is None:
        return {
            "floor": None,
            "direction": Direction.IDLE,
            "strategy": strategy,
            "profile": profile,
            "reason": reason,
            "cost": cost,
            "projected_route": projected_route,
            "ai_used": ai_used,
            "fallback": fallback,
            "decision_source": decision_source,
            "replanned": False,
            "planned_floor": None,
        }

    planned_floor = floor
    dynamic_floor = get_dynamic_target(state, planned_floor, direction)
    replanned = dynamic_floor != planned_floor
    if replanned:
        reason += (
            f" | Replanned to floor {floor_label(dynamic_floor)} "
            f"instead of {floor_label(planned_floor)} due to a stop or arrival."
        )

    return {
        "floor": dynamic_floor,
        "planned_floor": planned_floor,
        "direction": direction,
        "strategy": strategy,
        "profile": profile,
        "reason": reason,
        "cost": cost,
        "projected_route": projected_route,
        "ai_used": ai_used,
        "fallback": fallback,
        "decision_source": decision_source,
        "replanned": replanned,
    }


class LiveController:
    """Thread-safe real-time simulation engine backed by IntelligentElevator."""

    def __init__(self, initial_mode: str = "RULE_BASED") -> None:
        self._lock = threading.RLock()
        self.strat = initial_mode if initial_mode in VALID_MODES else "RULE_BASED"
        self.dmode = "manual"  # manual (prompt in cab) | auto (hidden random pick)
        self.no_entry_timeout = DEFAULT_NO_ENTRY_TIMEOUT
        self.spd = 1.0
        self.traffic: str | None = None  # None | random | rush
        self.paused = False
        self.epoch = 0
        self.reset()

    def reset(self, keep_settings: bool = True) -> None:
        with self._lock:
            self.epoch += 1
            if not keep_settings:
                self.strat = "RULE_BASED"
                self.dmode = "manual"
                self.no_entry_timeout = DEFAULT_NO_ENTRY_TIMEOUT
                self.spd = 1.0
            self.traffic = None
            self.paused = False
            self.scenario_name: str | None = None
            self.t = 0.0
            self.n = 0
            self.seq = 0
            self.next_gen = 0.0
            self.car: dict[str, Any] = {
                "y": float(MIN_FLOOR),
                "dir": 0,
                "state": "idle",  # idle | moving | doors
                "timer": 0.0,
                "held": 0.0,
                "door": 0.0,
                "target": None,
                "planned_target": None,
            }
            self.pax: list[LivePassenger] = []
            self.pending: list[PendingArrival] = []
            self.log: list[dict[str, Any]] = []
            self.waits: list[float] = []
            self.served = 0
            self.no_shows = 0
            self.dist = 0.0
            self.direction_changes = 0
            self.api_calls = 0
            self.ai_interventions = 0
            self.replans = 0
            self.decision = DecisionSnapshot()
            self.travelled_route: list[int] = [MIN_FLOOR]
            self.initial_floor: int = MIN_FLOOR
            self.initial_direction: str = "IDLE"
            self.completed: bool = False
            self._needs_replan = False
            self._awaiting_decision = False
            self._dirty = True
            self.ev("car", f"Simulation ready · {self.strat} mode ({floor_label(MIN_FLOOR)}–{floor_label(MAX_FLOOR)})")

    def consume_dirty(self) -> bool:
        with self._lock:
            dirty = self._dirty
            self._dirty = False
            return dirty

    def _mark_dirty(self) -> None:
        self._dirty = True

    def ev(self, kind: str, msg: str) -> None:
        self.seq += 1
        self.log.insert(
            0,
            {
                "seq": self.seq,
                "t": round(self.t, 2),
                "kind": kind,
                "msg": msg,
            },
        )
        if len(self.log) > MAX_LOG_ENTRIES:
            self.log.pop()
        self._mark_dirty()

    @property
    def rush_flow(self) -> str:
        return "morning" if int(self.t // 30) % 2 == 0 else "evening"

    def _pick_intended(self, from_floor: int, direction: int) -> int:
        if direction > 0:
            upper_choices = list(range(from_floor + 1, MAX_FLOOR + 1))
            if upper_choices:
                return random.choice(upper_choices)
        else:
            lower_choices = list(range(MIN_FLOOR, from_floor))
            if lower_choices:
                return random.choice(lower_choices)
        # Fallback if edge floor mismatched direction
        others = [f for f in range(MIN_FLOOR, MAX_FLOOR + 1) if f != from_floor]
        return random.choice(others)

    def _validate_call(self, from_floor: int, direction: int, dest: int | None) -> tuple[int, int, int]:
        if not isinstance(from_floor, int) or not is_valid_floor(from_floor):
            raise ValueError(f"Pickup floor must be between {MIN_FLOOR} and {MAX_FLOOR}")
        if direction not in (1, -1):
            raise ValueError("Direction must be 1 (up) or -1 (down)")
        if (direction == 1 and from_floor == MAX_FLOOR) or (direction == -1 and from_floor == MIN_FLOOR):
            raise ValueError(f"Cannot call {'up' if direction == 1 else 'down'} from floor {floor_label(from_floor)}")
        if dest is not None:
            if not isinstance(dest, int) or not is_valid_floor(dest):
                raise ValueError(f"Destination must be between {MIN_FLOOR} and {MAX_FLOOR}")
            if dest == from_floor:
                raise ValueError("Source and destination cannot be the same")
            direction = 1 if dest > from_floor else -1
            intended = dest
        else:
            intended = self._pick_intended(from_floor, direction)
        return from_floor, direction, intended

    def create_call(
        self,
        from_floor: int,
        direction: int,
        dest: int | None = None,
        source: str = "manual",
        passenger_id: str | None = None,
        arrival_time: float | None = None,
        from_scenario: bool = False,
        auto_dest: bool = False,
    ) -> dict[str, Any]:
        with self._lock:
            from_floor, direction, intended = self._validate_call(from_floor, direction, dest)
            if passenger_id is None:
                self.n += 1
                pid = f"P{self.n:02d}"
                # Ensure uniqueness if scenario loaded custom IDs
                existing_ids = {p.id for p in self.pax}
                while pid in existing_ids:
                    self.n += 1
                    pid = f"P{self.n:02d}"
            else:
                pid = passenger_id

            tc = self.t if arrival_time is None else min(float(arrival_time), self.t)
            pax = LivePassenger(
                id=pid,
                from_floor=from_floor,
                dir=direction,
                intended_dest=intended,
                tc=tc,
                status="waiting",
                source=source,
                from_scenario=from_scenario,
                auto_dest=auto_dest,
            )
            self.pax.append(pax)
            self._needs_replan = True
            label = "up" if direction > 0 else "down"
            self.ev("call", f"{pid} pressed {label} on floor {floor_label(from_floor)} ({source})")
            self.ev("ack", f"Ack {pid} · request #{self.seq} queued")
            return pax.to_dict(self.t, self.no_entry_timeout)

    def queue_batch(self, rows: list[dict[str, Any]], source: str = "studio") -> int:
        with self._lock:
            queued = 0
            immediate = 0
            for row in rows:
                from_floor = int(row["from"])
                direction = int(row["dir"])
                dest = row.get("dest")
                dest = int(dest) if dest is not None else None
                delay = max(0.0, float(row.get("delay", 0.0)))
                from_floor, direction, intended = self._validate_call(from_floor, direction, dest)
                if delay <= 0:
                    self.create_call(
                        from_floor,
                        direction,
                        dest=intended if dest is not None else None,
                        source=source,
                        auto_dest=(dest is not None),
                    )
                    immediate += 1
                else:
                    self.pending.append(
                        PendingArrival(
                            at=self.t + delay,
                            from_floor=from_floor,
                            dir=direction,
                            dest=intended if dest is not None else None,
                            source=source,
                            auto_dest=(dest is not None),
                        )
                    )
                    queued += 1
            if queued:
                self.ev("car", f"Studio queued {queued} delayed passenger(s)")
            self._mark_dirty()
            return immediate + queued

    def set_dest(self, passenger_id: str, floor: int) -> dict[str, Any]:
        with self._lock:
            if not isinstance(floor, int) or not is_valid_floor(floor):
                raise ValueError(f"Destination must be between {MIN_FLOOR} and {MAX_FLOOR}")
            pax = next((p for p in self.pax if p.id == passenger_id), None)
            if pax is None:
                raise ValueError(f"Unknown passenger {passenger_id}")
            if floor == pax.from_floor:
                raise ValueError("Destination cannot match pickup floor")
            pax.dest = floor
            pax.intended_dest = floor
            pax.dir = 1 if floor > pax.from_floor else -1
            pax.td0 = self.t
            pax.hold_started = None
            self._needs_replan = True
            self.ev("dest", f"{pax.id} pressed floor {floor_label(floor)} in the cab")
            return pax.to_dict(self.t, self.no_entry_timeout)

    def mark_no_show(self, passenger_id: str, reason: str | None = None) -> dict[str, Any]:
        with self._lock:
            pax = next((p for p in self.pax if p.id == passenger_id), None)
            if pax is None:
                raise ValueError(f"Unknown passenger {passenger_id}")
            if pax.status != "riding" or pax.dest is not None:
                return pax.to_dict(self.t, self.no_entry_timeout)
            pax.status = "no_show"
            pax.td = self.t
            pax.hold_started = None
            self.no_shows += 1
            msg = reason or (
                f"{pax.id} did not select a destination at floor {floor_label(pax.from_floor)} — "
                "probably pressed the button, but never entered inside."
            )
            self.ev("no_show", msg)
            self._needs_replan = True
            self._mark_dirty()
            return pax.to_dict(self.t, self.no_entry_timeout)

    def set_config(
        self,
        strat: str | None = None,
        dmode: str | None = None,
        spd: float | None = None,
        no_entry_timeout: float | None = None,
    ) -> None:
        with self._lock:
            if strat is not None:
                if strat not in VALID_MODES:
                    raise ValueError(f"Invalid scheduling mode: {strat}")
                if strat != self.strat:
                    self.strat = strat
                    self._needs_replan = True
                    self.ev("car", f"Scheduling switched to {strat}")
            if dmode is not None:
                if dmode not in ("auto", "manual"):
                    raise ValueError("Destination mode must be 'auto' or 'manual'")
                if dmode != self.dmode:
                    self.dmode = dmode
                    self.ev("car", f"Destination mode set to {dmode}")
            if spd is not None:
                clamped = max(0.5, min(16.0, float(spd)))
                self.spd = clamped
            if no_entry_timeout is not None:
                tval = max(3.0, min(60.0, float(no_entry_timeout)))
                self.no_entry_timeout = tval
                self.ev("car", f"No-entry timeout set to {tval:.0f}s")
            self._mark_dirty()

    def set_traffic(self, traffic: str | None) -> None:
        with self._lock:
            if traffic not in (None, "random", "rush"):
                raise ValueError("Traffic mode must be 'random', 'rush', or null")
            self.traffic = traffic
            self.next_gen = 0.0
            if traffic is None:
                self.pending.clear()
                self.ev("car", "Traffic generator stopped")
            elif traffic == "random":
                self.ev("car", "Random traffic started")
            else:
                self.ev("car", f"Rush hours traffic started ({self.rush_flow} flow)")
            self._mark_dirty()

    def set_initial(self, floor: int, direction: str) -> None:
        with self._lock:
            if not isinstance(floor, int) or not is_valid_floor(floor):
                raise ValueError(f"Initial floor must be between {MIN_FLOOR} and {MAX_FLOOR}")
            dir_upper = str(direction or "IDLE").upper()
            if dir_upper not in ("IDLE", "UP", "DOWN"):
                raise ValueError("Initial direction must be IDLE, UP, or DOWN")
            if floor == MAX_FLOOR and dir_upper == "UP":
                raise ValueError(f"Elevator cannot start moving up from floor {floor_label(MAX_FLOOR)}")
            if floor == MIN_FLOOR and dir_upper == "DOWN":
                raise ValueError(f"Elevator cannot start moving down from floor {floor_label(MIN_FLOOR)}")
            if self._waiting() or self._riders() or self.pending:
                raise ValueError("Reset simulation before changing initial elevator floor or direction")
            dir_int = 1 if dir_upper == "UP" else (-1 if dir_upper == "DOWN" else 0)
            self.initial_floor = floor
            self.initial_direction = dir_upper
            self.car["y"] = float(floor)
            self.car["dir"] = dir_int
            self.car["state"] = "idle"
            self.car["target"] = None
            self.car["planned_target"] = None
            self.travelled_route = [floor]
            self.completed = False
            self.ev("car", f"Initial elevator set to floor {floor_label(floor)} ({dir_upper.title()})")
            self._mark_dirty()

    def set_paused(self, paused: bool) -> None:
        with self._lock:
            self.paused = bool(paused)
            self.ev("car", "Simulation paused" if self.paused else "Simulation resumed")

    def load_scenario(self, name: str) -> dict[str, Any]:
        scenarios = get_scenarios()
        if name not in scenarios:
            raise ValueError(f"Unknown scenario: {name}")
        sc = scenarios[name]
        with self._lock:
            self.epoch += 1
            self.traffic = None
            self.paused = False
            self.scenario_name = name
            self.t = float(sc.current_time)
            self.n = 0
            self.next_gen = 0.0
            self.car = {
                "y": float(sc.current_floor),
                "dir": _dir_to_int(sc.direction),
                "state": "idle",
                "timer": 0.0,
                "held": 0.0,
                "door": 0.0,
                "target": None,
                "planned_target": None,
            }
            self.pax = []
            self.pending = []
            self.waits = []
            self.served = 0
            self.no_shows = 0
            self.dist = 0.0
            self.direction_changes = 0
            self.api_calls = 0
            self.ai_interventions = 0
            self.replans = 0
            self.log = []
            self.seq = 0
            self.decision = DecisionSnapshot(updated_at=self.t)
            self.initial_floor = int(sc.current_floor)
            self.initial_direction = sc.direction.value
            self.travelled_route = [int(sc.current_floor)]
            self.completed = False
            self._awaiting_decision = False
            self._needs_replan = True

            for req in sc.requests:
                direction = 1 if req.destination > req.source else -1
                if req.arrival_time <= self.t:
                    self.pax.append(
                        LivePassenger(
                            id=req.request_id,
                            from_floor=req.source,
                            dir=direction,
                            intended_dest=req.destination,
                            tc=float(req.arrival_time),
                            status="waiting",
                            source="scenario",
                            from_scenario=True,
                        )
                    )
                else:
                    self.pending.append(
                        PendingArrival(
                            at=float(req.arrival_time),
                            from_floor=req.source,
                            dir=direction,
                            dest=req.destination,
                            source="scenario",
                            passenger_id=req.request_id,
                            from_scenario=True,
                        )
                    )
            self.ev("car", f"Loaded scenario: {name} ({len(sc.requests)} passenger(s), mode {self.strat})")
            self._mark_dirty()
            return self.snapshot()

    # ---- internal helpers ----

    def _waiting(self) -> list[LivePassenger]:
        return [p for p in self.pax if p.status == "waiting" and p.tc <= self.t]

    def _riders(self) -> list[LivePassenger]:
        return [p for p in self.pax if p.status == "riding"]

    def _build_elevator_state(self, floor_override: int | None = None) -> ElevatorState:
        current_floor = floor_override if floor_override is not None else int(round(self.car["y"]))
        current_floor = max(MIN_FLOOR, min(MAX_FLOOR, current_floor))
        requests = [
            p.to_request(self.t)
            for p in self.pax
            if p.status in ("waiting", "riding")
        ]
        # Only pass active requests with valid timestamps
        return ElevatorState(
            current_floor=current_floor,
            direction=_int_to_dir(self.car["dir"]),
            current_time=self.t,
            requests=requests,
            distance_travelled=int(round(self.dist)),
            direction_changes=self.direction_changes,
        )

    def _board(self, pax: LivePassenger) -> None:
        pax.status = "riding"
        pax.tb = self.t
        wait = max(0.0, self.t - pax.tc)
        if self.dmode == "auto" or pax.from_scenario or pax.auto_dest:
            self.waits.append(wait)
            pax.dest = pax.intended_dest
            pax.td0 = self.t
            pax.hold_started = None
            self.ev("dest", f"{pax.id} boarded and chose floor {floor_label(pax.dest)}")
        else:
            self.waits.append(wait)
            pax.dest = None
            pax.hold_started = self.t
            self.ev(
                "car",
                f"{pax.id} arrived at cab on floor {floor_label(pax.from_floor)} — "
                f"waiting up to {self.no_entry_timeout:.0f}s for destination",
            )

    def _service_floor(self, floor: int, service_dir: Direction) -> tuple[list[str], list[str]]:
        """Drop off onboard riders and pick up direction-compatible waiting passengers."""
        dropped: list[str] = []
        picked: list[str] = []

        for pax in list(self._riders()):
            req = pax.to_request(self.t)
            if pax.dest is not None and can_dropoff(req, floor):
                pax.status = "done"
                pax.td = self.t
                self.served += 1
                dropped.append(pax.id)
                self.ev(
                    "car",
                    f"{pax.id} got off at floor {floor_label(floor)} after {self.t - pax.tc:.1f}s",
                )

        # Pick up waiting passengers matching service direction (or any if idle / turning around).
        waiting_here = [p for p in self._waiting() if p.from_floor == floor]
        if waiting_here:
            effective_dir = service_dir
            if effective_dir == Direction.IDLE:
                effective_dir = _int_to_dir(waiting_here[0].dir)
            # If nobody onboard requires continuing, allow picking up waiting passengers at terminal/turnaround.
            riders_remaining = [p for p in self._riders() if p.dest is not None]
            compatible = [
                p for p in waiting_here if can_pickup(p.to_request(self.t), floor, effective_dir, self.t)
            ]
            if not compatible and not riders_remaining:
                effective_dir = _int_to_dir(waiting_here[0].dir)
                compatible = [
                    p for p in waiting_here if can_pickup(p.to_request(self.t), floor, effective_dir, self.t)
                ]
            if compatible:
                new_dir_int = _dir_to_int(effective_dir)
                if self.car["dir"] != 0 and new_dir_int != 0 and self.car["dir"] != new_dir_int:
                    self.direction_changes += 1
                self.car["dir"] = new_dir_int
                for pax in compatible:
                    self._board(pax)
                    picked.append(pax.id)

        return picked, dropped

    def _open_doors(self, floor: int, service_dir: Direction) -> bool:
        picked, dropped = self._service_floor(floor, service_dir)
        if picked or dropped:
            self.car["state"] = "doors"
            self.car["timer"] = float(DOOR_TIME)
            self.car["held"] = 0.0
            self.ev("car", f"Doors open at floor {floor_label(floor)}")
            self._needs_replan = True
            return True
        return False

    def _generate_traffic(self, dt: float) -> None:
        if not self.traffic:
            return
        self.next_gen -= dt
        if self.next_gen > 0:
            return
        rush = self.traffic == "rush"
        self.next_gen = (1.5 + random.random() * 2.5) if rush else (2.5 + random.random() * 4.5)
        flow = self.rush_flow if rush else None
        r = random.random()
        if flow == "morning" and r < 0.8:
            from_floor, direction = MIN_FLOOR, 1
        elif flow == "evening" and r < 0.8:
            from_floor, direction = random.randint(MIN_FLOOR + 1, MAX_FLOOR), -1
        else:
            from_floor = random.randint(MIN_FLOOR, MAX_FLOOR)
            if from_floor == MIN_FLOOR:
                direction = 1
            elif from_floor == MAX_FLOOR:
                direction = -1
            else:
                direction = 1 if random.random() < 0.5 else -1
        self.create_call(
            from_floor,
            direction,
            source=f"rush hours, {flow} flow" if rush else "random traffic",
            auto_dest=True,
        )

    def _process_pending(self) -> None:
        due = [p for p in self.pending if p.at <= self.t]
        if not due:
            return
        self.pending = [p for p in self.pending if p.at > self.t]
        for item in due:
            self.create_call(
                item.from_floor,
                item.dir,
                dest=item.dest,
                source=item.source,
                passenger_id=item.passenger_id,
                arrival_time=item.at,
                from_scenario=item.from_scenario,
                auto_dest=item.auto_dest,
            )

    def prepare_decision(self) -> tuple[int, ElevatorState, str] | None:
        """If the car needs a scheduler decision now, return (epoch, state, mode).

        Used by the async FastAPI loop so AI calls run off the event loop.
        """
        with self._lock:
            if self.paused or self._awaiting_decision:
                return None
            if self.car["state"] == "doors":
                return None
            if any(p.dest is None for p in self._riders()):
                return None
            active = bool(self._waiting() or self._riders())
            if not active:
                if self.car["state"] == "idle":
                    if self.car["dir"] != 0 and not (self.pax == [] and self.pending == [] and self.initial_direction != "IDLE"):
                        self.car["dir"] = 0
                    self.car["target"] = None
                    self.car["planned_target"] = None
                    if self.decision.projected_route or self.decision.cost is not None:
                        self.decision.projected_route = []
                        self.decision.cost = None
                        self.decision.floor = None
                        self.decision.direction = "IDLE"
                        self._mark_dirty()
                return None

            # Only invoke scheduler when idle OR explicitly replanning at an integer floor
            y = self.car["y"]
            at_floor = abs(y - round(y)) < 1e-6
            if self.car["state"] == "idle" or (at_floor and self._needs_replan):
                self._needs_replan = False
                self._awaiting_decision = True
                self.decision.thinking = self.strat == "AI"
                self._mark_dirty()
                state_copy = self._build_elevator_state(floor_override=int(round(y)))
                return self.epoch, state_copy, self.strat
            return None

    def apply_decision(self, epoch: int, result: dict[str, Any]) -> None:
        with self._lock:
            if epoch != self.epoch:
                return
            self._awaiting_decision = False
            self.decision.thinking = False
            target = result["floor"]
            direction: Direction = result["direction"]
            dir_int = _dir_to_int(direction)

            if result.get("ai_used"):
                self.api_calls += 1
            if result.get("fallback"):
                self.ai_interventions += 1
            if result.get("replanned"):
                self.replans += 1

            self.decision = DecisionSnapshot(
                strategy=result["strategy"],
                profile=result["profile"],
                reason=result["reason"],
                cost=result["cost"],
                projected_route=result["projected_route"],
                decision_source=result["decision_source"],
                ai_used=result["ai_used"],
                fallback=result["fallback"],
                replanned=result["replanned"],
                floor=target,
                direction=direction.value,
                updated_at=self.t,
                thinking=False,
            )

            kind = "replan" if result["replanned"] else ("ai" if result["ai_used"] else "car")
            cost_txt = f" · cost {result['cost']:.3f}" if result["cost"] is not None else ""
            self.ev(
                kind,
                f"[{result['decision_source']}] {result['strategy']} ({result['profile']}) → "
                f"floor {floor_label(target) if target is not None else '-'}{cost_txt}",
            )

            if target is None:
                self.car["state"] = "idle"
                self.car["dir"] = 0
                self.car["target"] = None
                self.car["planned_target"] = None
                return

            self.car["target"] = target
            self.car["planned_target"] = result.get("planned_floor", target)
            current_floor = int(round(self.car["y"]))

            if target == current_floor:
                # Service immediately at current floor
                if not self._open_doors(current_floor, direction):
                    self.car["state"] = "idle"
                    self.car["dir"] = dir_int
                return

            move_dir = _dir_to_int(get_direction(current_floor, target))
            if self.car["dir"] != 0 and move_dir != 0 and self.car["dir"] != move_dir:
                self.direction_changes += 1
            self.car["dir"] = move_dir
            self.car["state"] = "moving"
            self._mark_dirty()

    def clear_decision_wait(self, epoch: int, error: Exception) -> None:
        with self._lock:
            if epoch != self.epoch:
                return
            self._awaiting_decision = False
            self.decision.thinking = False
            self.ev("error", f"Scheduler error ({type(error).__name__}): {error}")

    def advance(self, real_dt: float, resolve_inline: bool = False) -> None:
        """Advance simulation physics and timers.

        When `resolve_inline=True` (used by unit tests), scheduler decisions run
        synchronously inside this call. The FastAPI server passes `False` and
        dispatches `prepare_decision()` via `asyncio.to_thread`.
        """
        with self._lock:
            if self.paused:
                return
            sim_dt = max(0.0, real_dt) * self.spd
            # Sub-step so we never skip past an integer floor even at 8× or 16× speed.
            steps = max(1, math.ceil(sim_dt / 0.1))
            step_dt = sim_dt / steps

            for _ in range(steps):
                self._tick(step_dt)
                if resolve_inline:
                    pending_decision = self.prepare_decision()
                    if pending_decision is not None:
                        ep, st, md = pending_decision
                        try:
                            res = compute_backend_decision(st, md)
                            self.apply_decision(ep, res)
                        except Exception as exc:
                            self.clear_decision_wait(ep, exc)

            # Smooth door easing (in real time, independent of speed multiplier).
            target_door = 1.0 if self.car["state"] == "doors" else 0.0
            self.car["door"] += (target_door - self.car["door"]) * min(1.0, real_dt * 7.0)

    def _record_visited_floor(self, floor: int) -> None:
        if not self.travelled_route or self.travelled_route[-1] != floor:
            self.travelled_route.append(floor)
            self._mark_dirty()

    def _tick(self, dt: float) -> None:
        has_active_or_pending = bool(self._waiting() or self._riders() or self.pending or self.traffic)
        if not has_active_or_pending and self.car["state"] == "idle" and self.pax:
            if not self.completed:
                self.completed = True
                self.decision.projected_route = []
                self.decision.cost = None
                self.decision.floor = None
                self.decision.direction = "IDLE"
                self.decision.reason = "All passengers have reached their destinations."
                self.ev("car", "All passengers have reached their destinations.")
                self._mark_dirty()
            return

        if has_active_or_pending and self.completed:
            self.completed = False

        self.t += dt
        self._process_pending()
        self._generate_traffic(dt)

        c = self.car
        if c["state"] == "doors":
            floor = int(round(c["y"]))
            # Allow additional compatible passengers arriving while doors are open to board.
            extra_picked, _ = self._service_floor(floor, _int_to_dir(c["dir"]))
            if extra_picked:
                c["timer"] = max(c["timer"], 1.5)

            awaiting = [p for p in self._riders() if p.dest is None]
            if awaiting:
                c["held"] += dt
                c["timer"] = max(c["timer"], 0.4)
                timed_out = [
                    pax
                    for pax in awaiting
                    if pax.hold_started is not None
                    and (self.t - pax.hold_started) >= self.no_entry_timeout
                ]
                for pax in timed_out:
                    self.mark_no_show(
                        pax.id,
                        reason=(
                            f"{pax.id} timed out after {self.no_entry_timeout:.0f}s at floor "
                            f"{floor_label(pax.from_floor)} — probably pressed the button, "
                            "but never entered inside."
                        ),
                    )
                if all(p.dest is not None for p in self._riders()):
                    c["held"] = 0.0
                    c["timer"] = min(c["timer"], 0.6)
                    self._needs_replan = True
                return

            c["timer"] -= dt
            if c["timer"] <= 0:
                c["state"] = "idle"
                c["target"] = None
                c["planned_target"] = None
                c["held"] = 0.0
                self._needs_replan = True
                self.ev("car", "Doors close")
            return

        if c["state"] == "idle":
            if not (self._waiting() or self._riders()):
                if self.pax or self.pending or self.initial_direction == "IDLE":
                    c["dir"] = 0
                c["target"] = None
                c["planned_target"] = None
            return

        # Moving state
        if self._awaiting_decision:
            return

        if c["dir"] == 0:
            c["state"] = "idle"
            return

        step = dt / float(TRAVEL_TIME_PER_FLOOR)
        next_floor = math.floor(c["y"] + 1e-9) + 1 if c["dir"] > 0 else math.ceil(c["y"] - 1e-9) - 1
        next_floor = max(MIN_FLOOR, min(MAX_FLOOR, next_floor))
        distance_to_next = abs(next_floor - c["y"])

        if distance_to_next <= step + 1e-9:
            self.dist += distance_to_next
            c["y"] = float(next_floor)
            self._record_visited_floor(next_floor)
            self._on_reach_floor(next_floor)
        else:
            c["y"] += c["dir"] * step
            self.dist += step

    def _on_reach_floor(self, floor: int) -> None:
        c = self.car
        target = c["target"]

        # Check mandatory dropoff or compatible pickup right at this floor.
        has_dropoff = any(p.dest == floor for p in self._riders())
        has_pickup = any(
            can_pickup(p.to_request(self.t), floor, _int_to_dir(c["dir"]), self.t)
            for p in self._waiting()
        )
        reached_target = target is not None and floor == target

        if has_dropoff or has_pickup or reached_target:
            opened = self._open_doors(floor, _int_to_dir(c["dir"]))
            if not opened:
                c["state"] = "idle"
                c["target"] = None
                c["planned_target"] = None
                self._needs_replan = True
        elif self._needs_replan:
            # Stay at this integer floor briefly while scheduler replans.
            self._mark_dirty()
        # Otherwise keep gliding smoothly to the scheduled target floor.

    # ---- serialization ----

    def metrics(self) -> dict[str, Any]:
        waiting_list = self._waiting()
        riders_list = self._riders()
        active_waits = [max(0.0, self.t - p.tc) for p in waiting_list]
        all_waits = self.waits + active_waits
        violations = sum(
            1
            for p in self.pax
            if (
                (p.tb - p.tc > MAX_WAIT_TIME)
                if p.tb is not None
                else (p.tc <= self.t and (self.t - p.tc) > MAX_WAIT_TIME)
            )
        )
        return {
            "served": self.served,
            "no_shows": self.no_shows,
            "waiting": len(waiting_list),
            "onboard": len(riders_list),
            "avg": round(sum(self.waits) / len(self.waits), 2) if self.waits else 0.0,
            "max": round(max(all_waits), 2) if all_waits else 0.0,
            "dist": round(self.dist, 2),
            "direction_changes": self.direction_changes,
            "violations": violations,
            "api_calls": self.api_calls,
            "ai_interventions": self.ai_interventions,
            "replans": self.replans,
        }

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "type": "snapshot",
                "t": round(self.t, 3),
                "scenario": self.scenario_name,
                "completed": self.completed,
                "travelled_route": list(self.travelled_route),
                "config": {
                    "min_floor": MIN_FLOOR,
                    "max_floor": MAX_FLOOR,
                    "floors": MAX_FLOOR - MIN_FLOOR + 1,
                    "travel_time_per_floor": TRAVEL_TIME_PER_FLOOR,
                    "door_time": DOOR_TIME,
                    "max_wait_time": MAX_WAIT_TIME,
                    "no_entry_timeout": self.no_entry_timeout,
                    "modes": list(VALID_MODES),
                    "strat": self.strat,
                    "dmode": self.dmode,
                    "spd": self.spd,
                    "initial_floor": self.initial_floor,
                    "initial_direction": self.initial_direction,
                    "traffic": self.traffic,
                    "rush_flow": self.rush_flow if self.traffic == "rush" else None,
                    "paused": self.paused,
                    "ai_configured": bool(os.getenv("OPENAI_API_KEY")),
                    "model_name": MODEL_NAME,
                },
                "car": {
                    "y": round(self.car["y"], 4),
                    "dir": self.car["dir"],
                    "state": self.car["state"],
                    "target": self.car["target"],
                    "planned_target": self.car["planned_target"],
                    "door": round(self.car["door"], 4),
                    "held": round(self.car["held"], 2),
                },
                "decision": self.decision.to_dict(),
                "pax": [p.to_dict(self.t, self.no_entry_timeout) for p in self.pax],
                "pending_count": len(self.pending),
                "metrics": self.metrics(),
                "log": list(self.log),
            }
