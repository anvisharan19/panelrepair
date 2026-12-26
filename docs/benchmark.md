# Benchmark

All events are simulated. Nothing here comes from a real hackathon.

```
docker compose run --rm --build benchmark
```

It takes about a minute and writes [results/benchmark.json](../results/benchmark.json). The same
events are created every time; only the timings change.

## What is compared

| Method | What it does after judges leave |
|---|---|
| Gap filling | Keeps the plan and gives each open review to the best free judge |
| Gap filling, hardest first | The same, but serves the team with the fewest options next |
| Full re-solve | Locks completed reviews and plans everything else again |
| Repair | Covers the most reviews with the fewest new assignments |

## The simulated events

- 60 teams with 10 judges, or 200 teams with 20 judges. Each team needs 3 reviews.
- 10% or 30% of judges leave after about 40% of reviews are done.
- The judges who stay have 0%, 5% or 15% more capacity than needed.
- Expertise is a preference, or strict: judges only review topics they know.
- 5% of team and judge pairs have a conflict of interest.
- Each judge knows 2 of 5 topics. Every plan is complete before anyone leaves.

That is 24 scenarios and 1,440 events: 100 per small scenario and 20 per large one.

## Results

Events where a method missed reviews that could have been covered. "Impossible" means that no method
could cover everything.

| Expertise | Teams | Spare | Impossible | Best gap filling | Full re-solve | Repair |
|---|---|---|---|---|---|---|
| Strict | 60 | 0% | 197 of 200 | 119 of 200 | 0 | 0 |
| Strict | 60 | 5% | 193 of 200 | 119 of 200 | 0 | 0 |
| Strict | 60 | 15% | 182 of 200 | 55 of 200 | 0 | 0 |
| Strict | 200 | 0% | 7 of 40 | 5 of 40 | 0 | 0 |
| Strict | 200 | 5% | 4 of 40 | 6 of 40 | 0 | 0 |
| Strict | 200 | 15% | 5 of 40 | 0 of 40 | 0 | 0 |
| Preferred | both | all | 0 of 720 | 5 of 720 | 0 | 0 |

Reviews moved away from judges who were still there, on average per strict event:

| Teams | Full re-solve | Repair |
|---|---|---|
| 60 | 8.1 | 1.2 |
| 200 | 139.5 | 0.5 |

Median time for 200 teams on one laptop: gap filling 1 to 5 ms, full re-solve 183 ms, repair 217 ms.

## What it means

- **Strict expertise: use repair.** Gap filling missed reviews that could be covered in 304 of 720 events.
- **Expertise as a preference: gap filling is enough.** Repair helped in only 5 of 720 events.
- **Full re-solve covers as much as repair**, but moves many more reviews.
- **Small events break easily.** With 10 judges and strict expertise, losing even one usually made full
  coverage impossible, so knowing which teams are affected, and why, matters most there.

## A mistake we corrected

We set a rule before running: keep the claim "covers more reviews" only if repair beat the best gap
filling in at least 10% of events with 5% spare capacity.

The first run gave 4%, so the claim failed. We then found that most small strict events were already
impossible before any judge left, because topics were given to judges at random. We changed the setup
so that judges cover topics evenly and every plan starts complete. The rule stayed the same, and the
result became 26% (125 of 480).

Because the setup changed after a failing result, we also tried fewer conflicts. With strict expertise
and 5% spare capacity, gap filling missed reviews in this many events:

| Conflicts | 60 teams | 200 teams |
|---|---|---|
| 5% | 119 of 200 | 6 of 40 |
| 2% | 129 of 200 | 4 of 40 |
| 0% | 130 of 200 | 5 of 40 |

## Limits

- Real events may differ in size, topics, conflicts and how evenly expertise is spread.
- There are only 20 events per large scenario, so those rates are rough.
- A full re-solve could be made to move less. We compare with the plain version.
