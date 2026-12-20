
from config import (
    TRAVEL_TIME_PER_FLOOR,
    DOOR_TIME,
    DEFAULT_WEIGHTS,
    MAX_WAIT_TIME
)

from models import Direction, RequestStatus

from rules import (
    can_pickup,
    can_dropoff,
    can_reverse,
    get_direction,
    is_valid_floor,
    validate_state
)

from fixed_look import fixed_look
from adaptive_look import generate_candidates


def execute_action(state, floor, direction):

    if not is_valid_floor(floor):
        raise ValueError("Invalid target floor")

    movement = get_direction(
        state.current_floor, floor
    )

    if movement != Direction.IDLE:
        if movement != direction:
            raise ValueError("Invalid movement direction")

    if not can_reverse(state, direction):
        raise ValueError("Invalid direction reversal")

    if (
        state.direction != Direction.IDLE
        and direction != Direction.IDLE
        and state.direction != direction
    ):
        state.direction_changes += 1

    distance = abs(
        floor - state.current_floor
    )

    state.distance_travelled += distance

    state.current_time += (
        distance * TRAVEL_TIME_PER_FLOOR
    )

    state.current_floor = floor
    state.direction = direction

    picked = []
    dropped = []

    # Drop off passengers first
    for request in state.onboard_requests:

        if can_dropoff(request, floor):

            request.status = RequestStatus.COMPLETED
            request.dropoff_time = state.current_time

            dropped.append(request.request_id)

    # Pick up compatible passengers
    for request in state.waiting_requests:

        if can_pickup(
            request,
            floor,
            direction,
            state.current_time
        ):

            request.status = RequestStatus.ONBOARD
            request.pickup_time = state.current_time

            picked.append(request.request_id)

    # Door operation only at actual service stops
    if picked or dropped:
        state.current_time += DOOR_TIME

    valid, message = validate_state(state)

    if not valid:
        raise ValueError(message)

    return picked, dropped


def project_route(state, candidate):

    # Copy state without modifying the real elevator
    simulation = state.model_copy(deep=True)

    active_ids = {
        r.request_id
        for r in (
            simulation.waiting_requests
            + simulation.onboard_requests
        )
    }

    # Evaluate currently active demand only
    simulation.requests = [
        r for r in simulation.requests
        if r.request_id in active_ids
    ]

    initial_distance = simulation.distance_travelled
    initial_reversals = simulation.direction_changes

    route = [simulation.current_floor]

    floor = candidate["floor"]
    direction = candidate["direction"]

    max_steps = max(
        10, 4 * len(active_ids) + 4
    )

    for _ in range(max_steps):

        if floor is None:
            break

        before = (
            simulation.current_floor,
            simulation.direction,
            simulation.current_time,
            tuple(
                r.status for r in simulation.requests
            )
        )

        try:
            execute_action(
                simulation, floor, direction
            )
        except ValueError:
            return None

        if route[-1] != floor:
            route.append(floor)

        after = (
            simulation.current_floor,
            simulation.direction,
            simulation.current_time,
            tuple(
                r.status for r in simulation.requests
            )
        )

        # Prevent non-progressing simulation
        if before == after:
            return None

        if all(
            r.status == RequestStatus.COMPLETED
            for r in simulation.requests
        ):
            break

        # Continue projection using LOOK
        floor, direction = fixed_look(simulation)

    # Reject incomplete routes
    if any(
        r.status != RequestStatus.COMPLETED
        for r in simulation.requests
    ):
        return None

    waiting_times = [
        r.pickup_time - r.arrival_time
        for r in simulation.requests
        if r.pickup_time is not None
    ]

    avg_wait = (
        sum(waiting_times) / len(waiting_times)
        if waiting_times else 0
    )

    max_wait = max(waiting_times, default=0)

    return {
        "strategy": candidate["strategy"],
        "floor": candidate["floor"],
        "direction": candidate["direction"],
        "route": route,
        "waiting_time": avg_wait,
        "travel_distance": (
            simulation.distance_travelled
            - initial_distance
        ),
        "direction_changes": (
            simulation.direction_changes
            - initial_reversals
        ),
        "fairness": max_wait,
        "completion_time": (
            simulation.current_time
            - state.current_time
        )
    }


def normalize(value, minimum, maximum):

    if maximum == minimum:
        return 0.0

    return (
        (value - minimum)
        / (maximum - minimum)
    )


def optimize_legacy(state, weights=None, candidates=None):

    if weights is None:
        weights = DEFAULT_WEIGHTS.copy()

    if candidates is None:
        candidates = generate_candidates(state)

    results = []

    for candidate in candidates:

        result = project_route(state, candidate)

        if result is not None:
            results.append(result)

    if not results:
        return None, []

    for result in results:

        cost = 0.0

        for metric, weight in weights.items():

            values = [
                r[metric] for r in results
            ]

            normalized = normalize(
                result[metric],
                min(values),
                max(values)
            )

            cost += weight * normalized

        result["cost"] = round(cost, 4)

    results.sort(
        key=lambda r: (
            r["cost"],
            r["waiting_time"],
            r["travel_distance"]
        )
    )

    return results[0], results

def optimize(state, weights=None, candidates=None):

    from route_planner import beam_search

    if weights is None:
        weights = DEFAULT_WEIGHTS.copy()

    routes = beam_search(state, weights)

    # Fall back to the original optimizer if
    # Beam Search cannot find a complete route.
    if not routes:

        return optimize_legacy(
            state,
            weights,
            candidates
        )

    results = []

    for candidate in routes:

        final_state = candidate["state"]

        if not candidate["actions"]:
            continue

        first_action = candidate["actions"][0]

        waiting_times = [
            request.pickup_time - request.arrival_time

            for request in final_state.requests

            if request.pickup_time is not None
        ]

        average_wait = (
            sum(waiting_times) / len(waiting_times)
            if waiting_times else 0
        )

        maximum_wait = max(
            waiting_times,
            default=0
        )

        overdue_count = sum(
            1 for wait in waiting_times
            if wait > MAX_WAIT_TIME
        )

        result = {

            "strategy": "Beam Search",

            "floor": first_action["floor"],

            "direction": first_action["direction"],

            "route": candidate["route"],

            "waiting_time": average_wait,

            "travel_distance": (
                final_state.distance_travelled
                - state.distance_travelled
            ),

            "direction_changes": (
                final_state.direction_changes
                - state.direction_changes
            ),

            "fairness": maximum_wait,

            "completion_time": (
                final_state.current_time
                - state.current_time
            ),

            "threshold_violations": overdue_count,

            "cost": round(candidate["cost"], 4)
        }

        results.append(result)

    if not results:

        return optimize_legacy(
            state,
            weights,
            candidates
        )

    results.sort(
        key=lambda result: (
            result["cost"],
            result["waiting_time"],
            result["travel_distance"]
        )
    )

    return results[0], results

