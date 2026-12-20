
from models import (
    PassengerRequest,
    ElevatorState,
    Direction
)

from agent import run_agent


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

print("Analyzing elevator conditions...\n")

result = run_agent(state)
print("AI invoked:", result["ai_used"])

print(
    "Decision source:",
    result["decision_source"]
)

print("AI DECISION")
print("-" * 40)

print("Selected profile:", result["profile"])
print("Reason:", result["reason"])
print("Weights:", result["weights"])
print("Fallback used:", result["fallback"])

print("\nROUTE COMPARISON")
print("-" * 40)

for candidate in result["candidates"]:

    print("Strategy:", candidate["strategy"])
    print("Route:", candidate["route"])
    print("Cost:", candidate["cost"])
    print()

best = result["best"]

if best:

    print("FINAL SCHEDULING DECISION")
    print("-" * 40)

    print("Strategy:", best["strategy"])
    print("Next floor:", best["floor"])
    print("Direction:", best["direction"].value)
    print("Projected route:", best["route"])
    print("Cost:", best["cost"])

else:
    print("No feasible scheduling action")

print("\nAgent execution completed!")
