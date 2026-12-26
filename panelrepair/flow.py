"""Minimum-cost maximum flow, using successive shortest paths."""

import heapq
from dataclasses import dataclass
from math import inf


@dataclass
class Edge:
    to: int
    capacity: int  # how much more flow this edge can take
    cost: int


class FlowNetwork:
    """A directed graph. Edge i and edge i ^ 1 are always a forward edge and its reverse."""

    def __init__(self, node_count: int) -> None:
        self.edges: list[Edge] = []
        self.outgoing: list[list[int]] = [[] for _ in range(node_count)]

    def add_edge(self, start: int, end: int, capacity: int, cost: int) -> int:
        """Add an edge and return its id. Costs must not be negative."""
        if capacity < 0 or cost < 0:
            raise ValueError("Capacity and cost cannot be negative")
        edge_id = len(self.edges)
        self.edges.append(Edge(end, capacity, cost))
        self.edges.append(Edge(start, 0, -cost))  # lets a later path undo this choice
        self.outgoing[start].append(edge_id)
        self.outgoing[end].append(edge_id + 1)
        return edge_id

    def flow_on(self, edge_id: int) -> int:
        return self.edges[edge_id ^ 1].capacity

    def send_max_flow(self, source: int, sink: int) -> tuple[int, int]:
        """Send as much flow as possible at the lowest cost. Return (flow, cost)."""
        potential = [0] * len(self.outgoing)
        total_flow = total_cost = 0
        while True:
            distance, arrived_by = self._shortest_paths(source, sink, potential)
            if distance[sink] == inf:
                return total_flow, total_cost

            # Keeps adjusted costs at zero or more, so the search settles each node only once.
            for node, node_distance in enumerate(distance):
                potential[node] += min(node_distance, distance[sink])

            path = []
            node = sink
            while node != source:
                edge_id = arrived_by[node]
                path.append(edge_id)
                node = self.edges[edge_id ^ 1].to

            amount = min(self.edges[edge_id].capacity for edge_id in path)
            for edge_id in path:
                self.edges[edge_id].capacity -= amount
                self.edges[edge_id ^ 1].capacity += amount
                total_cost += amount * self.edges[edge_id].cost
            total_flow += amount

    def _shortest_paths(
        self, source: int, sink: int, potential: list[int]
    ) -> tuple[list[float], list[int]]:
        """Dijkstra on adjusted costs, stopping once the sink's distance is final."""
        distance: list[float] = [inf] * len(self.outgoing)
        arrived_by = [-1] * len(self.outgoing)
        distance[source] = 0
        queue: list[tuple[float, int]] = [(0, source)]
        while queue:
            node_distance, node = heapq.heappop(queue)
            if node == sink:
                break
            if node_distance > distance[node]:
                continue
            for edge_id in self.outgoing[node]:
                edge = self.edges[edge_id]
                if edge.capacity == 0:
                    continue
                candidate = node_distance + edge.cost + potential[node] - potential[edge.to]
                if candidate < distance[edge.to]:
                    distance[edge.to] = candidate
                    arrived_by[edge.to] = edge_id
                    heapq.heappush(queue, (candidate, edge.to))
        return distance, arrived_by
