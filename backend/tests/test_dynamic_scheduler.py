
from models import (
    PassengerRequest,
    ElevatorState,
    Direction
)

from dynamic_scheduler import get_dynamic_target


# Test 1: New request during movement

state = ElevatorState(
    current_floor=0,
    direction=Direction.UP,
    current_time=0,
    requests=[
        PassengerRequest(
            request_id="P1",
            source=5,
            destination=0,
            arrival_time=0
        ),
        PassengerRequest(
            request_id="P2",
            source=2,
            destination=4,
            arrival_time=5
        )
    ]
)

target = get_dynamic_target(
    state, 5, Direction.UP
)

print("TEST 1: Dynamic arrival")
print("Original target:", 5)
print("Updated target:", target)

assert target == 2


# Test 2: No new requests

state = ElevatorState(
    current_floor=0,
    direction=Direction.UP,
    current_time=0,
    requests=[
        PassengerRequest(
            request_id="P1",
            source=5,
            destination=0,
            arrival_time=0
        )
    ]
)

target = get_dynamic_target(
    state, 5, Direction.UP
)

print("\nTEST 2: Uninterrupted movement")
print("Original target:", 5)
print("Updated target:", target)

assert target == 5


# Test 3: Compatible intermediate pickup

state = ElevatorState(
    current_floor=0,
    direction=Direction.UP,
    current_time=0,
    requests=[
        PassengerRequest(
            request_id="P1",
            source=3,
            destination=5,
            arrival_time=0
        )
    ]
)

target = get_dynamic_target(
    state, 5, Direction.UP
)

print("\nTEST 3: Intermediate pickup")
print("Original target:", 5)
print("Updated target:", target)

assert target == 3


# Test 4: Opposite-direction passenger

state = ElevatorState(
    current_floor=0,
    direction=Direction.UP,
    current_time=0,
    requests=[
        PassengerRequest(
            request_id="P1",
            source=3,
            destination=0,
            arrival_time=0
        )
    ]
)

target = get_dynamic_target(
    state, 5, Direction.UP
)

print("\nTEST 4: Opposite direction")
print("Original target:", 5)
print("Updated target:", target)

assert target == 5

print("\nAll dynamic scheduler tests passed!")
