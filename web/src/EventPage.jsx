import { useCallback, useEffect, useRef, useState } from "react";
import { request } from "./api.js";
import Board from "./Board.jsx";
import { boardRows, count, describe, teamRows } from "./plan.js";
import Proposal from "./Proposal.jsx";
import { accessCode, forgetEvent, saveName, savedName } from "./storage.js";

const REFRESH_MS = 5000;

export default function EventPage({ access }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [offline, setOffline] = useState("");
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState(savedName);
  const [picked, setPicked] = useState(() => new Set());
  const [layout, setLayout] = useState("judges");
  const [review, setReview] = useState(null);
  const latest = useRef(0);

  const send = useCallback(
    (path, options) => request(`/events/${access.id}${path}`, { key: access.key, ...options }),
    [access],
  );

  const refresh = useCallback(async () => {
    const turn = ++latest.current;
    try {
      const [event, proposals, history] = await Promise.all(
        ["", "/proposals", "/history"].map((path) => send(path)),
      );
      // A slower, older answer must not replace a newer one.
      if (turn !== latest.current) return;
      setData({ event, proposals, history });
      setOffline("");
    } catch (failure) {
      if (turn === latest.current) setOffline(failure.message);
    }
  }, [send]);

  useEffect(() => {
    refresh();
    const timer = setInterval(() => document.hidden || refresh(), REFRESH_MS);
    return () => clearInterval(timer);
  }, [refresh]);

  const act = async (path, body = {}) => {
    setBusy(true);
    setError("");
    try {
      await send(path, { method: "POST", body: { ...body, ...(name.trim() && { done_by: name }) } });
      return true;
    } catch (failure) {
      setError(failure.message);
      return false;
    } finally {
      await refresh();
      setBusy(false);
    }
  };

  if (!data) {
    return offline ? (
      <div className="notice bad" role="alert">
        <p>{offline}</p>
        <a href="#" onClick={() => forgetEvent(access.id)}>
          Remove this event from this browser
        </a>
      </div>
    ) : (
      <p>Loading the event</p>
    );
  }

  const { event, proposals, history } = data;
  const proposal = proposals[0]?.status === "pending" ? proposals[0] : null;
  const hasPlan = event.plan_version > 0;
  const done = event.assignments.filter((assignment) => assignment.completed).length;
  const short = hasPlan ? teamRows(event).filter((team) => team.missing > 0) : [];

  const toggle = (id) =>
    setPicked((previous) => {
      const next = new Set(previous);
      if (!next.delete(id)) next.add(id);
      return next;
    });
  const propose = async () => {
    const chosen = event.judges.filter((judge) => picked.has(judge.id));
    const ok = await act("/proposals", {
      leaving: chosen.filter((judge) => judge.available).map((judge) => judge.id),
      coming_back: chosen.filter((judge) => !judge.available).map((judge) => judge.id),
    });
    if (ok) {
      setPicked(new Set());
      window.scrollTo({ top: 0 });
    }
  };

  return (
    <>
      <div className="event-head">
        <div>
          <h1>{event.name}</h1>
          <p>
            {count(event.teams.length, "team")}, {count(event.judges.length, "judge")},{" "}
            {event.reviews_per_team} reviews each.{" "}
            {event.strict_expertise
              ? "Judges only review topics they know."
              : "Topics are matched when possible."}
          </p>
        </div>
        {hasPlan && (
          <p className="progress">
            <strong>
              {done} of {event.teams.length * event.reviews_per_team}
            </strong>{" "}
            reviews done
          </p>
        )}
      </div>

      {(error || offline) && (
        <p className="notice bad" role="alert">
          {error || `${offline} The plan below may be out of date.`}
        </p>
      )}

      {proposal && (
        <Proposal
          key={proposal.id}
          event={event}
          proposal={proposal}
          busy={busy}
          approve={() => act(`/proposals/${proposal.id}/approve`)}
          reject={() => act(`/proposals/${proposal.id}/reject`)}
          again={() =>
            act("/proposals", { leaving: proposal.leaving, coming_back: proposal.coming_back })
          }
        />
      )}

      {!proposal && !hasPlan && (
        <section className="empty">
          <h2>No plan yet</h2>
          <p>PanelRepair will match every team with judges. You can check the plan before it counts.</p>
          <button className="primary" disabled={busy} onClick={propose}>
            {busy ? "Working out the plan" : "Work out the first plan"}
          </button>
        </section>
      )}

      {!proposal && hasPlan && (
        <section>
          <div className="row between">
            <h2>Current plan</h2>
            <Choice
              label="Show the plan by"
              value={layout}
              onChange={setLayout}
              options={{ judges: "By judge", teams: "By team" }}
            />
          </div>
          {short.length > 0 && (
            <p className="notice bad">
              {count(short.length, "team")} short of reviews:{" "}
              {short.map((team) => `${team.id} (${team.missing} missing)`).join(", ")}
            </p>
          )}
          {layout === "judges" ? (
            <>
              <p className="help">
                Tick a judge who is leaving or back. Select a team when its review is done.
              </p>
              <Board
                rows={boardRows(event)}
                picked={picked}
                toggle={toggle}
                complete={(team, judge) => setReview({ team, judge })}
              />
            </>
          ) : (
            <TeamTable rows={teamRows(event)} />
          )}
        </section>
      )}

      {!proposal && picked.size > 0 && (
        <div className="action-bar" role="region" aria-label="Judge changes">
          <span>{[...picked].join(", ")}</span>
          <button className="quiet" onClick={() => setPicked(new Set())}>
            Clear
          </button>
          <button className="primary" disabled={busy} onClick={propose}>
            {busy ? "Finding the smallest fix" : "Find the smallest fix"}
          </button>
        </div>
      )}

      <div className="lower">
        <section>
          <h2>History</h2>
          <ol className="history">
            {history.slice(0, 50).map((entry, index) => (
              <li key={history.length - index}>
                <time dateTime={entry.at}>{new Date(entry.at).toLocaleTimeString()}</time>
                <span>
                  {describe(entry)}, by {entry.done_by}
                </span>
              </li>
            ))}
          </ol>
          {history.length > 50 && <p className="help">Showing the latest 50 of {history.length}.</p>}
        </section>
        <section>
          <h2>Access</h2>
          <label className="field">
            Your name, shown in the history
            <input
              maxLength={100}
              placeholder="Organizer"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                saveName(e.target.value);
              }}
            />
          </label>
          <AccessCode code={accessCode(access)} />
        </section>
      </div>

      {review && (
        <CompleteReview
          {...review}
          busy={busy}
          close={() => setReview(null)}
          confirm={async () => {
            await act("/reviews/complete", { team_id: review.team, judge_id: review.judge });
            setReview(null);
          }}
        />
      )}
    </>
  );
}

export function Choice({ label, value, onChange, options }) {
  return (
    <div className="choice" role="group" aria-label={label}>
      {Object.entries(options).map(([option, text]) => (
        <button key={option} aria-pressed={value === option} onClick={() => onChange(option)}>
          {text}
        </button>
      ))}
    </div>
  );
}

function TeamTable({ rows }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Team</th>
            <th>Topic</th>
            <th>Judges</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((team) => (
            <tr key={team.id}>
              <th scope="row">{team.id}</th>
              <td>{team.domain}</td>
              <td>
                {team.judges
                  .map(({ judge, completed }) => (completed ? `${judge} (done)` : judge))
                  .join(", ")}
                {team.missing > 0 && <strong className="missing"> {team.missing} missing</strong>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function AccessCode({ code }) {
  const [message, setMessage] = useState("");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setMessage("Copied");
    } catch {
      setMessage("Copying was blocked. Select the code and copy it.");
    }
  };
  return (
    <div>
      <p className="help">
        The access code opens this event on another device. Anyone who has it can approve changes, and
        it cannot be recovered if you lose it.
      </p>
      <details>
        <summary>Show access code</summary>
        <code className="access">{code}</code>
      </details>
      <button onClick={copy}>Copy access code</button> <span role="status">{message}</span>
    </div>
  );
}

function CompleteReview({ team, judge, busy, close, confirm }) {
  const dialog = useRef(null);
  useEffect(() => dialog.current.showModal(), []);
  return (
    <dialog ref={dialog} onClose={close} aria-labelledby="complete-title">
      <h2 id="complete-title">
        Is {judge}'s review of {team} done?
      </h2>
      <p>It stays in the plan even if {judge} leaves. This cannot be undone.</p>
      <div className="row">
        <button className="primary" disabled={busy} onClick={confirm}>
          Mark as done
        </button>
        <button onClick={() => dialog.current.close()}>Cancel</button>
      </div>
    </dialog>
  );
}
