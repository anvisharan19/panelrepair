# PanelRepair

When a hackathon judge drops out, PanelRepair fixes the judging plan while changing as few
assignments as possible.

**Status: early development.** Everything works on your own computer.
There is no live demo yet.

## The problem

Each team needs several reviews from different judges, matched by expertise and free of conflicts
of interest. If a judge leaves mid-event, organizers must reassign the unfinished reviews quickly.
Planning again from scratch can move judges who were not affected at all.

## Quick start

Needs Docker.

```
docker compose up -d --build --wait
```

Then open http://localhost:8200 and:

1. Choose **Fill in a sample event**, then **Create event**.
2. Work out the first plan and approve it.
3. Tick **Leaving** for Grace and find the smallest fix. Two of Chen's teams move to make room.
4. Try Hugo instead to see why some dropouts cannot be fully fixed.

The API can be tried at http://localhost:8200/docs.

## Tests

```
docker compose run --rm --build tests
```

This runs the Python style checks and tests against a real PostgreSQL, on a new database that is
removed afterwards. The web tests run each time the app image is built, or with `npm test` in `web`.

## Results

In 720 simulated events where judges may only review topics they know:

| | Simple gap filling | Full replanning | Repair |
|---|---|---|---|
| Events with reviews missed that could have been covered | 304 | 0 | 0 |
| Unaffected reviews moved, average per event | 0 | 30.0 | 1.1 |

When expertise is only a preference, simple gap filling is almost always enough: it fell short in 5
to 7 of 720 events. See [the benchmark](docs/benchmark.md) for the setup, limits and a mistake we
corrected.

## Roadmap

- [x] Project setup, tests and CI
- [x] Assignment solver, checked against OR-Tools
- [x] Repair after a dropout, with reasons when it is impossible
- [x] Benchmark: simple gap filling, full replanning and repair
- [x] Database, organizer approval and history
- [x] Web page with a before and after view
- [ ] Live demo

How it works: [the solver](docs/solver.md), [repair](docs/repair.md),
[the backend](docs/backend.md) and [the web page](docs/web.md). Design choices:
[docs/decisions.md](docs/decisions.md).

## Author

Ahana Sharan ([@anvisharan19](https://github.com/anvisharan19)). Licensed under [MIT](LICENSE).
