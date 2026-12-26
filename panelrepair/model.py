"""The judging problem, a plan that answers it, and how good that plan is."""

from collections import Counter
from dataclasses import dataclass

# One poor expertise match costs as much as giving a judge a review when another judge
# has 10 fewer. Raise it to favour expertise, lower it to favour equal workloads.
MISMATCH_COST = 10

Pair = tuple[str, str]  # (team id, judge id)


@dataclass(frozen=True)
class Team:
    id: str
    domain: str


@dataclass(frozen=True)
class Judge:
    id: str
    expertise: frozenset[str]
    capacity: int


@dataclass(frozen=True)
class Problem:
    teams: tuple[Team, ...]
    judges: tuple[Judge, ...]
    conflicts: frozenset[Pair] = frozenset()
    reviews_per_team: int = 3
    strict_expertise: bool = False  # True: judges may only review domains they know

    def __post_init__(self) -> None:
        team_ids = {team.id for team in self.teams}
        judge_ids = {judge.id for judge in self.judges}
        if len(team_ids) != len(self.teams):
            raise ValueError("Team ids must be unique")
        if len(judge_ids) != len(self.judges):
            raise ValueError("Judge ids must be unique")
        if self.reviews_per_team < 1:
            raise ValueError("Each team needs at least one review")
        if any(judge.capacity < 0 for judge in self.judges):
            raise ValueError("Judge capacity cannot be negative")
        for team_id, judge_id in self.conflicts:
            if team_id not in team_ids or judge_id not in judge_ids:
                raise ValueError(f"Conflict names an unknown team or judge: {team_id}, {judge_id}")

    def allowed(self, team: Team, judge: Judge) -> bool:
        if self.strict_expertise and team.domain not in judge.expertise:
            return False
        return (team.id, judge.id) not in self.conflicts


@dataclass(frozen=True)
class Plan:
    assignments: frozenset[Pair]

    def missing_reviews(self, problem: Problem) -> dict[str, int]:
        """Teams that are short of reviews, and by how many."""
        received = Counter(team_id for team_id, _ in self.assignments)
        return {
            team.id: problem.reviews_per_team - received[team.id]
            for team in problem.teams
            if received[team.id] < problem.reviews_per_team
        }


def match_cost(team: Team, judge: Judge) -> int:
    return 0 if team.domain in judge.expertise else MISMATCH_COST


def plan_cost(problem: Problem, plan: Plan) -> int:
    """Lower is better. Only compare plans that cover the same number of reviews.

    A judge's reviews cost 0, 1, 2, ... in turn, so uneven workloads cost more.
    """
    teams = {team.id: team for team in problem.teams}
    judges = {judge.id: judge for judge in problem.judges}
    matches = sum(match_cost(teams[t], judges[j]) for t, j in plan.assignments)
    loads = Counter(judge_id for _, judge_id in plan.assignments)
    return matches + sum(load * (load - 1) // 2 for load in loads.values())
