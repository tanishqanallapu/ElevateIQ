
from models import (
    PassengerRequest,
    ElevatorState
)

from simulator import simulate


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


for mode in ["FIXED", "ADAPTIVE", "AI"]:

    print("\n" + "=" * 45)
    print("SIMULATION MODE:", mode)
    print("=" * 45)

    result = simulate(
        initial_state,
        mode=mode
    )

    for event in result["history"]:

        if event["event"] == "NEW_REQUEST":

            print(
                "New request at:",
                event["time"], "seconds"
            )

            continue

        print(
            "Time:", event["time"],
            "| Floor:", event["floor"],
            "| Direction:", event["direction"]
        )

        print("Picked:", event["picked"])
        print("Dropped:", event["dropped"])
        print("Strategy:", event["strategy"])
        print("Profile:", event["profile"])
        print("-" * 30)

    state = result["state"]

    print("\nFINAL RESULTS")

    print("Route:", result["route"])

    print(
        "Total distance:",
        state.distance_travelled
    )

    print(
        "Direction changes:",
        state.direction_changes
    )

    print(
        "Total time:",
        state.current_time
    )

    print(
        "Completed passengers:",
        len(state.completed_requests)
    )

    print(
        "All requests completed:",
        result["completed"]
    )

    assert result["completed"]

    print("\nPASSENGER DETAILS")

    for request in state.requests:

        print(
            request.request_id,
            "| Waiting time:",
            request.pickup_time - request.arrival_time,
            "| Pickup:", request.pickup_time,
            "| Dropoff:", request.dropoff_time
        )


assert initial_state.current_floor == 0
assert initial_state.current_time == 0
assert len(initial_state.completed_requests) == 0

print("\nAll simulator tests passed!")
