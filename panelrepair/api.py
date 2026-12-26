import os
import threading
from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from psycopg import Connection
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field, StringConstraints

from panelrepair import store
from panelrepair.model import Judge, Problem, Team

# Limits keep one request from using the solver for too long.
MAX_TEAMS, MAX_JUDGES = 300, 40
MAX_BODY_BYTES = 2_000_000

# Limits for the whole site, not per visitor: behind a proxy, a visitor's address can be faked.
EVENTS_PER_HOUR = int(os.environ.get("EVENTS_PER_HOUR", "100"))
PROPOSALS_PER_MINUTE = 20  # for each event
solver_slots = threading.BoundedSemaphore(2)
SOLVER_WAIT_SECONDS = 5

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class TeamIn(BaseModel):
    id: Name
    domain: Name


class JudgeIn(BaseModel):
    id: Name
    expertise: list[Name] = Field(max_length=20)
    capacity: int = Field(ge=0, le=MAX_TEAMS)


class PairIn(BaseModel):
    team_id: Name
    judge_id: Name


class Action(BaseModel):
    """`done_by` is shown in the history. It is typed in, not checked."""

    done_by: Name = "Organizer"


class EventIn(Action):
    name: Name
    teams: list[TeamIn] = Field(min_length=1, max_length=MAX_TEAMS)
    judges: list[JudgeIn] = Field(min_length=1, max_length=MAX_JUDGES)
    conflicts: list[PairIn] = Field(default=[], max_length=MAX_TEAMS * MAX_JUDGES)
    reviews_per_team: int = Field(default=3, ge=1, le=10)
    strict_expertise: bool = False


class ProposalIn(Action):
    leaving: list[Name] = Field(default=[], max_length=MAX_JUDGES)
    coming_back: list[Name] = Field(default=[], max_length=MAX_JUDGES)


class CompletedReview(Action, PairIn):
    pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Hosted databases may close idle connections, so check each one before using it.
    with ConnectionPool(
        os.environ["DATABASE_URL"],
        max_size=10,
        open=True,
        check=ConnectionPool.check_connection,
    ) as pool:
        with pool.connection() as conn:
            store.create_tables(conn)
        app.state.pool = pool
        yield


app = FastAPI(title="PanelRepair", lifespan=lifespan)


@app.exception_handler(store.NotFound)
def not_found(_: Request, error: store.NotFound) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=404)


@app.exception_handler(store.OutOfDate)
def out_of_date(_: Request, error: store.OutOfDate) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=409)


@app.exception_handler(store.TooMany)
def too_many(_: Request, error: store.TooMany) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=429)


@app.middleware("http")
async def protect(request: Request, call_next):
    size = request.headers.get("content-length")
    if size is None and "transfer-encoding" in request.headers:
        return JSONResponse({"detail": "Send a Content-Length header"}, status_code=411)
    if size and int(size) > MAX_BODY_BYTES:
        return JSONResponse({"detail": "That is too much data"}, status_code=413)

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path not in ("/docs", "/redoc"):  # these load their scripts from a CDN
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; font-src 'self' data:; img-src 'self' data:;"
            " frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
    return response


def connection(request: Request) -> Iterator[Connection]:
    """One transaction per request: saved if it succeeds, undone if anything fails."""
    with request.app.state.pool.connection() as conn:
        yield conn


# "function" saves the changes before the answer is sent, so success always means saved.
Database = Annotated[Connection, Depends(connection, scope="function")]


def organizer(
    event_id: UUID,
    conn: Database,
    key: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())],
) -> UUID:
    """The same answer for a wrong key and an unknown event, so ids cannot be guessed."""
    if not store.key_is_valid(conn, event_id, key.credentials):
        raise HTTPException(401, "Wrong event or organizer key")
    return event_id


EventId = Annotated[UUID, Depends(organizer, scope="function")]


@app.get("/api/health")
def health(conn: Database) -> dict[str, str]:
    conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/api/settings")
def settings() -> dict[str, bool]:
    return {"public_demo": os.environ.get("PUBLIC_DEMO", "").lower() == "true"}


@app.post("/api/events", status_code=201)
def create_event(body: EventIn, conn: Database) -> dict:
    """The organizer key is shown only once. Every other request for this event needs it."""
    try:
        problem = Problem(
            teams=tuple(Team(t.id, t.domain) for t in body.teams),
            judges=tuple(Judge(j.id, frozenset(j.expertise), j.capacity) for j in body.judges),
            conflicts=frozenset((c.team_id, c.judge_id) for c in body.conflicts),
            reviews_per_team=body.reviews_per_team,
            strict_expertise=body.strict_expertise,
        )
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    store.limit_events(conn, EVENTS_PER_HOUR)
    event_id, key = store.create_event(conn, body.name, problem, body.done_by)
    return {"id": event_id, "organizer_key": key}


@app.get("/api/events/{event_id}")
def get_event(event_id: EventId, conn: Database) -> dict:
    return store.get_event(conn, event_id)


@app.post("/api/events/{event_id}/proposals", status_code=201)
def propose(event_id: EventId, body: ProposalIn, conn: Database) -> dict:
    """Propose the first plan, or a repair when judges leave or come back."""
    store.limit_proposals(conn, event_id, PROPOSALS_PER_MINUTE)
    if not solver_slots.acquire(timeout=SOLVER_WAIT_SECONDS):
        raise HTTPException(503, "Many plans are being worked out. Try again in a few seconds.")
    try:
        return store.propose(conn, event_id, set(body.leaving), set(body.coming_back), body.done_by)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    finally:
        solver_slots.release()


@app.get("/api/events/{event_id}/proposals")
def list_proposals(event_id: EventId, conn: Database) -> list[dict]:
    return store.list_proposals(conn, event_id)


@app.post("/api/events/{event_id}/proposals/{proposal_id}/approve")
def approve(event_id: EventId, proposal_id: int, body: Action, conn: Database) -> dict:
    return store.approve(conn, event_id, proposal_id, body.done_by)


@app.post("/api/events/{event_id}/proposals/{proposal_id}/reject")
def reject(event_id: EventId, proposal_id: int, body: Action, conn: Database) -> dict:
    return store.reject(conn, event_id, proposal_id, body.done_by)


@app.post("/api/events/{event_id}/reviews/complete", status_code=204)
def complete_review(event_id: EventId, body: CompletedReview, conn: Database) -> None:
    store.complete_review(conn, event_id, body.team_id, body.judge_id, body.done_by)


@app.get("/api/events/{event_id}/history")
def history(event_id: EventId, conn: Database) -> list[dict]:
    return store.history(conn, event_id)


# The built web page. It is only there in the Docker image, so the API also runs without it.
WEB_PAGE = Path(__file__).parent.parent / "web" / "dist"
if WEB_PAGE.is_dir():
    app.mount("/", StaticFiles(directory=WEB_PAGE, html=True))
