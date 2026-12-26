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

## 10. Strict expertise is a setting
- **Choice:** each event chooses strict or preferred expertise.
- **Alternative:** list every mismatch as a conflict, as the first benchmark did.
- **Why:** a shortage message should not say "conflict" when the reason is expertise. The benchmark
  gives the same results either way.

## 11. Propose first, then approve
- **Choice:** the solver saves a proposal, and only an approval changes the plan.
- **Why:** the organizer knows things the solver does not. It also gives a clear before and after.

## 12. Lock the event and check its version
- **Choice:** approvals lock the event row and check that the plan version has not changed.
- **Alternatives:** only a version check, or the strictest database isolation with retries.
- **Why:** completed reviews must also wait for approvals, and a lock is the simplest way to order both.

## 13. One key per event instead of accounts
- **Choice:** creating an event returns a random key. Only its hash is stored.
- **Alternative:** user accounts with passwords.
- **Why:** organizers can start at once, and there are no passwords to protect. The cost is that the
  history shows a typed name, not a checked identity.

## 14. Plain SQL
- **Choice:** SQL through psycopg, without an ORM.
- **Why:** the locks and transactions are the important part, and SQL shows them directly.

## 15. A returning judge changes nothing by default
- **Choice:** a judge who comes back becomes available, but gets work only if reviews are missing.
- **Alternative:** give back their old teams.
- **Why:** the teams already have new judges. Moving them again is the disruption we want to avoid.

## 16. Ask for updates every 5 seconds
- **Choice:** the page reloads the event every 5 seconds.
- **Alternative:** WebSockets.
- **Why:** plans change rarely, and the server already refuses approvals that are out of date.

## 17. Serve the page from the API
- **Choice:** one container serves both.
- **Alternative:** host the page separately.
- **Why:** one address, one thing to deploy, and no cross-site access rules.

## 18. Limits for the whole site, not per visitor
- **Choice:** cap new events per hour, plans per event, and plans worked out at once.
- **Alternative:** limit each visitor by address.
- **Why:** behind a proxy an address can be faked, and these limits do not store who visited.
