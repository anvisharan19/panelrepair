from collections import Counter

import pytest
from ortools.graph.python.min_cost_flow import SimpleMinCostFlow

from panelrepair.model import Judge, Plan, Problem, Team, plan_cost
from panelrepair.repair import repair
from tests.random_cases import random_dropout

SEEDS = range(500)
AI = frozenset({"ai"})
BIG = 100_000  # far above any expertise and workload total in these small cases


def ortools_answer(problem, current, completed, unavailable, only_teams=None):
    """Open reviews covered and total cost, from a network that shares none of our code."""
    teams = [t for t in problem.teams if only_teams is None or t.id in only_teams]
    judges = problem.judges
    source, sink = len(teams) + len(judges), len(teams) + len(judges) + 1
    solver = SimpleMinCostFlow()
    supply = 0
    for t, team in enumerate(teams):
        need = problem.reviews_per_team - sum(done[0] == team.id for done in completed)
        supply += need
        solver.add_arc_with_capacity_and_unit_cost(source, t, need, 0)
        for j, judge in enumerate(judges):
            pair = (team.id, judge.id)
            if judge.id in unavailable or pair in problem.conflicts or pair in completed:
                continue
            if problem.strict_expertise and team.domain not in judge.expertise:
                continue
            cost = 0 if team.domain in judge.expertise else 10
            cost += 0 if pair in current.assignments else BIG
            solver.add_arc_with_capacity_and_unit_cost(t, len(teams) + j, 1, cost)
    for j, judge in enumerate(judges):
        done = sum(pair[1] == judge.id for pair in completed)
        for load in range(done, judge.capacity):
            solver.add_arc_with_capacity_and_unit_cost(len(teams) + j, sink, 1, load)
    solver.set_node_supply(source, supply)
    solver.set_node_supply(sink, -supply)
    assert solver.solve_max_flow_with_min_cost() == solver.OPTIMAL
    return solver.maximum_flow(), solver.optimal_cost()


@pytest.mark.parametrize("seed", SEEDS)
def test_repair_matches_ortools_and_follows_the_rules(seed):
    problem, current, completed, unavailable = random_dropout(seed)
    result = repair(problem, current, completed, unavailable)
    new_plan = result.plan.assignments

    assert completed <= new_plan
    assert not new_plan & problem.conflicts
    assert not {judge for _, judge in new_plan - completed} & unavailable
    loads = Counter(judge for _, judge in new_plan)
    assert all(loads[judge.id] <= judge.capacity for judge in problem.judges)
    assert max(Counter(t for t, _ in new_plan).values(), default=0) <= problem.reviews_per_team

    quality = plan_cost(problem, result.plan) - plan_cost(problem, Plan(completed))
    ours = (len(new_plan - completed), BIG * len(result.added) + quality)
    assert ours == ortools_answer(problem, current, completed, unavailable)


@pytest.mark.parametrize("seed", SEEDS)
def test_reported_changes_turn_the_old_plan_into_the_new_one(seed):
    problem, current, completed, unavailable = random_dropout(seed)
    result = repair(problem, current, completed, unavailable)
    removed = result.cancelled | result.moved
    assert (current.assignments - removed) | result.added == result.plan.assignments
    assert not result.cancelled & result.moved
    assert {judge for _, judge in result.cancelled} <= unavailable
    assert not {judge for _, judge in result.moved} & unavailable


@pytest.mark.parametrize("seed", SEEDS)
def test_shortages_are_real_and_complete(seed):
    """Even if every other team vanished, a reported group could not get more reviews."""
    problem, current, completed, unavailable = random_dropout(seed)
    result = repair(problem, current, completed, unavailable)
    missing = result.plan.missing_reviews(problem)

    grouped_teams = [team for shortage in result.shortages for team in shortage.teams]
    assert len(grouped_teams) == len(set(grouped_teams))
    assert set(missing) <= set(grouped_teams)
    assert sum(s.needed - s.possible for s in result.shortages) == sum(missing.values())
    loads = Counter(judge for _, judge in result.plan.assignments)
    capacity = {judge.id: judge.capacity for judge in problem.judges}
    for shortage in result.shortages:
        assert all(loads[judge] == capacity[judge] for judge in shortage.full_judges)
        assert shortage.needed > shortage.possible
        best, _ = ortools_answer(problem, current, completed, unavailable, shortage.teams)
        assert best == shortage.possible


def test_random_dropouts_cover_the_interesting_cases():
    results = [repair(*random_dropout(seed)) for seed in SEEDS]
    assert sum(bool(r.shortages) for r in results) > 100
    assert sum(not r.shortages and bool(r.added) for r in results) > 50
    assert sum(bool(r.moved) for r in results) > 10
    assert sum(len(r.shortages) > 1 for r in results) > 10


def test_nothing_changes_when_nobody_leaves():
    problem, current, completed, _ = random_dropout(3)
    result = repair(problem, current, completed)
    assert result.plan == current
    assert not result.added | result.cancelled | result.moved


def test_completed_review_stays_after_its_judge_leaves():
    problem = Problem(
        teams=(Team("a", "ai"), Team("b", "ai")),
        judges=(Judge("x", AI, 2), Judge("y", AI, 2)),
        reviews_per_team=1,
    )
    current = Plan(frozenset({("a", "x"), ("b", "x")}))
    result = repair(problem, current, frozenset({("a", "x")}), frozenset({"x"}))
    assert result.plan.assignments == {("a", "x"), ("b", "y")}
    assert result.cancelled == {("b", "x")}
    assert result.added == {("b", "y")}


def test_moves_another_team_only_when_that_is_the_only_way():
    """Team b can only use y, who is full with team a. So a moves to z."""
    problem = Problem(
        teams=(Team("a", "ai"), Team("b", "ai")),
        judges=(Judge("x", AI, 1), Judge("y", AI, 1), Judge("z", AI, 1)),
        conflicts=frozenset({("b", "z")}),
        reviews_per_team=1,
    )
    current = Plan(frozenset({("a", "y"), ("b", "x")}))
    result = repair(problem, current, unavailable=frozenset({"x"}))
    assert result.plan.assignments == {("a", "z"), ("b", "y")}
    assert result.moved == {("a", "y")}


def test_keeps_a_poor_match_rather_than_changing_it():
    problem = Problem(
        teams=(Team("a", "ai"),),
        judges=(Judge("web", frozenset({"web"}), 5), Judge("ai", AI, 5)),
        reviews_per_team=1,
    )
    current = Plan(frozenset({("a", "web")}))
    assert repair(problem, current).plan == current


def test_smaller_capacity_and_a_new_judge_are_handled():
    problem = Problem(
        teams=(Team("a", "ai"), Team("b", "ai")),
        judges=(Judge("x", AI, 1), Judge("new", AI, 1)),
        reviews_per_team=1,
    )
    result = repair(problem, Plan(frozenset({("a", "x"), ("b", "x")})))
    assert len(result.moved) == len(result.added) == 1
    assert not result.shortages


def test_separate_causes_are_reported_separately_in_plain_words():
    problem = Problem(
        teams=(Team("a", "ai"), Team("b", "ai"), Team("c", "ai")),
        judges=(Judge("x", AI, 1), Judge("y", AI, 1), Judge("gone", AI, 5)),
        conflicts=frozenset({("a", "y"), ("b", "y"), ("c", "x"), ("c", "y")}),
        reviews_per_team=1,
    )
    current = Plan(frozenset({("a", "x"), ("b", "gone"), ("c", "gone")}))
    result = repair(problem, current, unavailable=frozenset({"gone"}))
    assert [str(shortage) for shortage in result.shortages] == [
        "a, b still need 2 reviews, but only 1 can be given. No room left: x. "
        "Every other available judge has a conflict or already reviews them.",
        "c still needs 1 review, but only 0 can be given. "
        "Every available judge has a conflict or already reviews them.",
    ]


def test_strict_expertise_is_never_broken_and_is_named_as_the_reason():
    teams, judges = (Team("a", "ai"),), (Judge("web", frozenset({"web"}), 5),)
    relaxed = Problem(teams, judges, reviews_per_team=1)
    strict = Problem(teams, judges, reviews_per_team=1, strict_expertise=True)
    nothing = Plan(frozenset())
    assert repair(relaxed, nothing).added == {("a", "web")}
    result = repair(strict, nothing)
    assert not result.added
    assert "lacks the expertise" in str(result.shortages[0])


@pytest.mark.parametrize(
    "arguments",
    [
        {"completed": frozenset({("a", "x")})},
        {"unavailable": frozenset({"nobody"})},
        {"current": Plan(frozenset({("a", "nobody")}))},
    ],
)
def test_bad_input_is_rejected(arguments):
    problem = Problem(teams=(Team("a", "ai"),), judges=(Judge("x", AI, 1),))
    with pytest.raises(ValueError):
        repair(problem, **{"current": Plan(frozenset()), **arguments})
