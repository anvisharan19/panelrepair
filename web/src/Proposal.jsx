import { useState } from "react";
import Board from "./Board.jsx";
import { Choice } from "./EventPage.jsx";
import { boardRows, changesByTeam, count, explainShortages } from "./plan.js";

export default function Proposal({ event, proposal, busy, approve, reject, again }) {
  const isFirst = event.assignments.length === 0;
  const [view, setView] = useState("after");
  const changes = changesByTeam(proposal);

  return (
    <section className="proposal" aria-labelledby="proposal-title">
      <h2 id="proposal-title">{title(proposal, isFirst)}</h2>
      <p>{summary(event, proposal, isFirst)}</p>

      {proposal.shortages.length > 0 && (
        <div className="notice bad">
          <strong>No plan can cover every review</strong>
          <ul>
            {explainShortages(event, proposal).map(({ teams, missing, reason, topics }) => (
              <li key={teams.join()}>
                {teams.join(", ")}: {count(missing, "review")} missing. {reason} One way to fix it is
                to find more judges for {topics.join(", ")}.
              </li>
            ))}
          </ul>
        </div>
      )}

      {proposal.outdated && (
        <p className="notice bad">
          The plan changed after this proposal was made, so it can no longer be approved.
        </p>
      )}
      <div className="row">
        {!proposal.outdated && (
          <button className="primary" disabled={busy} onClick={approve}>
            Approve this plan
          </button>
        )}
        <button disabled={busy} onClick={reject}>
          Reject
        </button>
        <button className="quiet" disabled={busy} onClick={again}>
          Work it out again
        </button>
      </div>

      {!isFirst && changes.length > 0 && (
        <div className="scroll">
          <table className="changes">
            <caption>What changes</caption>
            <thead>
              <tr>
                <th>Team</th>
                <th>Before</th>
                <th>After</th>
              </tr>
            </thead>
            <tbody>
              {changes.map(({ team, before, after }) => (
                <tr key={team}>
                  <th scope="row">{team}</th>
                  <td>{before.length ? <del>{before.join(", ")}</del> : "Missing a review"}</td>
                  <td>{after.length ? <ins>{after.join(", ")}</ins> : "No judge available"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="row between">
        <h3>{isFirst ? "The plan" : "The whole plan"}</h3>
        {!isFirst && (
          <Choice
            label="Compare plans"
            value={view}
            onChange={setView}
            options={{ before: "Before", after: "After" }}
          />
        )}
      </div>
      <Board rows={boardRows(event, proposal, view)} />
    </section>
  );
}

function title({ leaving, coming_back: back }, isFirst) {
  if (isFirst) return "Check the first plan";
  const parts = [
    leaving.length && `${leaving.join(", ")} leaving`,
    back.length && `${back.join(", ")} back`,
  ].filter(Boolean);
  return parts.length ? `Proposed fix: ${parts.join("; ")}` : "Proposed fix";
}

function summary(event, { added, cancelled, moved }, isFirst) {
  const needed = event.teams.length * event.reviews_per_team;
  if (isFirst) return `${added.length} of ${needed} reviews are covered.`;
  if (added.length + cancelled.length + moved.length === 0) return "No reviews need to change.";
  const others =
    moved.length === 0
      ? "Nobody else's reviews change."
      : `${count(moved.length, "review")} must move from other judges to make this work.`;
  const fix =
    added.length === 0 ? "nobody can take them" : `${count(added.length, "new assignment")} would be made`;
  return `${count(cancelled.length, "unfinished review")} lost a judge, and ${fix}. ${others}`;
}
