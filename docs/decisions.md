# Decisions

## 1. Focus on repair, not first-time assignment
- **Choice:** the main goal is changing as few assignments as possible after a dropout.
- **Alternative:** a general judge assignment platform.
- **Why:** several tools already assign judges. We found none that advertises repair after a
  dropout, though that was a quick search.

## 2. Min-cost flow for the solver
- **Choice:** model judges and teams as a flow network, with a cost for poor matches and changes.
- **Alternatives:** a greedy rule, or a general solver such as OR-Tools CP-SAT.
- **Why:** greedy can get stuck when capacity is tight. Flow gives the best answer for this model,
  and a failed flow can show which teams are short of judges. OR-Tools will check our answers in tests.
- **Limit:** exact time slots do not fit this model, so version 1 limits reviews per judge instead.

## 3. Measure changes across different amounts of spare capacity
- **Choice:** compare greedy, full replanning and repair at several capacity levels and dropout counts.
- **Why:** an early test only showed a gap when there was no spare capacity at all. The benchmark
  must also show where the simple method is good enough.

## 4. Add the database after the solver
- **Choice:** no PostgreSQL until plans need saving and approving.
- **Why:** the solver is the riskiest part and can be tested without one.

## 5. Expertise is a preference, not a rule
- **Choice:** a poor expertise match costs 10. Conflicts of interest and capacity are never broken.
- **Alternative:** forbid judges from reviewing outside their expertise.
- **Why:** a review from a non-expert is better than no review. The solver covers as many reviews as
  possible first, then looks for the cheapest plan.

## 6. Each extra review costs a judge more
- **Choice:** a judge's reviews cost 0, 1, 2, and so on.
- **Alternative:** a fixed limit on the gap between the busiest and least busy judge.
- **Why:** it shares work evenly while staying a flow problem. The 10 for expertise means a mismatch
  is worth it only when it moves a review to a judge with over 10 fewer reviews.

## 7. Coverage first, then fewest changes, then quality
- **Choice:** a repair never leaves out a review to avoid a change, and never makes an extra change
  to improve expertise or workload.
- **Alternative:** a trade-off, such as one change being worth three better matches.
- **Why:** the order is easy to explain to an organizer during an event.
- **Cost:** a poor match stays in the plan even when a better judge is free.

## 8. Compare repair with simple gap filling too
- **Choice:** the benchmark must include a method that keeps the plan and gives each open review to
  any free judge.
- **Why:** replanning from scratch is an easy opponent. In early simulated events with 200 teams and
  20 judges, gap filling covered as many reviews as repair. Repair did better only in some small
  events with strict expertise and no spare capacity.

## 9. Aim at events with strict expertise
- **Choice:** the main promise is: "When judges drop out, find the smallest fix, or show why no full fix
  exists." It is aimed at events where judges may only review topics they know.
- **Alternatives:** promise better coverage for every event, or fewer changes than replanning.
- **Why:** the [benchmark](benchmark.md) shows a clear gain only with strict expertise. Without it,
  simple gap filling is enough, and we say so.
- **Next:** make strict expertise a setting. For now it is added as conflicts, so a shortage message
  would wrongly say "conflict" when the real reason is expertise.
