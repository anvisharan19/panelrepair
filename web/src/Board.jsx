import { count } from "./plan.js";

// Shown as text for screen readers, and as a mark so that status never depends on colour alone.
const STATUS = {
  open: { mark: "", text: "" },
  done: { mark: "✓", text: "done" },
  added: { mark: "+", text: "new" },
  moved: { mark: "", text: "moves to another judge" },
  cancelled: { mark: "", text: "needs a new judge" },
};

/** Each judge is a row of review slots. Empty slots show the room they have left. */
export default function Board({ rows, picked, toggle, complete }) {
  return (
    <ul className="board">
      {rows.map((judge) => {
        const away = judge.leaving || (!judge.available && !judge.comingBack);
        const spare = away ? 0 : Math.max(0, judge.capacity - judge.tiles.length);
        return (
          <li key={judge.id} className={away ? "judge away" : "judge"}>
            <div className="judge-info">
              <strong>{judge.id}</strong>
              <span className="help">{judge.expertise.join(", ")}</span>
              <span className="help">{state(judge, away, spare)}</span>
              {toggle && (
                <label className="check small">
                  <input
                    type="checkbox"
                    checked={picked.has(judge.id)}
                    onChange={() => toggle(judge.id)}
                    aria-label={`${judge.id} is ${judge.available ? "leaving" : "back"}`}
                  />
                  <span>{judge.available ? "Leaving" : "Back"}</span>
                </label>
              )}
            </div>
            <ul className="slots" aria-label={`Teams reviewed by ${judge.id}`}>
              {judge.tiles.map(({ team, status }) => (
                <li key={team}>
                  <Tile
                    team={team}
                    status={status}
                    onClick={complete && status === "open" ? () => complete(team, judge.id) : null}
                  />
                </li>
              ))}
              {Array.from({ length: spare }, (_, index) => (
                <li key={`spare ${index}`} className="tile spare" aria-hidden="true" />
              ))}
            </ul>
          </li>
        );
      })}
    </ul>
  );
}

function state(judge, away, spare) {
  if (judge.leaving) return "Leaving";
  if (away) return "Left";
  const room = spare === 0 ? "Full" : `Room for ${count(spare, "review")}`;
  return judge.comingBack ? `Back. ${room}` : room;
}

function Tile({ team, status, onClick }) {
  const { mark, text } = STATUS[status];
  const content = (
    <>
      {mark && <span aria-hidden="true">{mark}</span>}
      {team}
      {text && <span className="sr-only">, {text}</span>}
    </>
  );
  return onClick ? (
    <button className={`tile ${status}`} onClick={onClick}>
      {content}
    </button>
  ) : (
    <span className={`tile ${status}`}>{content}</span>
  );
}
