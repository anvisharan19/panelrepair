"""Simple baselines that never undo a choice."""

from panelrepair.model import Judge, Pair, Plan, Problem, Team, match_cost
from panelrepair.solver import OpenWork


def solve_greedy(problem: Problem) -> Plan:
    """Give each team its cheapest free judges, in order."""
    return Plan(_fill(OpenWork(problem), frozenset(), hardest_first=False))


def fill_gaps(
    problem: Problem,
    current: Plan,
    completed: frozenset[Pair] = frozenset(),
    unavailable: frozenset[str] = frozenset(),
    hardest_first: bool = False,
) -> Plan:
    """Keep the plan and give each open review to the cheapest free judge.

    With `hardest_first`, always serve the team with the fewest spare options next.
    Expects capacities and conflicts that the current plan already follows.
    """
    kept = frozenset(pair for pair in current.assignments - completed if pair[1] not in unavailable)
    work = OpenWork(problem, completed, unavailable)
    return Plan(completed | _fill(work, kept, hardest_first))


def _fill(work: OpenWork, kept: frozenset[Pair], hardest_first: bool) -> frozenset[Pair]:
    assigned = set(kept)
    load = {judge.id: work.reviews_done[judge.id] for judge in work.judges}
    need = {team.id: work.need(team) for team in work.problem.teams}
    for team_id, judge_id in kept:
        load[judge_id] += 1
        need[team_id] -= 1

    def free_judges(team: Team) -> list[Judge]:
        return [
            judge
            for judge in work.judges
            if load[judge.id] < judge.capacity
            and work.allowed(team, judge)
            and (team.id, judge.id) not in assigned
        ]

    waiting = [team for team in work.problem.teams if need[team.id] > 0]
    while waiting:
        team = waiting[0]
        if hardest_first:
            team = min(waiting, key=lambda t: len(free_judges(t)) - need[t.id])
        free = free_judges(team)
        if free:
            judge = min(free, key=lambda j: match_cost(team, j) + load[j.id])
            assigned.add((team.id, judge.id))
            load[judge.id] += 1
            need[team.id] -= 1
        if not free or need[team.id] == 0:
            waiting.remove(team)
    return frozenset(assigned)
