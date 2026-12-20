
from models import (
    PassengerRequest,
    ElevatorState,
    Direction
)

from optimizer import optimize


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

original_state = state.model_dump()

best, results = optimize(state)

print("CANDIDATE ROUTE COMPARISON")
print("-" * 40)

for result in results:

    print("Strategy:", result["strategy"])
    print("Route:", result["route"])

    print(
        "Average waiting time:",
        result["waiting_time"]
    )

    print(
        "Travel distance:",
        result["travel_distance"]
    )

    print(
        "Direction changes:",
        result["direction_changes"]
    )

    print(
        "Maximum waiting time:",
        result["fairness"]
    )

    print("Cost:", result["cost"])
    print("-" * 40)

assert best is not None
assert len(results) >= 1
assert best in results
assert best["cost"] == min(r["cost"] for r in results)

assert state.model_dump() == original_state

print("\nBEST DECISION")
print("Strategy:", best["strategy"])
print("Next floor:", best["floor"])
print("Direction:", best["direction"].value)
print("Projected route:", best["route"])
print("Cost:", best["cost"])

print("\nOptimizer tests passed!")
