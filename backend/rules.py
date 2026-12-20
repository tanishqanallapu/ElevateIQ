
from config import MIN_FLOOR, MAX_FLOOR
from models import Direction, RequestStatus


def is_valid_floor(floor):
    return MIN_FLOOR <= floor <= MAX_FLOOR


def get_direction(current_floor, target_floor):
    if target_floor > current_floor:
        return Direction.UP

    if target_floor < current_floor:
        return Direction.DOWN

    return Direction.IDLE


def can_pickup(request, floor, direction, current_time):
    return (
        request.status == RequestStatus.WAITING
        and request.source == floor
        and request.arrival_time <= current_time
        and (
            direction == Direction.IDLE
            or request.direction == direction
        )
    )


def can_dropoff(request, floor):
    return (
        request.status == RequestStatus.ONBOARD
        and request.destination == floor
    )


def can_reverse(state, new_direction):
    if new_direction == Direction.IDLE:
        return not state.onboard_requests

    for request in state.onboard_requests:
        required_direction = get_direction(
            state.current_floor,
            request.destination
        )

        if required_direction not in (
            new_direction, Direction.IDLE
        ):
            return False

    return True


def validate_route_floors(route):
    for floor in route:
        if not is_valid_floor(floor):
            return False

    return True


def get_pending_floors(state):
    floors = set()

    for request in state.waiting_requests:
        floors.add(request.source)

    for request in state.onboard_requests:
        floors.add(request.destination)

    return sorted(floors)


def validate_state(state):
    if not is_valid_floor(state.current_floor):
        return False, "Invalid elevator floor"

    ids = set()

    for request in state.requests:

        if request.request_id in ids:
            return False, "Duplicate request ID"

        ids.add(request.request_id)

        if not is_valid_floor(request.source):
            return False, "Invalid source floor"

        if not is_valid_floor(request.destination):
            return False, "Invalid destination floor"

        if request.source == request.destination:
            return False, "Source equals destination"

        if request.status == RequestStatus.WAITING:
            if (
                request.pickup_time is not None
                or request.dropoff_time is not None
            ):
                return False, "Invalid waiting request"

        elif request.status == RequestStatus.ONBOARD:
            if request.pickup_time is None:
                return False, "Missing pickup time"

            if request.dropoff_time is not None:
                return False, "Invalid onboard request"

        elif request.status == RequestStatus.COMPLETED:
            if (
                request.pickup_time is None
                or request.dropoff_time is None
            ):
                return False, "Missing service timestamps"

        if request.pickup_time is not None:
            if not (
                request.arrival_time
                <= request.pickup_time
                <= state.current_time
            ):
                return False, "Invalid pickup time"

        if request.dropoff_time is not None:
            if not (
                request.pickup_time
                <= request.dropoff_time
                <= state.current_time
            ):
                return False, "Invalid dropoff time"

    return True, "Valid elevator state"
