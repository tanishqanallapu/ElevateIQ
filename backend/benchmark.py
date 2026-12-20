
import pandas as pd

from pathlib import Path
from time import perf_counter

from scenarios import get_scenarios
from simulator import simulate
from metrics import calculate_metrics


MODES = [
    "FIXED",
    "ADAPTIVE",
    "RULE_BASED",
    "AI"
]

RESULTS_DIR = Path("results/final")

RESULTS_DIR.mkdir(
    parents=True,
    exist_ok=True
)

scenarios = get_scenarios()

records = []
failures = []


# Run all scheduling approaches

for name, initial_state in scenarios.items():

    print("\n" + "=" * 55)
    print("SCENARIO:", name)
    print("=" * 55)

    for mode in MODES:

        print("Running:", mode, flush=True)

        start = perf_counter()

        try:

            result = simulate(
                initial_state,
                mode=mode
            )

            execution_time = (
                perf_counter() - start
            )

            if not result["completed"]:
                raise RuntimeError(
                    "Simulation incomplete"
                )

            metrics = calculate_metrics(result)

            metrics["scenario"] = name

            metrics["execution_time"] = round(
                execution_time, 4
            )

            metrics["simulation_completed"] = (
                result["completed"]
            )

            metrics["dynamic_interruptions"] = sum(
                1
                for event in result["history"]
                if event.get("replanned", False)
            )

            metrics["route"] = str(
                result["route"]
            )

            records.append(metrics)

            print(
                "Average wait:",
                metrics["average_waiting_time"],
                "| Max wait:",
                metrics["maximum_waiting_time"],
                "| Distance:",
                metrics["travel_distance"],
                "| API calls:",
                metrics["api_calls"]
            )

            print(
                "Execution time:",
                round(execution_time, 4),
                "seconds"
            )

            print("Status: PASSED")

        except Exception as error:

            failures.append({
                "scenario": name,
                "mode": mode,
                "error": str(error)
            })

            print("Status: FAILED")
            print("Error:", error)


# Save detailed results

df = pd.DataFrame(records)

df.to_csv(
    RESULTS_DIR / "benchmark_results.csv",
    index=False
)

pd.DataFrame(
    failures,
    columns=["scenario", "mode", "error"]
).to_csv(
    RESULTS_DIR / "failed_scenarios.csv",
    index=False
)


# Calculate aggregate performance

summary_columns = [
    "average_waiting_time",
    "maximum_waiting_time",
    "average_ride_time",
    "average_journey_time",
    "travel_distance",
    "direction_changes",
    "total_time",
    "completion_rate",
    "threshold_violations",
    "execution_time",
    "api_calls",
    "api_utilization",
    "dynamic_interruptions"
]

if df.empty:
    raise RuntimeError(
        "No successful benchmark runs"
    )

summary = (
    df.groupby("mode")[summary_columns]
    .mean()
    .reindex(MODES)
    .round(2)
)

summary.to_csv(
    RESULTS_DIR / "performance_summary.csv"
)


# Calculate scenario-wise improvements

comparison_metrics = [
    "average_waiting_time",
    "maximum_waiting_time",
    "average_ride_time",
    "average_journey_time",
    "travel_distance",
    "direction_changes",
    "total_time",
    "threshold_violations"
]

comparisons = []

comparison_pairs = [
    ("FIXED", "ADAPTIVE"),
    ("FIXED", "RULE_BASED"),
    ("FIXED", "AI"),
    ("ADAPTIVE", "RULE_BASED"),
    ("RULE_BASED", "AI")
]

for scenario in scenarios:

    scenario_data = df[
        df["scenario"] == scenario
    ]

    for baseline, proposed in comparison_pairs:

        old_rows = scenario_data[
            scenario_data["mode"] == baseline
        ]

        new_rows = scenario_data[
            scenario_data["mode"] == proposed
        ]

        if old_rows.empty or new_rows.empty:
            continue

        old = old_rows.iloc[0]
        new = new_rows.iloc[0]

        for metric in comparison_metrics:

            old_value = old[metric]
            new_value = new[metric]

            if old_value == 0:

                improvement = (
                    0.0
                    if new_value == 0
                    else None
                )

            else:

                improvement = round(
                    (old_value - new_value)
                    / old_value * 100,
                    2
                )

            if new_value < old_value:
                outcome = "BETTER"

            elif new_value > old_value:
                outcome = "WORSE"

            else:
                outcome = "EQUAL"

            comparisons.append({
                "scenario": scenario,
                "baseline": baseline,
                "proposed": proposed,
                "metric": metric,
                "baseline_value": old_value,
                "proposed_value": new_value,
                "improvement_percent": improvement,
                "outcome": outcome
            })


comparison_df = pd.DataFrame(comparisons)

comparison_df.to_csv(
    RESULTS_DIR / "improvement_results.csv",
    index=False
)


# API usage summary

api_summary = df.groupby("mode")[
    [
        "api_calls",
        "scheduling_actions",
        "ai_interventions"
    ]
].sum().reindex(MODES)

api_summary["api_utilization_percent"] = (
    api_summary["api_calls"]
    / api_summary["scheduling_actions"]
      .replace(0, float("nan"))
    * 100
).fillna(0).round(2)

api_summary.to_csv(
    RESULTS_DIR / "api_usage.csv"
)


# Display final benchmark

print("\n" + "=" * 60)
print("FINAL BENCHMARK SUMMARY")
print("=" * 60)

print("Expected runs:", len(scenarios) * len(MODES))
print("Successful runs:", len(records))
print("Failed runs:", len(failures))

print("\nPERFORMANCE COMPARISON")
print("=" * 60)

print(summary.T.to_string())

print("\nAPI USAGE")
print("=" * 60)

print(api_summary.T.to_string())


# Compare AI with deterministic scheduling

if not comparison_df.empty:

    ai_comparison = comparison_df[
        (comparison_df["baseline"] == "RULE_BASED")
        & (comparison_df["proposed"] == "AI")
    ]

    print("\nAI VS RULE-BASED")
    print("=" * 60)

    outcome_summary = pd.crosstab(
        ai_comparison["metric"],
        ai_comparison["outcome"]
    )

    print(outcome_summary.to_string())


print("\nResults saved in:", RESULTS_DIR)

if failures:

    print("\nFAILED SCENARIOS")

    for failure in failures:
        print(failure)

else:

    print("\nAll benchmark runs completed successfully!")
