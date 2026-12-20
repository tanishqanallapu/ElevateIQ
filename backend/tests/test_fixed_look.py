
from models import (
    PassengerRequest,
    ElevatorState,
    Direction,
    RequestStatus
)

from fixed_look import fixed_look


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
    current_floor=0,
    direction=Direction.IDLE,
    requests=[p1, p2]
)

# Test 1: Move towards highest pending floor
floor, direction = fixed_look(state)

assert floor == 5
assert direction == Direction.UP

print("Test 1 passed:", floor, direction.value)


# Test 2: Reverse at floor 5
state.current_floor = 5
state.direction = Direction.UP
state.current_time = 15

floor, direction = fixed_look(state)

assert floor == 5
assert direction == Direction.DOWN

print("Test 2 passed:", floor, direction.value)


# Test 3: P1 boards, elevator moves to floor 3
p1.status = RequestStatus.ONBOARD
p1.pickup_time = 15

state.direction = Direction.DOWN

floor, direction = fixed_look(state)

assert floor == 3
assert direction == Direction.DOWN

print("Test 3 passed:", floor, direction.value)


# Test 4: P2 boards at floor 3
state.current_floor = 3
state.current_time = 26

p2.status = RequestStatus.ONBOARD
p2.pickup_time = 26

floor, direction = fixed_look(state)

assert floor == 0
assert direction == Direction.DOWN

print("Test 4 passed:", floor, direction.value)


# Test 5: All passengers completed
state.current_floor = 0
state.current_time = 40

p1.status = RequestStatus.COMPLETED
p2.status = RequestStatus.COMPLETED

p1.dropoff_time = 40
p2.dropoff_time = 40

floor, direction = fixed_look(state)

assert floor is None
assert direction == Direction.IDLE

print("Test 5 passed: Elevator is idle")

print("\nAll Fixed LOOK tests passed!")
