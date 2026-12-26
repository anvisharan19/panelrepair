"""Fix a plan after judges drop out, changing as little as possible."""

from dataclasses import dataclass

from panelrepair.model import MISMATCH_COST, Judge, Pair, Plan, Problem, Team, match_cost
from panelrepair.shortage import Shortage, find_shortages
from panelrepair.solver import OpenWork, assign


@dataclass(frozen=True)
class Repair:
    plan: Plan  # the whole new plan, including completed reviews
    added: frozenset[Pair]
    cancelled: frozenset[Pair]  # unfinished reviews of judges who left
    moved: frozenset[Pair]  # taken from judges who are still here
    shortages: tuple[Shortage, ...]  # empty when every team gets all its reviews


def repair(
    problem: Problem,
    current: Plan,
    completed: frozenset[Pair] = frozenset(),
    unavailable: frozenset[str] = frozenset(),
) -> Repair:
    """Keep every completed review, then in this order of importance:

    1. cover as many reviews as possible
    2. make as few new assignments as possible
    3. prefer expertise and even workloads

    `problem` describes the event as it is now, so it may also hold changed capacities, new
    judges or new conflicts. A completed review stays even if its judge has left.
    """
    _check_input(problem, current, completed, unavailable)
    work = OpenWork(problem, completed, unavailable)

    # More than all expertise and workload costs together, so one change always outweighs them.
    reviews = sum(work.need(team) for team in problem.teams)
    busiest = max((judge.capacity for judge in work.judges), default=0)
    change_cost = reviews * (MISMATCH_COST + busiest) + 1

    def pair_cost(team: Team, judge: Judge) -> int:
        is_new = (team.id, judge.id) not in current.assignments
        return match_cost(team, judge) + (change_cost if is_new else 0)

    assigned = assign(work, pair_cost)
    plan = Plan(assigned | completed)
    removed = current.assignments - plan.assignments
    cancelled = frozenset(pair for pair in removed if pair[1] in unavailable)
    return Repair(
        plan=plan,
        added=plan.assignments - current.assignments,
        cancelled=cancelled,
        moved=removed - cancelled,
        shortages=find_shortages(work, assigned),
    )


def _check_input(
    problem: Problem, current: Plan, completed: frozenset[Pair], unavailable: frozenset[str]
) -> None:
    team_ids = {team.id for team in problem.teams}
    judge_ids = {judge.id for judge in problem.judges}
    if not completed <= current.assignments:
        raise ValueError("Completed reviews must be part of the current plan")
    if not unavailable <= judge_ids:
        raise ValueError(f"Unknown judges: {sorted(unavailable - judge_ids)}")
    for team_id, judge_id in current.assignments:
        if team_id not in team_ids or judge_id not in judge_ids:
            raise ValueError(f"The plan names an unknown team or judge: {team_id}, {judge_id}")
