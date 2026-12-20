
from models import (
    PassengerRequest,
    ElevatorState,
    Direction
)


def create_state(
    data,
    floor=0,
    direction=Direction.IDLE,
    current_time=0
):

    requests = []

    for i, (source, destination, arrival) in enumerate(data):

        requests.append(
            PassengerRequest(
                request_id=f"P{i + 1}",
                source=source,
                destination=destination,
                arrival_time=arrival
            )
        )

    return ElevatorState(
        current_floor=floor,
        direction=direction,
        current_time=current_time,
        requests=requests
    )


def get_scenarios():

    return {

        # 1. Basic single passenger
        "Single Passenger": create_state([
            (3, 0, 0)
        ]),

        # 2. All requests arrive simultaneously
        "Simultaneous Requests": create_state([
            (5, 0, 0),
            (3, 0, 0),
            (2, 4, 0),
            (1, 5, 0)
        ]),

        # 3. Passengers travelling in both directions
        "Mixed Directions": create_state([
            (1, 5, 0),
            (2, 0, 0),
            (4, 1, 0),
            (3, 5, 0),
            (5, 2, 0)
        ]),

        # 4. Requests arriving at different times
        "Dynamic Arrivals": create_state([
            (5, 0, 0),
            (3, 0, 0),
            (2, 4, 10),
            (1, 5, 20)
        ]),

        # 5. Passengers moving upwards from ground
        "Morning Rush": create_state([
            (0, 1, 0),
            (0, 2, 0),
            (0, 3, 0),
            (0, 4, 0),
            (0, 5, 0),
            (0, 5, 5)
        ]),

        # 6. Passengers returning to ground
        "Evening Rush": create_state([
            (5, 0, 0),
            (4, 0, 0),
            (3, 0, 0),
            (2, 0, 0),
            (1, 0, 0)
        ]),

        # 7. Existing long-waiting passenger
        "Long Waiting": create_state([
            (2, 0, 0),
            (5, 0, 65),
            (4, 1, 68)
        ],
            floor=3,
            direction=Direction.UP,
            current_time=70
        ),

        # 8. Heavy mixed traffic
        "Heavy Traffic": create_state([
            (0, 5, 0),
            (1, 4, 0),
            (2, 0, 0),
            (3, 5, 0),
            (4, 0, 0),
            (5, 1, 0),
            (2, 5, 8),
            (3, 0, 12),
            (0, 4, 18),
            (5, 2, 25)
        ]),

        # 9. Requests at elevator's current floor
        "Current Floor Requests": create_state([
            (3, 5, 0),
            (3, 0, 0),
            (4, 1, 0)
        ],
            floor=3
        ),

        # 10. Requests arrive after idle period
        "Delayed Arrivals": create_state([
            (2, 5, 15),
            (4, 0, 40)
        ]),

        # 11. No passengers
        "Empty Requests": create_state([]),

        # 12. Alternative direction may be beneficial
        "Early Reversal": create_state([
            (5, 0, 0),
            (2, 0, 0),
            (1, 0, 0)
        ],
            floor=3,
            direction=Direction.UP
        )
    }
