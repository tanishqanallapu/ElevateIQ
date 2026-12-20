
from models import (
    PassengerRequest,
    ElevatorState,
    Direction,
    RequestStatus
)

from rules import (
    is_valid_floor,
    can_pickup,
    can_dropoff,
    can_reverse,
    validate_route_floors,
    validate_state,
    get_pending_floors
)


p1 = PassengerRequest(
    request_id="P1",
    source=5,
    destination=0
)

p2 = PassengerRequest(
    request_id="P2",
    source=3,
    destination=0
)

state = ElevatorState(
    current_floor=3,
    current_time=10,
    requests=[p1, p2]
)

assert is_valid_floor(5)
assert not is_valid_floor(8)

assert can_pickup(p2, 3, Direction.DOWN, 10)
assert not can_pickup(p2, 3, Direction.UP, 10)

assert not can_dropoff(p2, 0)

assert validate_route_floors([3, 5, 0])
assert not validate_route_floors([3, 8, 0])

assert get_pending_floors(state) == [3, 5]

valid, message = validate_state(state)
assert valid, message

# Simulate passenger P2 boarding
p2.status = RequestStatus.ONBOARD
p2.pickup_time = 10

assert can_dropoff(p2, 0)
assert can_reverse(state, Direction.DOWN)
assert not can_reverse(state, Direction.UP)

print("All rule engine tests passed successfully!")
