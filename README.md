# PanelRepair

When a hackathon judge drops out, PanelRepair will fix the judging plan while changing as few
assignments as possible.

**Status: early development.** Only the project setup works so far. The assignment and repair
engine is next.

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

Needs Python 3.10 or newer. Use a virtual environment.

```
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest
```

## Roadmap

- [x] Project setup, tests and CI
- [ ] Assignment solver, checked against OR-Tools
- [ ] Repair after a dropout, with reasons when it is impossible
- [ ] Benchmark: simple greedy, full replanning and repair
- [ ] Database, organizer approval and history
- [ ] Web page with a before and after view
- [ ] Live demo

Design choices are in [docs/decisions.md](docs/decisions.md).

## Author

Ahana Sharan ([@anvisharan19](https://github.com/anvisharan19)). Licensed under [MIT](LICENSE).
