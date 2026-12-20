
from models import PassengerRequest, ElevatorState

from simulator import simulate

from metrics import (
    calculate_metrics,
    passenger_details,
    compare_results,
    calculate_improvement
)


requests = [

    PassengerRequest(
        request_id="P1",
        source=5,
        destination=0,
        arrival_time=0
    ),

    PassengerRequest(
        request_id="P2",
        source=3,
        destination=0,
        arrival_time=0
    ),

    PassengerRequest(
        request_id="P3",
        source=2,
        destination=4,
        arrival_time=10
    ),

    PassengerRequest(
        request_id="P4",
        source=1,
        destination=5,
        arrival_time=20
    )
]


initial_state = ElevatorState(
    current_floor=0,
    requests=requests
)


fixed_result = simulate(
    initial_state,
    mode="FIXED"
)

adaptive_result = simulate(
    initial_state,
    mode="ADAPTIVE"
)

ai_result = simulate(
    initial_state,
    mode="AI"
)


fixed_metrics = calculate_metrics(fixed_result)

ai_metrics = calculate_metrics(ai_result)


print("\nPERFORMANCE COMPARISON")
print("=" * 50)

comparison = compare_results([
    fixed_result,
    adaptive_result,
    ai_result
])

print(
    comparison.set_index("mode").T.to_string()
)


print("\nAI PASSENGER DETAILS")
print("=" * 50)

print(
    passenger_details(ai_result).to_string(
        index=False
    )
)


print("\nAI IMPROVEMENT OVER FIXED LOOK")
print("=" * 50)

improvement = calculate_improvement(
    fixed_metrics,
    ai_metrics
)

for metric, value in improvement.items():

    if value is None:
        print(metric, ": N/A")
    else:
        print(metric, ":", value, "%")


# Validate known baseline results
assert fixed_metrics["average_waiting_time"] == 28.75

assert fixed_metrics["maximum_waiting_time"] == 46

assert fixed_metrics["average_ride_time"] == 19.25

assert fixed_metrics["average_journey_time"] == 48

assert fixed_metrics["travel_distance"] == 15

assert fixed_metrics["total_time"] == 80

assert fixed_metrics["completion_rate"] == 100

assert fixed_metrics["completed_requests"] == 4


print("\nAll metrics tests passed!")
