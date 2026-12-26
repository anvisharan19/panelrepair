import random
from collections import Counter

import pytest
from ortools.graph.python.min_cost_flow import SimpleMinCostFlow

from panelrepair.greedy import solve_greedy
from panelrepair.model import Judge, Plan, Problem, Team, plan_cost
from panelrepair.solver import solve

DOMAINS = ["ai", "web", "iot", "security"]


def random_problem(seed: int) -> Problem:
    """Small cases on purpose: tight capacity and many conflicts, so some are impossible."""
    rng = random.Random(seed)
    teams = tuple(Team(f"t{i}", rng.choice(DOMAINS)) for i in range(rng.randint(1, 15)))
    judges = tuple(
        Judge(f"j{i}", frozenset(rng.sample(DOMAINS, rng.randint(1, 2))), rng.randint(0, 9))
        for i in range(rng.randint(1, 8))
    )
    conflict_rate = rng.choice([0, 0.1, 0.4])
    conflicts = frozenset(
        (team.id, judge.id) for team in teams for judge in judges if rng.random() < conflict_rate
    )
    return Problem(teams, judges, conflicts, rng.randint(1, 3))


def ortools_answer(problem: Problem) -> tuple[int, int]:
    """Reviews covered and cost, from OR-Tools. Builds its own network, sharing none of ours."""
    teams, judges = problem.teams, problem.judges
    source, sink = len(teams) + len(judges), len(teams) + len(judges) + 1
    solver = SimpleMinCostFlow()
    for t, team in enumerate(teams):
        solver.add_arc_with_capacity_and_unit_cost(source, t, problem.reviews_per_team, 0)
        for j, judge in enumerate(judges):
            if (team.id, judge.id) not in problem.conflicts:
                cost = 0 if team.domain in judge.expertise else 10
                solver.add_arc_with_capacity_and_unit_cost(t, len(teams) + j, 1, cost)
    for j, judge in enumerate(judges):
        for load in range(judge.capacity):
            solver.add_arc_with_capacity_and_unit_cost(len(teams) + j, sink, 1, load)
    needed = len(teams) * problem.reviews_per_team
    solver.set_node_supply(source, needed)
    solver.set_node_supply(sink, -needed)
    assert solver.solve_max_flow_with_min_cost() == solver.OPTIMAL
    return solver.maximum_flow(), solver.optimal_cost()


def assert_follows_rules(problem: Problem, plan: Plan) -> None:
    capacity = {judge.id: judge.capacity for judge in problem.judges}
    team_ids = {team.id for team in problem.teams}
    assert not plan.assignments & problem.conflicts
    assert all(t in team_ids and j in capacity for t, j in plan.assignments)
    for judge_id, load in Counter(j for _, j in plan.assignments).items():
        assert load <= capacity[judge_id]
    for count in Counter(t for t, _ in plan.assignments).values():
        assert count <= problem.reviews_per_team


@pytest.mark.parametrize("seed", range(500))
def test_solver_matches_ortools(seed):
    problem = random_problem(seed)
    plan = solve(problem)
    assert_follows_rules(problem, plan)
    assert (len(plan.assignments), plan_cost(problem, plan)) == ortools_answer(problem)


@pytest.mark.parametrize("seed", range(500))
def test_greedy_follows_rules_and_never_beats_the_solver(seed):
    problem = random_problem(seed)
    greedy, best = solve_greedy(problem), solve(problem)
    assert_follows_rules(problem, greedy)
    assert len(greedy.assignments) <= len(best.assignments)
    if len(greedy.assignments) == len(best.assignments):
        assert plan_cost(problem, greedy) >= plan_cost(problem, best)


def test_random_cases_include_possible_and_impossible_plans():
    problems = [random_problem(seed) for seed in range(500)]
    impossible = sum(bool(solve(problem).missing_reviews(problem)) for problem in problems)
    assert 100 < impossible < 400


def test_solver_undoes_a_choice_that_leaves_greedy_stuck():
    """Greedy gives team a the only judge that team b can have."""
    problem = Problem(
        teams=(Team("a", "ai"), Team("b", "ai")),
        judges=(Judge("x", frozenset({"ai"}), 1), Judge("y", frozenset({"ai"}), 1)),
        conflicts=frozenset({("b", "y")}),
        reviews_per_team=1,
    )
    assert solve_greedy(problem).missing_reviews(problem) == {"b": 1}
    assert solve(problem).assignments == {("a", "y"), ("b", "x")}


def test_solver_prefers_expertise_and_shares_the_work():
    experts = tuple(Judge(f"ai{i}", frozenset({"ai"}), 10) for i in range(2))
    problem = Problem(
        teams=tuple(Team(f"t{i}", "ai") for i in range(6)),
        judges=(Judge("web", frozenset({"web"}), 10), *experts),
        reviews_per_team=1,
    )
    loads = Counter(judge_id for _, judge_id in solve(problem).assignments)
    assert loads == {"ai0": 3, "ai1": 3}


def test_no_judges_leaves_every_review_missing():
    problem = Problem(teams=(Team("a", "ai"),), judges=())
    assert solve(problem).missing_reviews(problem) == {"a": 3}


@pytest.mark.parametrize(
    "fields",
    [
        {"teams": (Team("a", "ai"), Team("a", "web"))},
        {"judges": (Judge("x", frozenset(), 1), Judge("x", frozenset(), 2))},
        {"judges": (Judge("x", frozenset(), -1),)},
        {"conflicts": frozenset({("a", "nobody")})},
        {"reviews_per_team": 0},
    ],
)
def test_bad_input_is_rejected(fields):
    with pytest.raises(ValueError):
        Problem(**{"teams": (Team("a", "ai"),), "judges": (), **fields})
