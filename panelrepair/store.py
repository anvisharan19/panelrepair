"""Everything that reads or changes the database.

Each function takes an open connection and expects the caller to commit, so all its changes
are saved together or not at all.
"""

import hashlib
import hmac
import secrets
from pathlib import Path
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from panelrepair.model import Judge, Pair, Plan, Problem, Team
from panelrepair.repair import repair

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


class NotFound(Exception):
    pass


class OutOfDate(Exception):
    """Someone else changed the event first, so this action no longer makes sense."""


class TooMany(Exception):
    pass


def create_tables(conn: Connection) -> None:
    conn.execute("SELECT pg_advisory_xact_lock(7261)")  # one app copy at a time
    conn.execute(SCHEMA)


def create_event(conn: Connection, name: str, problem: Problem, done_by: str) -> tuple[UUID, str]:
    """Save an event and return its id and organizer key. The key itself is never stored."""
    key = secrets.token_urlsafe(32)
    event_id = conn.execute(
        "INSERT INTO events (name, key_hash, reviews_per_team, strict_expertise)"
        " VALUES (%s, %s, %s, %s) RETURNING id",
        (name, _hash(key), problem.reviews_per_team, problem.strict_expertise),
    ).fetchone()[0]
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO teams (event_id, id, domain) VALUES (%s, %s, %s)",
            [(event_id, team.id, team.domain) for team in problem.teams],
        )
        cursor.executemany(
            "INSERT INTO judges (event_id, id, expertise, capacity) VALUES (%s, %s, %s, %s)",
            [(event_id, j.id, sorted(j.expertise), j.capacity) for j in problem.judges],
        )
        cursor.executemany(
            "INSERT INTO conflicts (event_id, team_id, judge_id) VALUES (%s, %s, %s)",
            [(event_id, *pair) for pair in problem.conflicts],
        )
    details = {"teams": len(problem.teams), "judges": len(problem.judges)}
    _log(conn, event_id, done_by, "event created", details)
    return event_id, key


def limit_events(conn: Connection, per_hour: int) -> None:
    recent = conn.execute(
        "SELECT count(*) FROM events WHERE created_at > now() - interval '1 hour'"
    ).fetchone()[0]
    if recent >= per_hour:
        raise TooMany("Too many events were created in the last hour. Try again later.")


def limit_proposals(conn: Connection, event_id: UUID, per_minute: int) -> None:
    recent = conn.execute(
        "SELECT count(*) FROM proposals"
        " WHERE event_id = %s AND created_at > now() - interval '1 minute'",
        (event_id,),
    ).fetchone()[0]
    if recent >= per_minute:
        raise TooMany("Too many plans were worked out in the last minute. Wait a moment.")


def key_is_valid(conn: Connection, event_id: UUID, key: str) -> bool:
    row = conn.execute("SELECT key_hash FROM events WHERE id = %s", (event_id,)).fetchone()
    return row is not None and hmac.compare_digest(row[0], _hash(key))


def get_event(conn: Connection, event_id: UUID) -> dict:
    conn.execute("SELECT 1 FROM events WHERE id = %s FOR SHARE", (event_id,))
    cursor = conn.cursor(row_factory=dict_row)
    event = cursor.execute(
        "SELECT id, name, reviews_per_team, strict_expertise, plan_version"
        " FROM events WHERE id = %s",
        (event_id,),
    ).fetchone()
    for table, columns in {
        "teams": "id, domain",
        "judges": "id, expertise, capacity, available",
        "conflicts": "team_id, judge_id",
        "assignments": "team_id, judge_id, completed",
    }.items():
        # Table and column names come from the fixed list above, never from a request.
        event[table] = cursor.execute(
            f"SELECT {columns} FROM {table} WHERE event_id = %s ORDER BY 1, 2", (event_id,)
        ).fetchall()
    return event


def propose(
    conn: Connection, event_id: UUID, leaving: set[str], coming_back: set[str], done_by: str
) -> dict:
    """Work out a new plan and save it for approval. The current plan does not change.

    Without a current plan this gives the first one. The event stays share-locked, so no
    approval can slip in while the new plan is being worked out.
    """
    event = get_event(conn, event_id)
    problem = Problem(
        teams=tuple(Team(t["id"], t["domain"]) for t in event["teams"]),
        judges=tuple(
            Judge(j["id"], frozenset(j["expertise"]), j["capacity"]) for j in event["judges"]
        ),
        conflicts=frozenset((c["team_id"], c["judge_id"]) for c in event["conflicts"]),
        reviews_per_team=event["reviews_per_team"],
        strict_expertise=event["strict_expertise"],
    )
    current = frozenset((a["team_id"], a["judge_id"]) for a in event["assignments"])
    completed = frozenset(
        (a["team_id"], a["judge_id"]) for a in event["assignments"] if a["completed"]
    )
    already_left = {j["id"] for j in event["judges"] if not j["available"]}
    if not coming_back <= already_left:
        raise ValueError(f"These judges have not left: {sorted(coming_back - already_left)}")
    if both := leaving & coming_back:
        raise ValueError(f"Judges cannot leave and come back at once: {sorted(both)}")
    away = frozenset((already_left | leaving) - coming_back)
    result = repair(problem, Plan(current), completed, away)

    changes = {
        "added": sorted(result.added),
        "cancelled": sorted(result.cancelled),
        "moved": sorted(result.moved),
        "shortages": [
            {
                "teams": shortage.teams,
                "full_judges": shortage.full_judges,
                "needed": shortage.needed,
                "possible": shortage.possible,
                "message": str(shortage),
            }
            for shortage in result.shortages
        ],
    }
    proposal_id = conn.execute(
        "INSERT INTO proposals (event_id, base_version, leaving, coming_back, changes)"
        " VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (
            event_id,
            event["plan_version"],
            sorted(leaving),
            sorted(coming_back),
            Jsonb(changes),
        ),
    ).fetchone()[0]
    proposal = get_proposal(conn, event_id, proposal_id)
    _log(conn, event_id, done_by, "proposal made", _summary(proposal))
    return proposal


def list_proposals(conn: Connection, event_id: UUID) -> list[dict]:
    return _select_proposals(conn, "p.event_id = %s ORDER BY p.id DESC", (event_id,))


def get_proposal(conn: Connection, event_id: UUID, proposal_id: int) -> dict:
    found = _select_proposals(conn, "p.event_id = %s AND p.id = %s", (event_id, proposal_id))
    if not found:
        raise NotFound("No such proposal")
    return found[0]


def approve(conn: Connection, event_id: UUID, proposal_id: int, done_by: str) -> dict:
    """Make a proposal the current plan, unless something important changed since it was made."""
    # Approvals and completed reviews for this event now wait their turn.
    conn.execute("SELECT 1 FROM events WHERE id = %s FOR UPDATE", (event_id,))
    proposal = get_proposal(conn, event_id, proposal_id)
    _require_pending(proposal)
    if proposal["outdated"]:
        raise OutOfDate("The plan changed after this proposal was made. Make a new one.")

    removed = [tuple(pair) for pair in proposal["cancelled"] + proposal["moved"]]
    if finished := _completed(conn, event_id).intersection(removed):
        names = ", ".join(f"{team} by {judge}" for team, judge in sorted(finished))
        raise OutOfDate(f"Reviews were completed in the meantime: {names}. Make a new proposal.")

    with conn.cursor() as cursor:
        cursor.executemany(
            "DELETE FROM assignments WHERE event_id = %s AND team_id = %s AND judge_id = %s",
            [(event_id, *pair) for pair in removed],
        )
        cursor.executemany(
            "INSERT INTO assignments (event_id, team_id, judge_id) VALUES (%s, %s, %s)",
            [(event_id, *pair) for pair in proposal["added"]],
        )
    conn.execute(
        "UPDATE judges SET available = id <> ALL(%s) WHERE event_id = %s AND id = ANY(%s)",
        (proposal["leaving"], event_id, proposal["leaving"] + proposal["coming_back"]),
    )
    conn.execute("UPDATE events SET plan_version = plan_version + 1 WHERE id = %s", (event_id,))
    conn.execute("UPDATE proposals SET status = 'approved' WHERE id = %s", (proposal_id,))
    _log(conn, event_id, done_by, "proposal approved", _summary(proposal))
    return get_proposal(conn, event_id, proposal_id)


def reject(conn: Connection, event_id: UUID, proposal_id: int, done_by: str) -> dict:
    conn.execute("SELECT 1 FROM events WHERE id = %s FOR UPDATE", (event_id,))
    _require_pending(get_proposal(conn, event_id, proposal_id))
    conn.execute("UPDATE proposals SET status = 'rejected' WHERE id = %s", (proposal_id,))
    _log(conn, event_id, done_by, "proposal rejected", {"proposal": proposal_id})
    return get_proposal(conn, event_id, proposal_id)


def complete_review(
    conn: Connection, event_id: UUID, team_id: str, judge_id: str, done_by: str
) -> None:
    """Lock a review in. Doing it twice is harmless."""
    # Reviews can be completed side by side, but not in the middle of an approval.
    conn.execute("SELECT 1 FROM events WHERE id = %s FOR SHARE", (event_id,))
    pair = (event_id, team_id, judge_id)
    where = "event_id = %s AND team_id = %s AND judge_id = %s"
    if conn.execute(
        f"UPDATE assignments SET completed = true WHERE {where} AND NOT completed", pair
    ).rowcount:
        details = {"team": team_id, "judge": judge_id}
        _log(conn, event_id, done_by, "review completed", details)
    elif not conn.execute(f"SELECT 1 FROM assignments WHERE {where}", pair).fetchone():
        raise OutOfDate(f"{judge_id} is not assigned to {team_id} in the current plan")


def history(conn: Connection, event_id: UUID) -> list[dict]:
    return (
        conn.cursor(row_factory=dict_row)
        .execute(
            "SELECT at, done_by, action, details FROM audit_log"
            " WHERE event_id = %s ORDER BY id DESC",
            (event_id,),
        )
        .fetchall()
    )


def _select_proposals(conn: Connection, where: str, values: tuple) -> list[dict]:
    rows = (
        conn.cursor(row_factory=dict_row)
        .execute(
            "SELECT p.id, p.status, p.leaving, p.coming_back, p.changes, p.created_at,"
            " p.status = 'pending' AND p.base_version <> e.plan_version AS outdated"
            f" FROM proposals p JOIN events e ON e.id = p.event_id WHERE {where}",
            values,
        )
        .fetchall()
    )
    return [{**row.pop("changes"), **row} for row in rows]


def _require_pending(proposal: dict) -> None:
    if proposal["status"] != "pending":
        raise OutOfDate(f"This proposal was already {proposal['status']}")


def _completed(conn: Connection, event_id: UUID) -> set[Pair]:
    rows = conn.execute(
        "SELECT team_id, judge_id FROM assignments WHERE event_id = %s AND completed", (event_id,)
    )
    return set(rows.fetchall())


def _summary(proposal: dict) -> dict:
    counts = {name: len(proposal[name]) for name in ("added", "cancelled", "moved", "shortages")}
    judges = {name: proposal[name] for name in ("leaving", "coming_back")}
    return {"proposal": proposal["id"], **judges, **counts}


def _log(conn: Connection, event_id: UUID, done_by: str, action: str, details: dict) -> None:
    conn.execute(
        "INSERT INTO audit_log (event_id, done_by, action, details) VALUES (%s, %s, %s, %s)",
        (event_id, done_by, action, Jsonb(details)),
    )


def _hash(key: str) -> str:
    # The key is long and random, so a slow password hash would add nothing.
    return hashlib.sha256(key.encode()).hexdigest()
