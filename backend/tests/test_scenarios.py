
from scenarios import get_scenarios
from simulator import simulate
from metrics import calculate_metrics
from models import RequestStatus
from config import MIN_FLOOR, MAX_FLOOR


scenarios = get_scenarios()

passed = 0
failed = 0
failures = []

for name, initial_state in scenarios.items():

    original = initial_state.model_dump()

    for mode in ["FIXED", "ADAPTIVE", "RULE_BASED"]:

        print("\n" + "=" * 50)
        print("Scenario:", name)
        print("Mode:", mode)

        try:

            result = simulate(
                initial_state,
                mode=mode
            )

            metrics = calculate_metrics(result)

            # All requests must be completed
            assert result["completed"], (
                "Simulation incomplete"
            )

            # Original input must remain unchanged
            assert initial_state.model_dump() == original

            # All passengers must have valid timestamps
            for request in result["state"].requests:

                assert request.status == RequestStatus.COMPLETED

                assert request.pickup_time is not None

                assert request.dropoff_time is not None

                assert (
                    request.arrival_time
                    <= request.pickup_time
                    <= request.dropoff_time
                )

            # Elevator must remain within building limits
            for floor in result["route"]:

                assert MIN_FLOOR <= floor <= MAX_FLOOR

            # Check chronological event order
            previous_time = initial_state.current_time

            for event in result["history"]:

                assert event["time"] >= previous_time

                previous_time = event["time"]

            # Verify completion rate
            assert metrics["completion_rate"] == 100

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
                "Direction changes:",
                metrics["direction_changes"]
            )

            print(
                "Threshold violations:",
                metrics["threshold_violations"]
            )

            print("RESULT: PASSED")

            passed += 1

        except Exception as error:

            failed += 1

            failures.append({
                "scenario": name,
                "mode": mode,
                "error": str(error)
            })

            print("RESULT: FAILED")
            print("Error:", error)


print("\n" + "=" * 50)
print("FINAL TEST SUMMARY")
print("=" * 50)

print("Total tests:", passed + failed)
print("Passed:", passed)
print("Failed:", failed)

if failures:

    print("\nFAILED SCENARIOS")

    for failure in failures:

        print(failure)

else:

    print("\nAll scenario tests passed!")

assert failed == 0, "Some scenario tests failed"
