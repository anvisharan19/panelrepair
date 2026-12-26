# How the solver works

## The network

```
source --> team --> judge --> sink
```

| Edge | Capacity | Cost | Rule it enforces |
|---|---|---|---|
| source to team | reviews needed | 0 | No team gets extra reviews |
| team to judge | 1 | 0 for an expert, otherwise 10 | A judge reviews a team once |
| judge to sink | 1 for each review the judge can do | 0, 1, 2, ... | Capacity, and evenly shared work |

A conflict of interest has no edge, so it can never be chosen. With strict expertise, neither does a
judge who does not know the topic. One unit of flow is one review.

## The algorithm

1. Find the cheapest path from source to sink that still has room.
2. Send flow along it.
3. Update the reverse edges, which let a later path undo a choice.
4. Repeat until no path is left.

## Example: why undoing matters

Two teams need one review each, and each judge can do one. Team B has a conflict with judge Y.

- **Greedy** gives A judge X. B can only have X, so B gets nothing.
- **The solver** may also start with A and X. Its next path is
  `source -> B -> X -> A -> Y -> sink`. The step from X back to A is a reverse edge: it undoes
  A and X, gives X to B, and moves A to Y. Both teams are covered.

## Questions to be ready for

**Why not only maximum flow?** It covers every review it can, but ignores expertise and workload.

**Why do the judge edges cost 0, 1, 2?** The cheapest edge is used first, so a busy judge costs more
than a free one. This only works because the costs go up.

**Reverse edges have negative costs. Doesn't that break Dijkstra?** It breaks the textbook version,
which settles each node once. So each node has a *potential*, its distance so far. Searching with
`cost + potential[from] - potential[to]` keeps every edge at zero or more without changing which path
is cheapest.

**Would this code be wrong without potentials?** No, only slower. It searches a node again if it finds
a cheaper way there, so it would still be right. Without potentials, 400 teams and 40 judges took
5.1 s instead of 3.5 s (median of 5 simulated events, on one laptop).

**How slow can it get?** With F reviews, E edges and V nodes, about O(F * E log V).

**How do we know it is right?** The tests compare coverage and cost with Google OR-Tools on 500 random
judging problems and 500 random graphs. Plans may differ when two are equally good. This is strong
evidence, not a proof.

## Limits

- Time slots are not modelled, only the number of reviews per judge.
- Every expertise mismatch costs the same, whatever the domains.

## Rebuild it yourself

1. Draw the network for the example above and trace both paths by hand.
2. Write `add_edge` and explain why edge `i` pairs with edge `i ^ 1`.
3. Write the search with Bellman-Ford first, which allows negative costs and needs no potentials.
4. Swap in Dijkstra with potentials, and run the tests.
