
from models import (
    PassengerRequest,
    ElevatorState,
    Direction,
    RequestStatus
)

from config import WEIGHT_PROFILES

from route_planner import beam_search


requests = [

    PassengerRequest(
        request_id="P1",
        source=5,
        destination=0,
        arrival_time=65
    ),

    PassengerRequest(
        request_id="P2",
        source=2,
        destination=0,
        arrival_time=0
    )
]


state = ElevatorState(
    current_floor=3,
    direction=Direction.UP,
    current_time=70,
    requests=requests
)


original = state.model_dump()

weights = WEIGHT_PROFILES["LONG_WAITING"]

print("Exploring alternative routes...\n")

routes = beam_search(state, weights)

print("Completed candidate routes:", len(routes))


for i, candidate in enumerate(routes[:5], start=1):

    final_state = candidate["state"]

    print("\nCANDIDATE", i)
    print("-" * 40)

    print("Route:", candidate["route"])

    print("Cost:", round(candidate["cost"], 4))

    print(
        "Distance:",
        final_state.distance_travelled
    )

    print(
        "Direction changes:",
        final_state.direction_changes
    )

    print(
        "Completion time:",
        final_state.current_time - state.current_time
    )

    print("Passenger waiting times:")

    for request in final_state.requests:

        print(
            request.request_id,
            ":",
            request.pickup_time - request.arrival_time
        )


assert len(routes) > 0

for candidate in routes:

    assert all(
        r.status == RequestStatus.COMPLETED
        for r in candidate["state"].requests
    )

assert state.model_dump() == original

print("\nAll route planner tests passed!")
