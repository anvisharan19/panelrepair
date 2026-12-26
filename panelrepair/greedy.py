"""Simple baseline: give each team its cheapest free judges and never look back."""

from panelrepair.model import Plan, Problem, match_cost


def solve_greedy(problem: Problem) -> Plan:
    load = {judge.id: 0 for judge in problem.judges}
    assignments = set()
    for team in problem.teams:
        free = [
            judge
            for judge in problem.judges
            if problem.allowed(team, judge) and load[judge.id] < judge.capacity
        ]
        free.sort(key=lambda judge: match_cost(team, judge) + load[judge.id])
        for judge in free[: problem.reviews_per_team]:
            assignments.add((team.id, judge.id))
            load[judge.id] += 1
    return Plan(frozenset(assignments))
