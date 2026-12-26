"""Turn a judging problem into a flow network and read the best plan back out."""

from panelrepair.flow import FlowNetwork
from panelrepair.model import Plan, Problem, match_cost


def solve(problem: Problem) -> Plan:
    """Cover as many reviews as possible, then make the plan as cheap as possible.

    source -> team   one unit for each review the team needs
    team -> judge    at most one unit, so a judge reviews a team only once
    judge -> sink    one edge per review the judge can do, costing 0, 1, 2, ...
    """
    source, sink = 0, 1
    first_judge = 2 + len(problem.teams)
    network = FlowNetwork(first_judge + len(problem.judges))

    for judge_node, judge in enumerate(problem.judges, start=first_judge):
        # More than one review per team is impossible, so extra capacity is never used.
        for load in range(min(judge.capacity, len(problem.teams))):
            network.add_edge(judge_node, sink, capacity=1, cost=load)

    pair_edges = {}
    for team_node, team in enumerate(problem.teams, start=2):
        network.add_edge(source, team_node, capacity=problem.reviews_per_team, cost=0)
        for judge_node, judge in enumerate(problem.judges, start=first_judge):
            if problem.allowed(team, judge):
                edge_id = network.add_edge(team_node, judge_node, 1, match_cost(team, judge))
                pair_edges[team.id, judge.id] = edge_id

    network.send_max_flow(source, sink)
    return Plan(frozenset(pair for pair, edge in pair_edges.items() if network.flow_on(edge)))
