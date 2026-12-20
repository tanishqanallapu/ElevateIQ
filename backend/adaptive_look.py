
from models import Direction
from config import MAX_WAIT_TIME
from fixed_look import fixed_look
from rules import get_direction, can_reverse


def generate_candidates(state):

    current = state.current_floor
    waiting = state.waiting_requests
    onboard = state.onboard_requests

    candidates = []

    def add_candidate(floor, direction, strategy):

        if floor is None:
            return

        movement = get_direction(current, floor)

        if movement != Direction.IDLE:
            if movement != direction:
                return

        if not can_reverse(state, direction):
            return

        for candidate in candidates:
            if (
                candidate["floor"] == floor
                and candidate["direction"] == direction
            ):
                return

        candidates.append({
            "floor": floor,
            "direction": direction,
            "strategy": strategy
        })

    # Candidate 1: Conventional LOOK
    floor, direction = fixed_look(state)

    add_candidate(
        floor,
        direction,
        "Fixed LOOK"
    )

    # Preserve direction when passengers are onboard
    if onboard:
        return candidates

    if not waiting:
        return candidates

    # Candidate 2: Nearest passenger
    nearest = min(
        waiting,
        key=lambda r: (
            abs(r.source - current),
            r.arrival_time,
            r.request_id
        )
    )

    direction = get_direction(
        current, nearest.source
    )

    if direction == Direction.IDLE:
        direction = nearest.direction

    add_candidate(
        nearest.source,
        direction,
        "Nearest Floor"
    )

    # Candidate 3: Longest-waiting passenger
    oldest = max(
        waiting,
        key=lambda r: r.waiting_time(
            state.current_time
        )
    )

    if oldest.waiting_time(
        state.current_time
    ) >= MAX_WAIT_TIME:

        direction = get_direction(
            current, oldest.source
        )

        if direction == Direction.IDLE:
            direction = oldest.direction

        add_candidate(
            oldest.source,
            direction,
            "Waiting Time Priority"
        )

    # Candidate 4: Alternative LOOK direction
    for direction in [Direction.UP, Direction.DOWN]:

        alternative_state = state.model_copy(
            deep=True
        )

        alternative_state.direction = direction

        floor, service_direction = fixed_look(
            alternative_state
        )

        add_candidate(
            floor,
            service_direction,
            "Adaptive LOOK"
        )

    return candidates
