import random

from panelrepair.model import Judge, Problem, Team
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


def tight_problem(seed: int) -> Problem:
    """Little spare capacity and many conflicts, so a repair often has to move other teams."""
    rng = random.Random(seed)
    team_count, judge_count, reviews = rng.randint(4, 15), rng.randint(3, 8), rng.randint(1, 2)
    teams = tuple(Team(f"t{i}", rng.choice(DOMAINS)) for i in range(team_count))
    fair_share = team_count * reviews // judge_count
    judges = tuple(
        Judge(
            f"j{i}",
            frozenset(rng.sample(DOMAINS, rng.randint(1, 2))),
            fair_share + rng.randint(0, 2),
        )
        for i in range(judge_count)
    )
    conflict_rate = rng.choice([0.3, 0.5, 0.7])
    conflicts = frozenset(
        (team.id, judge.id) for team in teams for judge in judges if rng.random() < conflict_rate
    )
    return Problem(teams, judges, conflicts, reviews, strict_expertise=rng.random() < 0.3)


def random_dropout(seed: int):
    """A solved event, with some reviews done and up to three judges gone."""
    problem = tight_problem(seed) if seed % 2 else random_problem(seed)
    rng = random.Random(seed)
    current = solve(problem)
    done_rate = rng.choice([0, 0.3, 0.7])
    completed = frozenset(p for p in sorted(current.assignments) if rng.random() < done_rate)
    leaving = rng.sample(problem.judges, rng.randint(0, min(3, len(problem.judges))))
    return problem, current, completed, frozenset(judge.id for judge in leaving)
