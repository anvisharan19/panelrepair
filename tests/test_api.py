import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from panelrepair import api

EVENT = {
    "name": "Demo Hack",
    "teams": [{"id": "a", "domain": "ai"}, {"id": "b", "domain": "ai"}],
    "judges": [
        {"id": "x", "expertise": ["ai"], "capacity": 1},
        {"id": "y", "expertise": ["ai"], "capacity": 1},
        {"id": "z", "expertise": ["web"], "capacity": 2},
    ],
    "reviews_per_team": 1,
}


class Event:
    """One event and its key, to keep the tests short."""

    def __init__(self, client, **changes):
        created = client.post("/api/events", json={**EVENT, **changes})
        assert created.status_code == 201, created.text
        self.client = client
        self.id = created.json()["id"]
        self.url = f"/api/events/{self.id}"
        self.headers = {"Authorization": f"Bearer {created.json()['organizer_key']}"}

    def get(self, path=""):
        response = self.client.get(self.url + path, headers=self.headers)
        assert response.status_code == 200, response.text
        return response.json()

    def post(self, path, **body):
        return self.client.post(self.url + path, headers=self.headers, json=body)

    def propose(self, *leaving, coming_back=()):
        response = self.post("/proposals", leaving=leaving, coming_back=coming_back)
        assert response.status_code == 201, response.text
        return response.json()

    def approve(self, proposal):
        return self.post(f"/proposals/{proposal['id']}/approve", done_by="Asha")

    def complete(self, team, judge):
        return self.post("/reviews/complete", team_id=team, judge_id=judge)

    def plan(self):
        return {(a["team_id"], a["judge_id"]): a["completed"] for a in self.get()["assignments"]}


@pytest.fixture
def event(client):
    """An event with its first plan approved: x and y have one team each."""
    event = Event(client)
    assert event.approve(event.propose()).status_code == 200
    assert {judge for _, judge in event.plan()} == {"x", "y"}
    return event


def team_of(event, judge):
    return next(team for team, assigned in event.plan() if assigned == judge)


def test_health_reports_ok(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_dropout_is_repaired_only_after_approval(event):
    team, before = team_of(event, "x"), event.plan()
    proposal = event.propose("x")
    assert proposal["cancelled"] == [[team, "x"]]
    assert proposal["added"] == [[team, "z"]]
    assert proposal["moved"] == proposal["shortages"] == []
    assert event.plan() == before

    assert event.approve(proposal).json()["status"] == "approved"
    assert set(event.plan()) == (set(before) - {(team, "x")}) | {(team, "z")}
    available = {judge["id"]: judge["available"] for judge in event.get()["judges"]}
    assert available == {"x": False, "y": True, "z": True}


def test_judge_who_left_is_not_used_again(event):
    event.approve(event.propose("x"))
    event.approve(event.propose("y"))
    assert {judge for _, judge in event.plan()} == {"z"}


def test_judge_can_come_back_and_be_used_again(event):
    event.approve(event.propose("x"))
    before = event.plan()
    proposal = event.propose(coming_back=["x"])
    assert not proposal["added"] + proposal["cancelled"] + proposal["moved"]
    event.approve(proposal)
    assert event.plan() == before
    assert all(judge["available"] for judge in event.get()["judges"])
    event.approve(event.propose("z"))
    assert "x" in {judge for _, judge in event.plan()}


def test_only_a_judge_who_left_can_come_back(event):
    assert event.post("/proposals", coming_back=["x"]).status_code == 422
    event.approve(event.propose("x"))
    assert event.post("/proposals", leaving=["x"], coming_back=["x"]).status_code == 422


def test_completed_review_survives_its_judge_leaving(event):
    team = team_of(event, "x")
    assert event.complete(team, "x").status_code == 204
    event.approve(event.propose("x"))
    assert event.plan()[team, "x"] is True


def test_strict_expertise_is_saved_and_explained(client):
    event = Event(client, strict_expertise=True)
    event.approve(event.propose())
    proposal = event.propose("x")
    assert proposal["added"] == []
    assert "lacks the expertise" in proposal["shortages"][0]["message"]


def test_rejected_proposal_changes_nothing_and_cannot_be_approved(event):
    before, proposal = event.plan(), event.propose("x")
    assert event.post(f"/proposals/{proposal['id']}/reject").json()["status"] == "rejected"
    assert event.approve(proposal).status_code == 409
    assert event.plan() == before


def test_second_proposal_is_outdated_once_the_first_is_approved(event):
    first, second = event.propose("x"), event.propose("y")
    assert event.approve(first).status_code == 200
    assert event.approve(second).status_code == 409
    assert event.approve(first).status_code == 409
    outdated = {proposal["id"]: proposal["outdated"] for proposal in event.get("/proposals")}
    assert outdated[second["id"]] and not outdated[first["id"]]


def test_approval_is_refused_if_it_would_remove_a_review_completed_meanwhile(event):
    team, proposal = team_of(event, "x"), event.propose("x")
    event.complete(team, "x")
    response = event.approve(proposal)
    assert response.status_code == 409
    assert "completed in the meantime" in response.json()["detail"]
    assert event.plan()[team, "x"] is True


def test_other_reviews_completed_meanwhile_do_not_block_approval(event):
    proposal, team = event.propose("x"), team_of(event, "y")
    event.complete(team, "y")
    assert event.approve(proposal).status_code == 200
    assert event.plan()[team, "y"] is True


def together(event, *actions):
    """Hold the event's lock until every action is waiting, then let them all go at once."""
    with ThreadPoolExecutor(len(actions)) as pool:
        with psycopg.connect(os.environ["DATABASE_URL"]) as blocker:
            blocker.execute("SELECT 1 FROM events WHERE id = %s FOR UPDATE", (event.id,))
            started = threading.Barrier(len(actions) + 1)

            def run(action):
                started.wait()
                return action().status_code

            results = [pool.submit(run, action) for action in actions]
            started.wait()
            time.sleep(0.15)
        return [result.result(timeout=10) for result in results]


@pytest.mark.parametrize("attempt", range(5))
def test_only_one_of_two_simultaneous_approvals_wins(event, attempt):
    first, second = event.propose("x"), event.propose("y")
    codes = together(event, lambda: event.approve(first), lambda: event.approve(second))
    assert sorted(codes) == [200, 409]
    assert event.get()["plan_version"] == 2
    assert len(event.plan()) == 2


@pytest.mark.parametrize("attempt", range(5))
def test_completing_a_review_during_an_approval_never_loses_it(event, attempt):
    team, proposal = team_of(event, "x"), event.propose("x")
    completed, approved = together(
        event, lambda: event.complete(team, "x"), lambda: event.approve(proposal)
    )
    assert (completed, approved) in [(204, 409), (409, 200)]
    assert event.plan().get((team, "x"), False) is (completed == 204)


def test_history_records_every_change_once(event):
    team = team_of(event, "y")
    event.complete(team, "y")
    event.complete(team, "y")
    event.approve(event.propose("x"))
    entries = event.get("/history")
    assert [entry["action"] for entry in reversed(entries)] == [
        "event created",
        "proposal made",
        "proposal approved",
        "review completed",
        "proposal made",
        "proposal approved",
    ]
    assert entries[0]["done_by"] == "Asha"
    assert entries[0]["details"]["leaving"] == ["x"]


@pytest.mark.parametrize(
    "statement", ["UPDATE audit_log SET done_by = 'x'", "DELETE FROM audit_log"]
)
def test_history_cannot_be_edited(event, statement):
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="cannot be changed"):
            conn.execute(statement)


def test_key_is_required_and_only_opens_its_own_event(client, event):
    other = Event(client)
    assert client.get(event.url).status_code in (401, 403)
    assert client.get(event.url, headers=other.headers).status_code == 401
    unknown = "/api/events/00000000-0000-0000-0000-000000000000"
    assert client.get(unknown, headers=other.headers).status_code == 401
    proposal = event.propose("x")
    assert other.approve(proposal).status_code == 404
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        stored = conn.execute("SELECT key_hash FROM events WHERE id = %s", (event.id,)).fetchone()
    assert stored[0] not in event.headers["Authorization"]


def test_completing_a_review_that_is_not_in_the_plan_is_refused(event):
    assert event.complete("a", "z").status_code == 409


def test_unknown_judge_cannot_leave(event):
    assert event.post("/proposals", leaving=["nobody"]).status_code == 422


@pytest.mark.parametrize(
    "changes",
    [
        {"teams": []},
        {"teams": [{"id": "a", "domain": "ai"}] * 2},
        {"teams": [{"id": f"t{i}", "domain": "ai"} for i in range(301)]},
        {"judges": [{"id": "x", "expertise": [], "capacity": -1}]},
        {"conflicts": [{"team_id": "a", "judge_id": "nobody"}]},
        {"name": "  "},
    ],
)
def test_bad_events_are_rejected(client, changes):
    assert client.post("/api/events", json={**EVENT, **changes}).status_code == 422


def test_too_many_events_are_refused(client, monkeypatch):
    monkeypatch.setattr(api, "EVENTS_PER_HOUR", 0)
    assert client.post("/api/events", json=EVENT).status_code == 429


def test_too_many_proposals_for_one_event_do_not_affect_another(client, event, monkeypatch):
    other = Event(client)
    monkeypatch.setattr(api, "PROPOSALS_PER_MINUTE", 1)
    assert event.post("/proposals").status_code == 429
    assert other.post("/proposals").status_code == 201


def test_busy_solver_says_so_and_recovers(event, monkeypatch):
    monkeypatch.setattr(api, "SOLVER_WAIT_SECONDS", 0.01)
    with api.solver_slots, api.solver_slots:
        assert event.post("/proposals").status_code == 503
    for _ in range(3):  # a rejected request must give its slot back
        assert event.post("/proposals", leaving=["nobody"]).status_code == 422
    assert event.post("/proposals").status_code == 201


def test_oversized_and_unsized_requests_are_refused(client):
    assert client.post("/api/events", content=b"x" * 2_000_001).status_code == 413
    assert client.post("/api/events", content=iter([b"{}"])).status_code == 411


def test_pages_cannot_be_framed_or_run_foreign_scripts(client):
    policy = client.get("/api/health").headers["content-security-policy"]
    assert "default-src 'self'" in policy and "frame-ancestors 'none'" in policy


def test_demo_notice_is_off_unless_asked_for(client, monkeypatch):
    assert client.get("/api/settings").json() == {"public_demo": False}
    monkeypatch.setenv("PUBLIC_DEMO", "true")
    assert client.get("/api/settings").json() == {"public_demo": True}
