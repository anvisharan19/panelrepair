# How the backend works

FastAPI answers requests, PostgreSQL stores everything, and the solver only ever *proposes*. An
organizer decides.

```
create event -> propose -> approve -> reviews get completed
                   ^                          |
                   +---- judge drops out <----+
```

| Request | What it does |
|---|---|
| `POST /api/events` | Saves teams, judges and conflicts. Returns the organizer key once |
| `GET /api/events/{id}` | The event and its current plan |
| `POST /api/events/{id}/proposals` | Proposes the first plan, or a repair when `leaving` names judges |
| `GET /api/events/{id}/proposals` | All proposals, newest first |
| `POST .../proposals/{id}/approve` or `/reject` | The organizer's decision |
| `POST /api/events/{id}/reviews/complete` | Locks in a finished review |
| `GET /api/events/{id}/history` | The audit log |

Every request about an event needs `Authorization: Bearer <organizer key>`. You can try them all at
http://localhost:8200/docs.

## When things happen at the same time

Reviews keep finishing while an organizer reads a proposal. Three rules keep the plan correct:

1. **One transaction per request.** The plan, the judges and the history change together or not at all.
2. **Approvals lock the event.** They use `SELECT ... FOR UPDATE`, so a second approval waits, then sees
   that the plan version has gone up and is refused with `409`.
3. **Completing a review takes a shared lock.** Many reviews can finish side by side, but never in the
   middle of an approval. If a review that the proposal would remove was completed first, the approval
   is refused.

Completing any *other* review does not block an approval. Otherwise, in a busy event, every proposal
would be out of date before anyone could read it.

The tests hold the lock until both requests are waiting, then release them together.

## Questions to be ready for

**Why a version number and a lock?** The lock orders two approvals. The version tells the second one
that its proposal was made for an older plan.

**Why not update the plan straight away?** Moving people during an event has consequences the solver
cannot see, so a person decides.

**Can the history be trusted?** A database trigger refuses edits and deletions. Someone with full
database access could still remove the trigger, and `done_by` is a typed name, not a checked login.

## Limits

- One key per event, with no user accounts. Judges cannot sign in to complete their own reviews.
- A judge who left cannot be marked as back.
- Events are limited to 300 teams and 40 judges. There is no rate limit yet, so add one before putting
  this on the internet.
- Tables are created when the app starts. Changing them later will need a migration tool.
