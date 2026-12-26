CREATE TABLE IF NOT EXISTS events (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name              text NOT NULL,
    key_hash          text NOT NULL,              -- SHA-256 of the organizer key
    reviews_per_team  int NOT NULL CHECK (reviews_per_team > 0),
    strict_expertise  boolean NOT NULL,
    plan_version      int NOT NULL DEFAULT 0,     -- goes up each time a proposal is approved
    created_at        timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS events_by_time ON events (created_at);

CREATE TABLE IF NOT EXISTS teams (
    event_id  uuid NOT NULL REFERENCES events,
    id        text NOT NULL,
    domain    text NOT NULL,
    PRIMARY KEY (event_id, id)
);

CREATE TABLE IF NOT EXISTS judges (
    event_id   uuid NOT NULL REFERENCES events,
    id         text NOT NULL,
    expertise  text[] NOT NULL,
    capacity   int NOT NULL CHECK (capacity >= 0),
    available  boolean NOT NULL DEFAULT true,
    PRIMARY KEY (event_id, id)
);

CREATE TABLE IF NOT EXISTS conflicts (
    event_id  uuid NOT NULL,
    team_id   text NOT NULL,
    judge_id  text NOT NULL,
    PRIMARY KEY (event_id, team_id, judge_id),
    FOREIGN KEY (event_id, team_id) REFERENCES teams,
    FOREIGN KEY (event_id, judge_id) REFERENCES judges
);

-- The current approved plan.
CREATE TABLE IF NOT EXISTS assignments (
    event_id   uuid NOT NULL,
    team_id    text NOT NULL,
    judge_id   text NOT NULL,
    completed  boolean NOT NULL DEFAULT false,
    PRIMARY KEY (event_id, team_id, judge_id),
    FOREIGN KEY (event_id, team_id) REFERENCES teams,
    FOREIGN KEY (event_id, judge_id) REFERENCES judges
);

CREATE TABLE IF NOT EXISTS proposals (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id      uuid NOT NULL REFERENCES events,
    base_version  int NOT NULL,                   -- the plan version it was made for
    status        text NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'approved', 'rejected')),
    leaving       text[] NOT NULL,
    coming_back   text[] NOT NULL,
    changes       jsonb NOT NULL,                 -- added, cancelled, moved, shortages
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS proposals_by_event ON proposals (event_id, id);

CREATE TABLE IF NOT EXISTS audit_log (
    id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id  uuid NOT NULL REFERENCES events,
    at        timestamptz NOT NULL DEFAULT now(),
    done_by   text NOT NULL,
    action    text NOT NULL,
    details   jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_log_by_event ON audit_log (event_id, id);

-- History can be added to, never edited.
CREATE OR REPLACE FUNCTION refuse_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'The audit log cannot be changed';
END $$;
CREATE OR REPLACE TRIGGER audit_log_is_append_only
    BEFORE UPDATE OR DELETE ON audit_log FOR EACH ROW EXECUTE FUNCTION refuse_change();
