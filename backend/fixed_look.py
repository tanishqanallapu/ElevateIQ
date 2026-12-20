
from models import Direction
from rules import get_pending_floors


def fixed_look(state):

    current = state.current_floor
    direction = state.direction

    waiting = state.waiting_requests
    onboard = state.onboard_requests

    pending = get_pending_floors(state)

    if not pending:
        return None, Direction.IDLE

    # Choose initial direction when idle
    if direction == Direction.IDLE:

        nearest = min(
            pending,
            key=lambda f: (abs(f - current), f)
        )

        if nearest > current:
            direction = Direction.UP

        elif nearest < current:
            direction = Direction.DOWN

        else:
            for request in waiting:
                if request.source == current:
                    direction = request.direction
                    break

    # Check both directions
    for _ in range(2):

        # Drop off passengers at current floor
        if any(r.destination == current for r in onboard):
            return current, direction

        # Pick up compatible passengers
        if any(
            r.source == current
            and r.direction == direction
            for r in waiting
        ):
            return current, direction

        if direction == Direction.UP:

            ahead = [
                f for f in pending if f > current
            ]

            if ahead:

                stops = [
                    r.destination for r in onboard
                    if r.destination > current
                ]

                stops += [
                    r.source for r in waiting
                    if r.source > current
                    and r.direction == Direction.UP
                ]

                # Last pending floor is the turning point
                stops.append(max(ahead))

                return min(stops), Direction.UP

            direction = Direction.DOWN

        elif direction == Direction.DOWN:

            ahead = [
                f for f in pending if f < current
            ]

            if ahead:

                stops = [
                    r.destination for r in onboard
                    if r.destination < current
                ]

                stops += [
                    r.source for r in waiting
                    if r.source < current
                    and r.direction == Direction.DOWN
                ]

                # Last pending floor is the turning point
                stops.append(min(ahead))

                return max(stops), Direction.DOWN

            direction = Direction.UP

    return None, Direction.IDLE
