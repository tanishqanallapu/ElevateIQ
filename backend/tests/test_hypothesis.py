import pytest

from hypothesis import given, settings, strategies as st
from models import PassengerRequest, ElevatorState, Direction
from simulator import simulate
from config import MIN_FLOOR, MAX_FLOOR


@st.composite
def elevator_scenarios(draw):

    count = draw(st.integers(min_value=0, max_value=10))

    requests = []

    for i in range(count):

        source = draw(st.integers(MIN_FLOOR, MAX_FLOOR))

        destination = draw(
            st.sampled_from([
                f for f in range(MIN_FLOOR, MAX_FLOOR + 1)
                if f != source
            ])
        )

        arrival = draw(st.integers(0, 120))

        requests.append(
            PassengerRequest(
                request_id=f"P{i+1}",
                source=source,
                destination=destination,
                arrival_time=arrival
            )
        )

    return ElevatorState(
        current_floor=draw(
            st.integers(MIN_FLOOR, MAX_FLOOR)
        ),
        requests=requests
    )


@pytest.mark.parametrize(
    "mode", ["FIXED", "ADAPTIVE", "RULE_BASED"]
)
@settings(max_examples=1500, deadline=None)
@given(initial_state=elevator_scenarios())
def test_random_scenarios(mode, initial_state):

    original = initial_state.model_dump()

    result = simulate(
        initial_state,
        mode=mode,
        max_steps=500
    )

    state = result["state"]

    # All passengers must complete their journey
    assert result["completed"]

    assert len(state.completed_requests) == len(
        initial_state.requests
    )

    # Elevator must stay within building limits
    for floor in result["route"]:
        assert MIN_FLOOR <= floor <= MAX_FLOOR

    # Validate passenger timings
    for request in state.requests:

        assert request.pickup_time is not None
        assert request.dropoff_time is not None

        assert request.pickup_time >= request.arrival_time
        assert request.dropoff_time >= request.pickup_time

    # Validate elevator metrics
    assert state.distance_travelled >= 0
    assert state.direction_changes >= 0

    # Elevator should stop after completing requests
    assert state.direction == Direction.IDLE

    # Original input must remain unchanged
    assert initial_state.model_dump() == original

    # No passengers means no unnecessary movement
    if not initial_state.requests:
        assert state.distance_travelled == 0
        assert state.current_floor == initial_state.current_floor