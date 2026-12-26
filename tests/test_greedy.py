from collections import Counter

import pytest

from benchmark.run import SCENARIOS, Scenario, make_event, run_event
from panelrepair.greedy import fill_gaps
from panelrepair.repair import repair
from tests.random_cases import random_dropout


@pytest.mark.parametrize("hardest_first", [False, True])
@pytest.mark.parametrize("seed", range(500))
def test_gap_filling_follows_the_rules_and_moves_nobody(seed, hardest_first):
    problem, current, completed, unavailable = random_dropout(seed)
    plan = fill_gaps(problem, current, completed, unavailable, hardest_first).assignments

    kept = {pair for pair in current.assignments if pair[1] not in unavailable}
    assert completed | kept <= plan
    assert not plan & problem.conflicts
    assert not {judge for _, judge in plan - completed} & unavailable
    loads = Counter(judge for _, judge in plan)
    assert all(loads[judge.id] <= judge.capacity for judge in problem.judges)
    assert max(Counter(t for t, _ in plan).values(), default=0) <= problem.reviews_per_team
    assert len(plan) <= len(repair(problem, current, completed, unavailable).plan.assignments)


def test_benchmark_events_repeat_and_repair_never_misses_more():
    task = (Scenario(teams=20, judges=10, leaving=3, spare=0, strict=True), 1)
    problem, current, _, _ = make_event(*task)
    assert not current.missing_reviews(problem)
    result = run_event(task)
    assert result == run_event(task)
    assert result["repair"]["missing"] == min(r["missing"] for r in result.values())
    assert len(set(SCENARIOS)) == 24
