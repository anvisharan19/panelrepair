# PanelRepair

[![CI](https://github.com/anvisharan19/panelrepair/actions/workflows/ci.yml/badge.svg)](https://github.com/anvisharan19/panelrepair/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**When hackathon judges drop out, find the smallest fix to the judging plan, or show why no full fix exists.**

A hackathon with 60 teams and three reviews each has 180 judging slots to fill. Judges may only review
topics they know, and never a team they have a conflict with. When one leaves halfway, someone has to
rework the plan by hand while teams are waiting.

PanelRepair is for the organizers of events like that. It keeps every finished review, moves as few
others as possible, and changes nothing until an organizer approves.

**[Try the live demo](https://panelrepair.onrender.com)** with the sample event. It runs on a free plan, so the
first visit can take about a minute to wake it up. Use made-up names only.

![Grace leaves, two of Chen's teams move to make room for hers, and a second dropout turns out to be impossible to fix fully](docs/demo.gif)

## Features

- Import teams, judges and conflicts from CSV files, with the exact row of any mistake
- Find the fix with the fewest new assignments, and compare the plan before and after
- See which teams cannot be fully covered, why, and which topics need more judges
- Approve or reject every change, with a history that the app cannot edit
- Keep working safely when reviews finish, or two organizers approve, at the same moment

## Results

1,440 simulated events, half of them with strict expertise (judges only review topics they know). In
those 720:

| | Simple gap filling | Full replanning | PanelRepair |
|---|---|---|---|
| Events with reviews missed that could have been covered | 304 (42%) | 0 | 0 |
| Unaffected reviews moved, average per event | 0 | 30.0 | 1.1 |

**When it is not needed:** if expertise is only a preference, simple gap filling is almost always enough.
It fell short in 5 to 7 of the other 720 events.

A fix for 200 teams and 20 judges takes about 0.3 seconds on one laptop. The
[benchmark](docs/benchmark.md) explains the setup, its limits and a mistake we corrected.

## Quick start

Needs Docker.

```
docker compose up -d --build --wait
```

Then open http://localhost:8200 and:

1. Choose **Fill in a sample event**, then **Create event**.
2. Work out the first plan and approve it.
3. Tick **Leaving** for Grace and find the smallest fix. Two of Chen's teams move to make room.
4. Reject it and try Hugo instead, to see a dropout that cannot be fully fixed.

The API can be tried at http://localhost:8200/docs.

## How it works

Teams, judges and their free slots become a network, and each review is one unit of flow through it. A
min-cost flow algorithm, written from scratch, covers the most reviews with the fewest changes. When
some cannot be covered, the network's minimum cut shows exactly which teams and judges are the
bottleneck.

| Part | Built with | Read more |
|---|---|---|
| Solver and repair | Python | [Solver](docs/solver.md), [repair](docs/repair.md) |
| API and storage | FastAPI, PostgreSQL | [Backend](docs/backend.md) |
| Web page | React, Vite | [Web page](docs/web.md) |
| Tests and delivery | pytest, OR-Tools, Vitest, Docker, GitHub Actions | [Deploying](docs/deploy.md) |

The choices behind it, and what else was considered, are in the [decisions log](docs/decisions.md).

## Tests

```
docker compose run --rm --build tests
```

This runs the Python style checks and tests against a real PostgreSQL. They compare the solver with
Google OR-Tools on 1,500 random cases, and force simultaneous approvals to check that only one wins.
The web tests run each time the app image is built, or with `npm test` in `web`.

## Limits

- It has only been tested with simulated events, not at a real hackathon.
- It counts reviews per judge. It does not plan times or rooms.
- There are no user accounts. Anyone with an event's access code can approve changes.
- A finished review cannot be undone.

## Author

Ahana Sharan ([@anvisharan19](https://github.com/anvisharan19)). Licensed under [MIT](LICENSE).
