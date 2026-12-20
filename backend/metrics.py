
import pandas as pd

from statistics import mean, pstdev

from config import MAX_WAIT_TIME
from models import RequestStatus


def calculate_metrics(result):

    state = result["state"]
    duration = (
    state.current_time
    - result.get("initial_time", 0)
)

    total_requests = len(state.requests)

    completed = state.completed_requests

    waiting_times = [
        r.pickup_time - r.arrival_time
        for r in state.requests
        if r.pickup_time is not None
    ]

    ride_times = [
        r.dropoff_time - r.pickup_time
        for r in completed
    ]

    journey_times = [
        r.dropoff_time - r.arrival_time
        for r in completed
    ]

    avg_wait = mean(waiting_times) if waiting_times else 0

    max_wait = max(waiting_times, default=0)

    avg_ride = mean(ride_times) if ride_times else 0

    avg_journey = (
        mean(journey_times)
        if journey_times else 0
    )

    wait_deviation = (
        pstdev(waiting_times)
        if len(waiting_times) > 1 else 0
    )

    # Count passengers exceeding waiting threshold
    violations = sum(
        1 for r in state.requests
        if r.arrival_time <= state.current_time
        and r.waiting_time(state.current_time) > MAX_WAIT_TIME
    )

    completion_rate = (
        len(completed) / total_requests * 100
        if total_requests else 100
    )

    throughput = (
    len(completed) * 60 / duration
    if duration > 0 else 0
    )

    # Count AI guardrail and fallback events
    interventions = sum(
        1 for event in result["history"]
        if event.get("fallback", False)
    )

    api_calls = sum(
    1 for event in result["history"]
    if event.get("ai_used", False)
    )

    scheduling_actions = sum(
    1 for event in result["history"]
    if event.get("event") == "SCHEDULING_ACTION"
    )

    api_utilization = (
    api_calls / scheduling_actions * 100
    if scheduling_actions else 0
    )

    return {
        "mode": result["mode"],
        "total_requests": total_requests,
        "completed_requests": len(completed),
        "average_waiting_time": round(avg_wait, 2),
        "maximum_waiting_time": round(max_wait, 2),
        "average_ride_time": round(avg_ride, 2),
        "average_journey_time": round(avg_journey, 2),
        "waiting_time_deviation": round(wait_deviation, 2),
        "travel_distance": state.distance_travelled,
        "direction_changes": state.direction_changes,
        "total_time": round(duration, 2),
        "completion_rate": round(completion_rate, 2),
        "threshold_violations": violations,
        "throughput": round(throughput, 2),
        "ai_interventions": interventions,
        "api_calls": api_calls,
        "scheduling_actions": scheduling_actions,
        "api_utilization": round(api_utilization, 2)
    }


def passenger_details(result):

    state = result["state"]

    rows = []

    for request in state.requests:

        waiting_time = None
        ride_time = None
        journey_time = None

        if request.pickup_time is not None:

            waiting_time = (
                request.pickup_time
                - request.arrival_time
            )

        elif request.arrival_time <= state.current_time:

            waiting_time = request.waiting_time(
                state.current_time
            )

        if request.status == RequestStatus.COMPLETED:

            ride_time = (
                request.dropoff_time
                - request.pickup_time
            )

            journey_time = (
                request.dropoff_time
                - request.arrival_time
            )

        rows.append({
            "Passenger": request.request_id,
            "Source": request.source,
            "Destination": request.destination,
            "Arrival Time": request.arrival_time,
            "Pickup Time": request.pickup_time,
            "Dropoff Time": request.dropoff_time,
            "Waiting Time": waiting_time,
            "Ride Time": ride_time,
            "Journey Time": journey_time,
            "Status": request.status.value
        })

    return pd.DataFrame(rows)


def compare_results(results):

    rows = [
        calculate_metrics(result)
        for result in results
    ]

    return pd.DataFrame(rows)


def calculate_improvement(baseline, proposed):

    metrics = [
        "average_waiting_time",
        "maximum_waiting_time",
        "average_ride_time",
        "average_journey_time",
        "waiting_time_deviation",
        "travel_distance",
        "direction_changes",
        "total_time",
        "threshold_violations"
    ]

    improvement = {}

    for metric in metrics:

        old_value = baseline[metric]
        new_value = proposed[metric]

        if old_value == 0:

            improvement[metric] = (
                0.0 if new_value == 0 else None
            )

        else:

            percentage = (
                (old_value - new_value)
                / old_value
            ) * 100

            improvement[metric] = round(
                percentage, 2
            )

    return improvement
