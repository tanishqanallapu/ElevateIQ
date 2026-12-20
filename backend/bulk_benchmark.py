import random
import pandas as pd
import matplotlib.pyplot as plt

from pathlib import Path
from time import perf_counter
from models import PassengerRequest, ElevatorState
from simulator import simulate
from metrics import calculate_metrics

random.seed(42)

TOTAL_SCENARIOS = 1500

MODES = ["FIXED", "ADAPTIVE", "RULE_BASED"]

folder = Path("results/bulk_testing")
folder.mkdir(parents=True, exist_ok=True)

records = []
failures = []
inputs = []

for i in range(1, TOTAL_SCENARIOS + 1):

    requests = []

    count = random.randint(1, 10)
    initial_floor = random.randint(0, 5)

    for j in range(count):

        source, destination = random.sample(range(6), 2)
        arrival = random.randint(0, 120)

        requests.append(
            PassengerRequest(
                request_id=f"P{j+1}",
                source=source,
                destination=destination,
                arrival_time=arrival
            )
        )

        inputs.append({
            "scenario": i,
            "initial_floor": initial_floor,
            "passenger": f"P{j+1}",
            "source": source,
            "destination": destination,
            "arrival_time": arrival
        })

    initial_state = ElevatorState(
        current_floor=initial_floor,
        requests=requests
    )

    for mode in MODES:

        start = perf_counter()

        try:

            result = simulate(initial_state, mode=mode)

            elapsed = perf_counter() - start

            assert result["completed"], "Incomplete simulation"

            state = result["state"]

            for request in state.requests:
                assert request.pickup_time >= request.arrival_time
                assert request.dropoff_time >= request.pickup_time

            assert all(0 <= f <= 5 for f in result["route"])

            metrics = calculate_metrics(result)

            metrics["scenario"] = i
            metrics["mode"] = mode
            metrics["passenger_count"] = count
            metrics["initial_floor"] = initial_floor
            metrics["execution_time"] = round(elapsed, 6)
            metrics["route"] = str(result["route"])
            metrics["status"] = "PASSED"

            records.append(metrics)

        except Exception as e:

            failures.append({
                "scenario": i,
                "mode": mode,
                "error": str(e)
            })

    if i % 100 == 0:
        print(
            f"Completed {i}/{TOTAL_SCENARIOS} scenarios",
            flush=True
        )

df = pd.DataFrame(records)

failed = pd.DataFrame(
    failures,
    columns=["scenario", "mode", "error"]
)

df.to_csv(folder / "detailed_results.csv", index=False)
failed.to_csv(folder / "failed_cases.csv", index=False)

if df.empty:
    raise RuntimeError("No successful simulations")

columns = [
    "average_waiting_time",
    "maximum_waiting_time",
    "average_ride_time",
    "average_journey_time",
    "travel_distance",
    "direction_changes",
    "total_time",
    "completion_rate",
    "execution_time"
]

# Compare only scenarios completed by all three modes
counts = df.groupby("scenario")["mode"].nunique()
common = counts[counts == len(MODES)].index

paired = df[df["scenario"].isin(common)]

summary = (
    paired.groupby("mode")[columns]
    .mean()
    .reindex(MODES)
    .round(4)
)

test_summary = pd.DataFrame({
    "mode": MODES,
    "attempted": [TOTAL_SCENARIOS] * 3,
    "passed": [
        len(df[df["mode"] == mode])
        for mode in MODES
    ],
    "failed": [
        len(failed[failed["mode"] == mode])
        for mode in MODES
    ]
})

test_summary["success_rate"] = (
    test_summary["passed"] /
    test_summary["attempted"] * 100
)

with pd.ExcelWriter(
    folder / "bulk_testing_report.xlsx",
    engine="openpyxl"
) as writer:

    test_summary.to_excel(
        writer, sheet_name="Test Summary", index=False
    )

    summary.to_excel(
        writer, sheet_name="Performance Summary"
    )

    df.to_excel(
        writer, sheet_name="Detailed Results", index=False
    )

    failed.to_excel(
        writer, sheet_name="Failed Cases", index=False
    )

    pd.DataFrame(inputs).to_excel(
        writer, sheet_name="Generated Inputs", index=False
    )

summary.to_csv(folder / "performance_summary.csv")

graphs = {
    "average_waiting_time": "Average Waiting Time (seconds)",
    "maximum_waiting_time": "Maximum Waiting Time (seconds)",
    "travel_distance": "Travel Distance (floors)",
    "direction_changes": "Direction Changes",
    "average_journey_time": "Average Journey Time (seconds)",
    "execution_time": "Execution Time (seconds)"
}

if not paired.empty:

    for metric, title in graphs.items():

        plt.figure(figsize=(7, 5))

        bars = plt.bar(
            summary.index,
            summary[metric]
        )

        plt.bar_label(bars, fmt="%.3f", padding=3)

        plt.title(title)
        plt.ylabel(title)
        plt.xlabel("Scheduling Mode")
        plt.margins(y=0.15)
        plt.tight_layout()

        plt.savefig(
            folder / f"{metric}.png",
            dpi=300
        )

        plt.close()

print("\nFINAL TEST SUMMARY")
print(test_summary.to_string(index=False))

print("\nMATCHED SCENARIOS:", len(common))

print("\nPERFORMANCE COMPARISON")
print(summary.to_string())

print("\nTotal attempted:", TOTAL_SCENARIOS * len(MODES))
print("Total passed:", len(records))
print("Total failed:", len(failures))

print("\nReports saved in:", folder)