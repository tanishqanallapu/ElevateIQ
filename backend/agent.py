
import json

from typing import TypedDict

from dotenv import load_dotenv
from openai import OpenAI
from langgraph.graph import StateGraph, START, END

from config import (
    MODEL_NAME,
    API_TIMEOUT,
    MAX_WAIT_TIME,
    WEIGHT_PROFILES
)

from models import ElevatorState
from optimizer import optimize
from route_planner import feasible_actions
from rules import validate_state


load_dotenv()


class AgentState(TypedDict, total=False):

    elevator: ElevatorState
    profile: str
    reason: str
    weights: dict
    best: dict | None
    candidates: list
    actions: list
    fallback: bool
    ai_used: bool
    decision_source: str
    profile_results: dict
    needs_ai: bool


def default_profile(elevator):

    waiting = elevator.waiting_requests

    maximum_wait = max(
        (
            r.waiting_time(elevator.current_time)
            for r in waiting
        ),
        default=0
    )

    if maximum_wait >= MAX_WAIT_TIME:
        return "LONG_WAITING"

    if len(waiting) >= 4:
        return "PEAK_TRAFFIC"

    if len(waiting) <= 1:
        return "LOW_TRAFFIC"

    return "NORMAL"



def check_complexity(state):

    elevator = state["elevator"]

    actions = [
        {
            "floor": floor,
            "direction": direction,
            "strategy": "Feasible scheduling action"
        }
        for floor, direction in feasible_actions(elevator)
    ]

    if len(actions) <= 1:
        return {
            "actions": actions,
            "profile_results": {},
            "needs_ai": False
        }

    profile_results = {}
    unique_actions = set()

    for profile, weights in WEIGHT_PROFILES.items():

        best, candidates = optimize(
            elevator,
            weights=weights,
            candidates=actions
        )

        profile_results[profile] = {
            "best": best,
            "candidates": candidates
        }

        if best is not None:

            unique_actions.add((
                best["floor"],
                best["direction"]
            ))

    return {
        "actions": actions,
        "profile_results": profile_results,
        "needs_ai": len(unique_actions) > 1
    }



def select_path(state):

    if state["needs_ai"]:
        return "analyze"

    return "deterministic"


def deterministic_decision(state):

    if len(state["actions"]) <= 1:
        reason = "No competing scheduling actions"
    else:
        reason = "Scheduling profiles agree on the next action"

    return {
        "profile": default_profile(state["elevator"]),
        "reason": reason,
        "fallback": False,
        "ai_used": False,
        "decision_source": "RULE_BASED"
    }

def analyze_state(state):

    elevator = state["elevator"]

    waiting = elevator.waiting_requests
    onboard = elevator.onboard_requests

    waiting_times = [
        r.waiting_time(elevator.current_time)
        for r in waiting
    ]

    context = {
        "current_floor": elevator.current_floor,
        "direction": elevator.direction.value,
        "current_time": elevator.current_time,
        "waiting_count": len(waiting),
        "onboard_count": len(onboard),

        "average_waiting_time": (
            sum(waiting_times) / len(waiting_times)
            if waiting_times else 0
        ),

        "maximum_waiting_time": max(
            waiting_times, default=0
        ),

        "waiting_threshold": MAX_WAIT_TIME,

        "requests": [
            {
                "source": r.source,
                "destination": r.destination,
                "waiting_time": r.waiting_time(
                    elevator.current_time
                )
            }
            for r in waiting
        ],

        "available_actions": [
            {
                "floor": action["floor"],
                "direction": action["direction"].value,
                "strategy": action["strategy"]
            }
            for action in state["actions"]
        ]
    }

    prompt = f"""
You are a traffic analysis component of an
intelligent single-elevator scheduling system.

Analyze the elevator state and select one
scheduling priority profile.

Available profiles:

NORMAL:
Balance passenger waiting time and travel efficiency.

PEAK_TRAFFIC:
Prioritize passenger waiting time during high demand.

LONG_WAITING:
Prioritize fairness when passengers have waited
too long.

LOW_TRAFFIC:
Prioritize travel efficiency during low demand.

Guidelines:
- LONG_WAITING takes precedence when the waiting
  threshold has been reached.
- Consider PEAK_TRAFFIC for four or more waiting
  passengers.
- Consider LOW_TRAFFIC for one or fewer waiting
  passengers.
- Otherwise consider NORMAL.

Current elevator state:

{json.dumps(context)}

Return only a JSON object containing:

{{
    "profile": "NORMAL",
    "reason": "A short reason based on the traffic state"
}}

Do not generate routes or numerical weights.
"""

    try:

        client = OpenAI(
            timeout=API_TIMEOUT,
            max_retries=0
        )

        response = client.responses.create(
            model=MODEL_NAME,
            input=prompt,
            store=False
        )

        content = response.output_text.strip()

        if content.startswith("```"):
            content = content.split("\n", 1)[1]
            content = content.rsplit("```", 1)[0]

        result = json.loads(content)

        profile = result["profile"].strip().upper()

        reason = str(result.get("reason", ""))

        return {
            "profile": profile,
            "reason": reason,
            "fallback": False,
            "ai_used": True,
            "decision_source": "OPENAI"
        }

    except Exception as error:

        return {
            "profile": default_profile(elevator),
            "reason": (
                "API fallback: "
                + type(error).__name__
            ),
            "fallback": True,
            "ai_used": True,
            "decision_source": "RULE_BASED_FALLBACK"
        }


def validate_profile(state):

    elevator = state["elevator"]

    profile = state["profile"]

    expected = default_profile(elevator)

    if profile not in WEIGHT_PROFILES:

        return {
            "profile": expected,
            "weights": WEIGHT_PROFILES[expected].copy(),
            "reason": "Invalid profile. Rule-based fallback.",
            "fallback": True,
            "decision_source": "GUARDRAIL"
        }

    if expected == "LONG_WAITING" and profile != expected:

        return {
            "profile": expected,
            "weights": WEIGHT_PROFILES[expected].copy(),
            "reason": "Passenger waiting threshold reached.",
            "fallback": True,
            "decision_source": "GUARDRAIL"
        }

    return {
        "weights": WEIGHT_PROFILES[profile].copy()
    }



def scheduling_tool(state):

    profile = state["profile"]

    profile_results = state.get(
        "profile_results", {}
    )

    if profile in profile_results:

        result = profile_results[profile]

        return {
            "best": result["best"],
            "candidates": result["candidates"]
        }

    best, candidates = optimize(
        state["elevator"],
        weights=state["weights"],
        candidates=state["actions"]
    )

    return {
        "best": best,
        "candidates": candidates
    }

workflow = StateGraph(AgentState)

workflow.add_node("check_complexity", check_complexity)
workflow.add_node("deterministic", deterministic_decision)
workflow.add_node("analyze", analyze_state)
workflow.add_node("validate", validate_profile)
workflow.add_node("optimize", scheduling_tool)

workflow.add_edge(START, "check_complexity")

workflow.add_conditional_edges(
    "check_complexity",
    select_path,
    {
        "deterministic": "deterministic",
        "analyze": "analyze"
    }
)

workflow.add_edge("deterministic", "validate")
workflow.add_edge("analyze", "validate")
workflow.add_edge("validate", "optimize")
workflow.add_edge("optimize", END)

agent = workflow.compile()

def run_agent(elevator):

    valid, message = validate_state(elevator)

    if not valid:
        raise ValueError(message)

    if not (
        elevator.waiting_requests
        or elevator.onboard_requests
    ):

        return {
            "profile": "NORMAL",
            "reason": "No active passenger requests",
            "weights": WEIGHT_PROFILES["NORMAL"].copy(),
            "best": None,
            "candidates": [],
            "fallback": False,
            "ai_used": False,
            "decision_source": "IDLE"
        }

    return agent.invoke({
        "elevator": elevator
    })
