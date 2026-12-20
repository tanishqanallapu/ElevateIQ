
from config import (
    BEAM_WIDTH,
    MAX_SEARCH_DEPTH,
    MAX_WAIT_TIME,
    TRAVEL_TIME_PER_FLOOR
)

from models import Direction, RequestStatus

from rules import get_direction, can_reverse

from optimizer import execute_action

from fixed_look import fixed_look


def feasible_actions(state):

    current = state.current_floor
    waiting = state.waiting_requests
    onboard = state.onboard_requests

    actions = []

    def add_action(floor, direction):

        movement = get_direction(current, floor)

        if movement != Direction.IDLE:
            if movement != direction:
                return

        if not can_reverse(state, direction):
            return

        action = (floor, direction)

        if action not in actions:
            actions.append(action)

    # Retain the conventional scheduling option
    floor, direction = fixed_look(state)

    if floor is not None:
        add_action(floor, direction)

    # Explore passenger drop-off destinations
    for request in onboard:

        direction = get_direction(
            current, request.destination
        )

        if direction == Direction.IDLE:
            direction = state.direction

        add_action(request.destination, direction)

    # Explore alternative passenger pickups
    for request in waiting:

        movement = get_direction(
            current, request.source
        )

        if movement == Direction.IDLE:

            add_action(
                request.source,
                request.direction
            )

        elif movement == request.direction:

            add_action(
                request.source,
                movement
            )

        elif not onboard:

            # Travel empty to an opposite-direction
            # passenger, then reverse for pickup
            add_action(
                request.source,
                movement
            )

    return actions


def estimate_cost(state, initial_state, weights):

    waiting_times = []

    for request in state.requests:

        if request.pickup_time is not None:

            wait = (
                request.pickup_time
                - request.arrival_time
            )

        else:

            estimated_travel = (
                abs(state.current_floor - request.source)
                * TRAVEL_TIME_PER_FLOOR
            )

            wait = (
                max(
                    0,
                    state.current_time
                    - request.arrival_time
                )
                + estimated_travel
            )

        waiting_times.append(wait)

    average_wait = (
        sum(waiting_times) / len(waiting_times)
        if waiting_times else 0
    )

    maximum_wait = max(waiting_times, default=0)

    distance = (
        state.distance_travelled
        - initial_state.distance_travelled
    )

    reversals = (
        state.direction_changes
        - initial_state.direction_changes
    )

    overdue_penalty = sum(
        max(0, wait - MAX_WAIT_TIME)
        for wait in waiting_times
    )

    cost = (
        weights["waiting_time"]
        * average_wait / MAX_WAIT_TIME

        + weights["travel_distance"]
        * distance / 10

        + weights["direction_changes"]
        * reversals / 4

        + weights["fairness"]
        * maximum_wait / MAX_WAIT_TIME

        + overdue_penalty / MAX_WAIT_TIME
    )

    return cost


def state_signature(state):

    return (
        state.current_floor,
        state.direction,
        state.current_time,
        state.distance_travelled,
        state.direction_changes,

        tuple(
            (
                r.request_id,
                r.status,
                r.pickup_time,
                r.dropoff_time
            )
            for r in state.requests
        )
    )


def beam_search(
    initial_state,
    weights,
    beam_width=BEAM_WIDTH,
    max_depth=MAX_SEARCH_DEPTH
):

    start = initial_state.model_copy(deep=True)

    # Plan using currently active passengers only.
    # Future arrivals are handled by replanning.
    active_ids = {
        r.request_id
        for r in (
            start.waiting_requests
            + start.onboard_requests
        )
    }

    start.requests = [
        r for r in start.requests
        if r.request_id in active_ids
    ]

    if not start.requests:
        return []

    beam = [
        {
            "state": start,
            "route": [start.current_floor],
            "actions": [],
            "cost": 0.0
        }
    ]

    completed_routes = []

    for depth in range(max_depth):

        next_beam = []
        seen = set()

        for node in beam:

            state = node["state"]

            for floor, direction in feasible_actions(state):

                new_state = state.model_copy(deep=True)

                before = state_signature(new_state)

                try:

                    execute_action(
                        new_state,
                        floor,
                        direction
                    )

                except ValueError:
                    continue

                after = state_signature(new_state)

                if before == after:
                    continue

                if after in seen:
                    continue

                seen.add(after)

                route = node["route"].copy()

                if route[-1] != floor:
                    route.append(floor)

                actions = node["actions"] + [
                    {
                        "floor": floor,
                        "direction": direction
                    }
                ]

                cost = estimate_cost(
                    new_state,
                    start,
                    weights
                )

                candidate = {
                    "state": new_state,
                    "route": route,
                    "actions": actions,
                    "cost": cost
                }

                if all(
                    r.status == RequestStatus.COMPLETED
                    for r in new_state.requests
                ):

                    completed_routes.append(candidate)

                else:

                    next_beam.append(candidate)

        if not next_beam:
            break

        next_beam.sort(
            key=lambda node: node["cost"]
        )

        beam = next_beam[:beam_width]

    completed_routes.sort(
        key=lambda node: node["cost"]
    )

    return completed_routes[:beam_width]
