import { useEffect, useMemo, useState } from "react";
import { request } from "./api.js";
import { readEvent } from "./csv.js";
import { count } from "./plan.js";
import { readAccessCode, savedEvents } from "./storage.js";

const KINDS = [
  { kind: "teams", label: "Teams", columns: "team, topic" },
  { kind: "judges", label: "Judges", columns: "judge, topics, capacity", hint: "Put ; between topics" },
  { kind: "conflicts", label: "Conflicts of interest (optional)", columns: "team, judge" },
];

export default function Start({ open, unknownEvent }) {
  const [saved] = useState(savedEvents);
  const [publicDemo, setPublicDemo] = useState(false);

  useEffect(() => {
    request("/settings").then(
      (settings) => setPublicDemo(settings.public_demo),
      () => {}, // only decides whether to show a notice
    );
  }, []);

  return (
    <div className="start">
      <section>
        <h1>Keep judging on track when a judge drops out</h1>
        <p className="lead">
          Import your teams and judges. When someone leaves, PanelRepair finds the smallest fix, or
          shows why no full fix exists. Nothing changes until you approve it.
        </p>
        {publicDemo && (
          <p className="notice">
            This is a public demo. Use made-up names, and do not rely on it for a real event.
          </p>
        )}
        {unknownEvent && (
          <p className="notice bad">This browser does not have access to that event. Open it below.</p>
        )}
        <NewEvent open={open} />
      </section>
      <aside>
        {saved.length > 0 && (
          <>
            <h2>Your events</h2>
            <ul className="plain">
              {saved.map((event) => (
                <li key={event.id}>
                  <a href={`#${event.id}`}>{event.name}</a>
                </li>
              ))}
            </ul>
          </>
        )}
        <OpenEvent open={open} />
      </aside>
    </div>
  );
}

function NewEvent({ open }) {
  const [name, setName] = useState("");
  const [reviews, setReviews] = useState(3);
  const [strict, setStrict] = useState(true);
  const [files, setFiles] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const result = useMemo(
    () => (files.teams && files.judges ? readEvent(contents(files), { reviews, strict }) : null),
    [files, reviews, strict],
  );

  const choose = async (kind, file) => {
    setError("");
    const text = file && (await file.text());
    setFiles((previous) => ({ ...previous, [kind]: file && { name: file.name, text } }));
  };

  const useSample = async () => {
    setError("");
    try {
      const loaded = await Promise.all(
        KINDS.map(async ({ kind }) => {
          const response = await fetch(`/sample/${kind}.csv`);
          if (!response.ok) throw new Error();
          return [kind, { name: `sample ${kind}.csv`, text: await response.text() }];
        }),
      );
      setFiles(Object.fromEntries(loaded));
      setName((current) => current || "Sample hackathon");
      setReviews(3);
      setStrict(true);
    } catch {
      setError("The sample files could not be loaded. Try again.");
    }
  };

  const create = async (submit) => {
    submit.preventDefault();
    setBusy(true);
    setError("");
    try {
      const body = { name, reviews_per_team: reviews, strict_expertise: strict, ...result.event };
      const created = await request("/events", { method: "POST", body });
      open({ id: created.id, key: created.organizer_key, name });
    } catch (failure) {
      setError(failure.message);
      setBusy(false);
    }
  };

  return (
    <form className="new-event" onSubmit={create}>
      <div className="row between">
        <h2>New event</h2>
        <button type="button" className="quiet" onClick={useSample}>
          Fill in a sample event
        </button>
      </div>
      <label className="field">
        Event name
        <input required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} />
      </label>

      {KINDS.map(({ kind, label, columns, hint }) => (
        <div className="file" key={kind}>
          <div>
            <strong>{label}</strong>
            <p className="help">
              CSV columns: <code>{columns}</code>. {hint && `${hint}. `}
              <a href={`/sample/${kind}.csv`} download>
                Download an example
              </a>
            </p>
          </div>
          <label className="button">
            {files[kind] ? files[kind].name : "Choose file"}
            <input
              type="file"
              accept=".csv,text/csv"
              aria-label={`${label} file`}
              onChange={(e) => choose(kind, e.target.files[0])}
            />
          </label>
        </div>
      ))}

      <div className="row">
        <label className="field short">
          Reviews per team
          <input
            type="number"
            min={1}
            max={10}
            required
            value={reviews}
            onChange={(e) => setReviews(Number(e.target.value))}
          />
        </label>
        <label className="check">
          <input type="checkbox" checked={strict} onChange={(e) => setStrict(e.target.checked)} />
          <span>Judges may only review topics they know</span>
        </label>
      </div>

      {result && <ImportResult result={result} />}
      {error && (
        <p className="notice bad" role="alert">
          {error}
        </p>
      )}
      <button className="primary" disabled={busy || !result || result.problems.length > 0}>
        {busy ? "Creating event" : "Create event"}
      </button>
    </form>
  );
}

const contents = (files) =>
  Object.fromEntries(Object.entries(files).map(([kind, file]) => [kind, file?.text]));

function ImportResult({ result: { event, problems, warnings } }) {
  if (problems.length > 0) {
    return (
      <div className="notice bad" role="alert">
        <strong>Fix {count(problems.length, "problem")} in your files, then choose them again</strong>
        <ul>
          {problems.slice(0, 8).map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
        {problems.length > 8 && <p>And {problems.length - 8} more.</p>}
      </div>
    );
  }
  return (
    <div className="notice" role="status">
      <strong>
        Ready: {count(event.teams.length, "team")}, {count(event.judges.length, "judge")},{" "}
        {count(event.conflicts.length, "conflict")}
      </strong>
      {warnings.map((warning) => (
        <p key={warning}>{warning}</p>
      ))}
    </div>
  );
}

function OpenEvent({ open }) {
  const [code, setCode] = useState("");
  const [error, setError] = useState("");

  const submit = async (event) => {
    event.preventDefault();
    const access = readAccessCode(code);
    if (!access) return setError("That is not a full access code. Copy all of it and try again.");
    try {
      const { name } = await request(`/events/${access.id}`, { key: access.key });
      open({ ...access, name });
    } catch (failure) {
      setError(
        failure.status === 401 || failure.status === 422
          ? "No event matches that access code."
          : failure.message,
      );
    }
  };

  return (
    <form onSubmit={submit}>
      <h2>Open an event</h2>
      <label className="field">
        Access code
        <input required autoComplete="off" value={code} onChange={(e) => setCode(e.target.value)} />
      </label>
      {error && (
        <p className="notice bad" role="alert">
          {error}
        </p>
      )}
      <button>Open event</button>
    </form>
  );
}
