# How repair works

## What goes in and out

**In:** the event as it is now, the current plan, the completed reviews, and the judges who left.

**Out:** the new plan, and what changed:

| Field | Meaning |
|---|---|
| `added` | New assignments |
| `cancelled` | Unfinished reviews of judges who left |
| `moved` | Unfinished reviews taken from judges who are still here |
| `shortages` | Why some reviews cannot be covered. Empty if all are |

## Steps

1. **Lock completed reviews.** They leave the network. The team needs fewer reviews, the judge has
   less room, and that judge cannot be given that team again.
2. **Remove judges who left.** Their completed reviews still count.
3. **Charge for change.** Keeping an assignment costs nothing extra. A new one costs more than all
   expertise and workload costs together, so one change always outweighs them.
4. **Run the solver.** It covers the most reviews first, so a change is made when a review needs it.

## Explaining a shortage

Start from a team that is short:

1. Find every judge the team could still use. Each must be full, or the solver would have used them.
2. Find the teams those judges are reviewing. One of them could give up its place.
3. Repeat until nothing new is found.

This group needs more reviews than its judges can give, and swapping inside it only changes which team
goes without. In flow terms, it is the **minimum cut**. An organizer sees:

> a, b still need 2 reviews, but only 1 can be given. No room left: x. Every other available judge has a
> conflict or already reviews them.

With strict expertise, the message also names missing expertise as a possible reason.

## Questions to be ready for

**Why not solve again from scratch?** It gives a good plan but ignores the current one, so it can move
judges who were never affected.

**Why not just fill the gaps?** Often that is enough. It fails when the only judge who can help is
full with a team that someone else could review. Repair finds that swap.

**Is it really the fewest changes?** Yes for this model: the fewest new assignments among plans that
cover the most reviews. Tests compare it with OR-Tools on 500 random dropouts.

**How do we know a shortage is real?** For each group in those 500 cases, OR-Tools solves the group
alone, with every other team removed, and still cannot cover more.

## Limits

- Expertise only causes a shortage when the event is set to strict expertise.
- Moving a review costs the same whenever it happens, even if the judge is about to start it.
