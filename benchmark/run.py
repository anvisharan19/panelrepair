"""Compare four ways to fix a judging plan after judges drop out. All events are simulated.

Run with: docker compose run --rm --build benchmark
"""

import argparse
import json
import os
import random
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from itertools import combinations, product
from math import ceil
from pathlib import Path

from panelrepair.greedy import fill_gaps
from panelrepair.model import Judge, Pair, Plan, Problem, Team, match_cost
from panelrepair.repair import repair
from panelrepair.solver import OpenWork, assign, solve

# Some topics are more popular with teams. Judges know two topics each, shared out evenly.
TOPICS = {"ai": 35, "web": 25, "fintech": 15, "iot": 15, "security": 10}
REVIEWS = 3
DONE_RATE = 0.4


@dataclass(frozen=True)
class Scenario:
    teams: int
    judges: int
    leaving: int
    spare: float  # spare capacity left after the dropout, 0.05 means 5%
    strict: bool  # True: judges may only review topics they know
    conflict_rate: float = 0.05


SCENARIOS = [
    Scenario(teams, judges, leaving, spare, strict)
    for (teams, judges), share, spare, strict in product(
        [(60, 10), (200, 20)], [0.1, 0.3], [0, 0.05, 0.15], [False, True]
    )
    for leaving in [round(judges * share)]
]
# Does the answer still hold when judges have fewer conflicts of interest?
FEWER_CONFLICTS = [
    replace(scenario, conflict_rate=rate)
    for scenario in SCENARIOS
    if scenario.strict and scenario.spare == 0.05
    for rate in [0.02, 0]
]


def replan(problem: Problem, current: Plan, completed: frozenset, unavailable: frozenset) -> Plan:
    """Full re-solve: lock completed reviews and ignore the rest of the current plan."""
    return Plan(completed | assign(OpenWork(problem, completed, unavailable), match_cost))


METHODS = {
    "gap filling": fill_gaps,
    "gap filling, hardest first": lambda *event: fill_gaps(*event, hardest_first=True),
    "full re-solve": replan,
    "repair": lambda *event: repair(*event).plan,
}


def make_event(scenario: Scenario, seed: int) -> tuple[Problem, Plan, frozenset, frozenset]:
    """An event whose plan was complete until some judges left."""
    rng = random.Random(f"{scenario}-{seed}")
    problem = make_problem(scenario, rng)
    current = solve(problem)
    while current.missing_reviews(problem):  # organizers would not start from a broken plan
        problem = make_problem(scenario, rng)
        current = solve(problem)
    completed = frozenset(p for p in sorted(current.assignments) if rng.random() < DONE_RATE)
    leaving = rng.sample(problem.judges, scenario.leaving)
    return problem, current, completed, frozenset(judge.id for judge in leaving)


def make_problem(scenario: Scenario, rng: random.Random) -> Problem:
    capacity = ceil(
        scenario.teams * REVIEWS * (1 + scenario.spare) / (scenario.judges - scenario.leaving)
    )
    topics, popularity = list(TOPICS), list(TOPICS.values())
    topic_pairs = list(combinations(topics, 2))
    teams = tuple(Team(f"t{i}", rng.choices(topics, popularity)[0]) for i in range(scenario.teams))
    judges = tuple(
        Judge(f"j{i}", frozenset(topic_pairs[i % len(topic_pairs)]), capacity)
        for i in range(scenario.judges)
    )
    conflicts: set[Pair] = set()
    for team in teams:
        for judge in judges:
            outside_expertise = scenario.strict and team.domain not in judge.expertise
            if rng.random() < scenario.conflict_rate or outside_expertise:
                conflicts.add((team.id, judge.id))
    return Problem(teams, judges, frozenset(conflicts), REVIEWS)


def measure(problem: Problem, current: Plan, unavailable: frozenset, plan: Plan) -> dict:
    teams = {team.id: team for team in problem.teams}
    judges = {judge.id: judge for judge in problem.judges}
    staying = [judge_id for judge_id in judges if judge_id not in unavailable]
    loads = Counter(judge_id for _, judge_id in plan.assignments)
    return {
        "missing": sum(plan.missing_reviews(problem).values()),
        "moved": sum(j not in unavailable for _, j in current.assignments - plan.assignments),
        "poor_matches": sum(match_cost(teams[t], judges[j]) > 0 for t, j in plan.assignments),
        "busiest_minus_least_busy": max(loads[j] for j in staying) - min(loads[j] for j in staying),
    }


def run_event(task: tuple[Scenario, int]) -> dict[str, dict]:
    problem, current, completed, unavailable = event = make_event(*task)
    return {
        name: measure(problem, current, unavailable, method(*event))
        for name, method in METHODS.items()
    }


def summarise(scenario: Scenario, events: list[dict[str, dict]]) -> dict:
    """Repair always covers the most reviews possible, so it marks what could be reached."""
    summary = {
        **asdict(scenario),
        "events": len(events),
        "impossible_events": sum(event["repair"]["missing"] > 0 for event in events),
        "methods": {},
    }
    for name in METHODS:
        avoidable = [event[name]["missing"] - event["repair"]["missing"] for event in events]
        summary["methods"][name] = {
            "events_with_avoidable_misses": sum(count > 0 for count in avoidable),
            "avoidable_misses": sum(avoidable),
            "events_short": sum(event[name]["missing"] > 0 for event in events),
            **{
                f"mean_{metric}": round(statistics.mean(event[name][metric] for event in events), 2)
                for metric in ("moved", "poor_matches", "busiest_minus_least_busy")
            },
        }
    return summary


def time_methods(runs: int) -> dict[str, float]:
    """Median milliseconds for 200 teams, measured one at a time."""
    scenario = Scenario(teams=200, judges=20, leaving=2, spare=0.05, strict=False)
    times: dict[str, list[float]] = {name: [] for name in METHODS}
    for seed in range(runs):
        event = make_event(scenario, seed)
        for name, method in METHODS.items():
            start = time.perf_counter()
            method(*event)
            times[name].append((time.perf_counter() - start) * 1000)
    return {name: round(statistics.median(values)) for name, values in times.items()}


def table(results: list[dict]) -> str:
    names = list(METHODS)
    lines = [
        "Events where a method missed reviews that could have been covered:",
        "",
        "| Teams | Judges leaving | Spare | Expertise | Conflicts | Impossible after dropout "
        f"| {' | '.join(names)} |",
        "|" + "---|" * (6 + len(names)),
    ]
    for row in results:
        cells = [
            f"{row['methods'][name]['events_with_avoidable_misses']} of {row['events']}"
            for name in names
        ]
        lines.append(
            f"| {row['teams']} | {row['leaving']} of {row['judges']} | {row['spare']:.0%} "
            f"| {'strict' if row['strict'] else 'preferred'} | {row['conflict_rate']:.0%} "
            f"| {row['impossible_events']} "
            f"| {' | '.join(cells)} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--small-events", type=int, default=100, help="runs per 60-team scenario")
    parser.add_argument("--large-events", type=int, default=20, help="runs per 200-team scenario")
    parser.add_argument("--output", type=Path, default=Path("results/benchmark.json"))
    options = parser.parse_args()

    tasks = [
        (scenario, seed)
        for scenario in SCENARIOS + FEWER_CONFLICTS
        for seed in range(options.small_events if scenario.teams == 60 else options.large_events)
    ]
    workers = max(1, (os.cpu_count() or 2) // 2)
    with ProcessPoolExecutor(workers) as pool:
        measured = list(pool.map(run_event, tasks, chunksize=5))
    events: dict[Scenario, list] = {scenario: [] for scenario in SCENARIOS + FEWER_CONFLICTS}
    for (scenario, _), result in zip(tasks, measured, strict=True):
        events[scenario].append(result)

    results = [summarise(scenario, runs) for scenario, runs in events.items()]
    report = {"median_ms_for_200_teams": time_methods(runs=5), "scenarios": results}
    options.output.write_text(json.dumps(report, indent=2) + "\n")
    print(table(results))


if __name__ == "__main__":
    main()
