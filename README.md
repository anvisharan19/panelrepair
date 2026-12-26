# PanelRepair

When a hackathon judge drops out, PanelRepair fixes the judging plan while changing as few
assignments as possible.

**Status: early development.** Assignment and repair work as Python code.
There is no web page yet.

## The problem

Each team needs several reviews from different judges, matched by expertise and free of conflicts
of interest. If a judge leaves mid-event, organizers must reassign the unfinished reviews quickly.
Planning again from scratch can move judges who were not affected at all.

## Quick start

Needs Docker.

```
docker compose up -d --build --wait
```

Then open http://localhost:8200/api/health. API docs are at http://localhost:8200/docs.

## Tests

```
docker compose run --rm --build tests
```

This runs the style checks and all tests. To run them without Docker, use Python 3.10 or newer,
install `requirements-dev.txt`, then run `pytest`. Some Windows security settings block OR-Tools,
which the tests need; Docker avoids that.

## Roadmap

- [x] Project setup, tests and CI
- [x] Assignment solver, checked against OR-Tools
- [x] Repair after a dropout, with reasons when it is impossible
- [ ] Benchmark: simple gap filling, full replanning and repair
- [ ] Database, organizer approval and history
- [ ] Web page with a before and after view
- [ ] Live demo

How it works: [the solver](docs/solver.md) and [repair](docs/repair.md). Design choices:
[docs/decisions.md](docs/decisions.md).

## Author

Ahana Sharan ([@anvisharan19](https://github.com/anvisharan19)). Licensed under [MIT](LICENSE).
