
from models import (
    PassengerRequest,
    ElevatorState,
    Direction
)

from simulator import simulate
from metrics import calculate_metrics


initial_state = ElevatorState(
    current_floor=0,
    direction=Direction.IDLE,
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
        ),
        PassengerRequest(
            request_id="P3",
            source=4,
            destination=0,
            arrival_time=12
        )
    ]
)

original = initial_state.model_dump()

for mode in ["FIXED", "ADAPTIVE", "AI"]:

    print("\n" + "=" * 45)
    print("MODE:", mode)
    print("=" * 45)

    result = simulate(initial_state, mode=mode)

    replanning_count = 0

    for event in result["history"]:

        if event.get("event") != "SCHEDULING_ACTION":
            continue

        print(
            "Time:", event["time"],
            "| Floor:", event["floor"],
            "| Direction:", event["direction"]
        )

        if event.get("replanned", False):

            replanning_count += 1

            print("Dynamic replanning detected!")

            print(
                "Original target:",
                event["planned_floor"]
            )

            print(
                "Updated target:",
                event["floor"]
            )

        print("Picked:", event["picked"])
        print("Dropped:", event["dropped"])
        print("-" * 30)

    metrics = calculate_metrics(result)

    print("\nFINAL RESULTS")

    print("Route:", result["route"])

    print(
        "Average waiting time:",
        metrics["average_waiting_time"]
    )

    print(
        "Maximum waiting time:",
        metrics["maximum_waiting_time"]
    )

    print(
        "Travel distance:",
        metrics["travel_distance"]
    )

    print(
        "Dynamic interruptions:",
        replanning_count
    )

    print(
        "API calls:",
        metrics["api_calls"]
    )

    print(
        "All passengers completed:",
        result["completed"]
    )

    assert result["completed"]

    assert len(
        result["state"].completed_requests
    ) == 3

    assert replanning_count > 0

    assert initial_state.model_dump() == original

    for request in result["state"].requests:

        assert (
            request.arrival_time
            <= request.pickup_time
            <= request.dropoff_time
        )

        if request.request_id == "P2":

            assert request.pickup_time == 6


print("\nAll dynamic integration tests passed!")
