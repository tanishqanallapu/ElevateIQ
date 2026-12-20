
from models import PassengerRequest, ElevatorState

p1 = PassengerRequest(
    request_id="P1",
    source=5,
    destination=0,
    arrival_time=0
)

p2 = PassengerRequest(
    request_id="P2",
    source=3,
    destination=0,
    arrival_time=0
)

elevator = ElevatorState(
    current_floor=0,
    current_time=10,
    requests=[p1, p2]
)

print("Current floor:", elevator.current_floor)
print("Direction:", elevator.direction.value)
print("Waiting passengers:", len(elevator.waiting_requests))

for p in elevator.waiting_requests:
    print("\nPassenger:", p.request_id)
    print("Source:", p.source)
    print("Destination:", p.destination)
    print("Direction:", p.direction.value)
    print("Waiting time:", p.waiting_time(elevator.current_time))
