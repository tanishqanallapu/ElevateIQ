
from models import (
    PassengerRequest,
    ElevatorState,
    Direction,
    RequestStatus
)

from adaptive_look import generate_candidates


p1 = PassengerRequest(
    request_id="P1",
    source=5,
    destination=0,
    arrival_time=65
)

p2 = PassengerRequest(
    request_id="P2",
    source=2,
    destination=0,
    arrival_time=0
)

state = ElevatorState(
    current_floor=3,
    direction=Direction.UP,
    current_time=70,
    requests=[p1, p2]
)

# Test 1: Empty elevator
print("TEST 1: Empty elevator\n")

candidates = generate_candidates(state)

for candidate in candidates:
    print("Strategy:", candidate["strategy"])
    print("Target floor:", candidate["floor"])
    print("Direction:", candidate["direction"].value)
    print()

assert any(
    c["floor"] == 5
    and c["direction"] == Direction.UP
    for c in candidates
)

assert any(
    c["floor"] == 2
    and c["direction"] == Direction.DOWN
    for c in candidates
)

print("Test 1 passed!")


# Test 2: Elevator has onboard passenger
print("\nTEST 2: Passenger onboard\n")

p3 = PassengerRequest(
    request_id="P3",
    source=1,
    destination=5,
    arrival_time=0,
    status=RequestStatus.ONBOARD,
    pickup_time=60
)

state.requests.append(p3)

candidates = generate_candidates(state)

for candidate in candidates:
    print("Strategy:", candidate["strategy"])
    print("Target floor:", candidate["floor"])
    print("Direction:", candidate["direction"].value)
    print()

assert len(candidates) > 0

assert all(
    c["direction"] == Direction.UP
    for c in candidates
)

print("Test 2 passed!")


# Test 3: No passenger requests
empty_state = ElevatorState()

assert generate_candidates(empty_state) == []

print("\nTest 3 passed!")

print("\nAll Adaptive LOOK tests passed!")
