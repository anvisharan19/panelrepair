"""Turn a judging problem into a flow network and read the best plan back out."""

from collections import Counter
from collections.abc import Callable

from panelrepair.flow import FlowNetwork
from panelrepair.model import Judge, Pair, Plan, Problem, Team, match_cost


class OpenWork:
    """What is still to be assigned once some reviews are done and some judges have left."""

    def __init__(
        self,
        problem: Problem,
        completed: frozenset[Pair] = frozenset(),
        unavailable: frozenset[str] = frozenset(),
    ) -> None:
        self.problem = problem
        self.completed = completed
        self.judges = tuple(judge for judge in problem.judges if judge.id not in unavailable)
        self.reviews_received = Counter(team_id for team_id, _ in completed)
        self.reviews_done = Counter(judge_id for _, judge_id in completed)

    def need(self, team: Team) -> int:
        return max(0, self.problem.reviews_per_team - self.reviews_received[team.id])

    def allowed(self, team: Team, judge: Judge) -> bool:
        return self.problem.allowed(team, judge) and (team.id, judge.id) not in self.completed


def solve(problem: Problem) -> Plan:
    """Cover as many reviews as possible, then make the plan as cheap as possible."""
    return Plan(assign(OpenWork(problem), match_cost))


def assign(work: OpenWork, pair_cost: Callable[[Team, Judge], int]) -> frozenset[Pair]:
    """Assign the open reviews: as many as possible, then at the lowest cost.

    source -> team   one unit for each review the team still needs
    team -> judge    at most one unit, so a judge reviews a team only once
    judge -> sink    one edge per review the judge can still do, each costing one more
    """
    teams = work.problem.teams
    source, sink = 0, 1
    first_judge = 2 + len(teams)
    network = FlowNetwork(first_judge + len(work.judges))

    for judge_node, judge in enumerate(work.judges, start=first_judge):
        done = work.reviews_done[judge.id]
        # One review per team at most, so capacity beyond that is never used.
        for load in range(done, min(judge.capacity, done + len(teams))):
            network.add_edge(judge_node, sink, capacity=1, cost=load)

    pair_edges = {}
    for team_node, team in enumerate(teams, start=2):
        network.add_edge(source, team_node, capacity=work.need(team), cost=0)
        for judge_node, judge in enumerate(work.judges, start=first_judge):
            if work.allowed(team, judge):
                edge_id = network.add_edge(team_node, judge_node, 1, pair_cost(team, judge))
                pair_edges[team.id, judge.id] = edge_id

    network.send_max_flow(source, sink)
    return frozenset(pair for pair, edge in pair_edges.items() if network.flow_on(edge))
