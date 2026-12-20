
from models import (
    ElevatorState,
    Direction,
    RequestStatus
)
from dynamic_scheduler import get_dynamic_target
from fixed_look import fixed_look
from optimizer import execute_action, optimize
from agent import run_agent, default_profile
from config import WEIGHT_PROFILES
from rules import validate_state


def simulate(initial_state, mode="AI", max_steps=500):

    if mode not in (
    "AI",
    "FIXED",
    "ADAPTIVE",
    "RULE_BASED"
    ):
        raise ValueError("Invalid simulation mode")

    # Preserve the original input
    state = initial_state.model_copy(deep=True)

    valid, message = validate_state(state)

    if not valid:
        raise ValueError(message)

    history = []
    route = [state.current_floor]

    for step in range(max_steps):

        # Stop when every passenger is served
        if all(
            r.status == RequestStatus.COMPLETED
            for r in state.requests
        ):
            state.direction = Direction.IDLE
            break

        waiting = state.waiting_requests
        onboard = state.onboard_requests

        # Wait for future passenger arrivals
        if not waiting and not onboard:

            future = [
                r.arrival_time
                for r in state.requests
                if r.status == RequestStatus.WAITING
                and r.arrival_time > state.current_time
            ]

            if not future:
                break

            state.direction = Direction.IDLE
            state.current_time = min(future)

            history.append({
                "time": state.current_time,
                "floor": state.current_floor,
                "event": "NEW_REQUEST",
                "direction": "IDLE"
            })

            continue

        profile = "NOT_APPLICABLE"
        reason = ""
        cost = None
        fallback = False
        projected_route = []
        ai_used = False
        decision_source = "RULE_BASED"

        # Mode 1: Conventional baseline
        if mode == "FIXED":

            floor, direction = fixed_look(state)
            strategy = "Fixed LOOK"
            reason = "Conventional directional scheduling"

        # Mode 2: Adaptive LOOK without LLM
        elif mode == "ADAPTIVE":

            best, candidates = optimize(state)

            if best is None:
                raise RuntimeError("No feasible adaptive action")

            floor = best["floor"]
            direction = best["direction"]
            strategy = best["strategy"]
            cost = best["cost"]
            projected_route = best["route"]
            profile = "NORMAL"
            reason = "Default weight optimization"

        
        elif mode == "RULE_BASED":

            profile = default_profile(state)

            weights = WEIGHT_PROFILES[profile]

            best, candidates = optimize(
                state,
                weights=weights
            )

            if best is None:
                raise RuntimeError(
                    "No feasible rule-based action"
                )

            floor = best["floor"]
            direction = best["direction"]
            strategy = best["strategy"]
            cost = best["cost"]
            projected_route = best["route"]

            reason = (
                "Traffic-aware deterministic "
                "profile selection"
            )

            decision_source = "RULE_BASED"


        # Mode 3: AI-enhanced scheduling
        else:
            result = run_agent(state)
            best = result["best"]
            profile = result["profile"]
            reason = result["reason"]
            fallback = result["fallback"]

            ai_used = result.get("ai_used", False)

            decision_source = result.get(
                "decision_source",
                "UNKNOWN"
            )

            if best is None:
                raise RuntimeError("No feasible AI action")

            floor = best["floor"]
            direction = best["direction"]
            strategy = best["strategy"]
            cost = best["cost"]
            projected_route = best["route"]

        if floor is None:
            raise RuntimeError("Pending requests but no target")

        planned_floor = floor

        floor = get_dynamic_target(
            state,
            planned_floor,
            direction
        )

        replanned = floor != planned_floor

        if replanned:
            reason += (
                f" | Movement interrupted at floor {floor}"
                f" instead of floor {planned_floor}"
                " due to a passenger service or arrival event."
            )

        start_floor = state.current_floor
        start_time = state.current_time

        before = state.model_dump()

        # Execute selected action
        picked, dropped = execute_action(
            state, floor, direction
        )

        # Prevent infinite loops
        if before == state.model_dump():
            raise RuntimeError("Simulation made no progress")

        if route[-1] != floor:
            route.append(floor)

        # Record complete scheduling event
        history.append({
            "step": step + 1,
            "event": "SCHEDULING_ACTION",
            "start_time": start_time,
            "time": state.current_time,
            "from_floor": start_floor,
            "floor": state.current_floor,
            "direction": direction.value,
            "strategy": strategy,
            "profile": profile,
            "reason": reason,
            "cost": cost,
            "fallback": fallback,
            "ai_used": ai_used,
            "decision_source": decision_source,
            "projected_route": projected_route,
            "planned_floor": planned_floor,
            "replanned": replanned,
            "picked": picked,
            "dropped": dropped,
            "waiting_count": len(
                state.waiting_requests
            ),
            "onboard_count": len(
                state.onboard_requests
            ),
            "completed_count": len(
                state.completed_requests
            ),
            "distance": state.distance_travelled,
            "direction_changes": state.direction_changes,
        })

    completed = all(
        r.status == RequestStatus.COMPLETED
        for r in state.requests
    )

    if completed:
        state.direction = Direction.IDLE

    return {
    "mode": mode,
    "state": state,
    "route": route,
    "history": history,
    "completed": completed,
    "initial_time": initial_state.current_time
}
