import random

import pytest
from ortools.graph.python.min_cost_flow import SimpleMinCostFlow

from panelrepair.flow import FlowNetwork


@pytest.mark.parametrize("seed", range(500))
def test_flow_matches_ortools_on_random_graphs(seed):
    """General graphs reach cases that judging networks may not."""
    rng = random.Random(seed)
    nodes = rng.randint(2, 9)
    source, sink = 0, nodes - 1
    ours, reference = FlowNetwork(nodes), SimpleMinCostFlow()
    supply = 0
    for _ in range(rng.randint(1, 30)):
        start, end = rng.sample(range(nodes), 2)
        capacity, cost = rng.randint(0, 5), rng.randint(0, 20)
        ours.add_edge(start, end, capacity, cost)
        reference.add_arc_with_capacity_and_unit_cost(start, end, capacity, cost)
        supply += capacity if start == source else 0
    reference.set_node_supply(source, supply)
    reference.set_node_supply(sink, -supply)
    assert reference.solve_max_flow_with_min_cost() == reference.OPTIMAL
    assert ours.send_max_flow(source, sink) == (
        reference.maximum_flow(),
        reference.optimal_cost(),
    )


def test_negative_costs_are_rejected():
    with pytest.raises(ValueError):
        FlowNetwork(2).add_edge(0, 1, capacity=1, cost=-1)
