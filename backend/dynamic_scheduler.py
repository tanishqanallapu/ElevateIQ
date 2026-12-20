
from config import TRAVEL_TIME_PER_FLOOR
from models import Direction, RequestStatus
from rules import can_pickup, can_dropoff


def get_dynamic_target(state, target, direction):

    current = state.current_floor

    if current == target:
        return target

    step = 1 if target > current else -1

    for floor in range(
        current + step,
        target + step,
        step
    ):

        arrival_time = (
            state.current_time
            + abs(floor - current)
            * TRAVEL_TIME_PER_FLOOR
        )

        # Mandatory passenger drop-off
        for request in state.onboard_requests:

            if can_dropoff(request, floor):
                return floor

        # Compatible passenger pickup
        for request in state.requests:

            if can_pickup(
                request,
                floor,
                direction,
                arrival_time
            ):
                return floor

        # A new request becomes active
        new_arrivals = [
            request
            for request in state.requests
            if request.status == RequestStatus.WAITING
            and state.current_time
            < request.arrival_time
            <= arrival_time
        ]

        if new_arrivals:
            return floor

    return target
