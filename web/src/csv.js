import Papa from "papaparse";

const FILES = {
  teams: { columns: ["team", "topic"], label: "Teams file" },
  judges: { columns: ["judge", "topics", "capacity"], label: "Judges file" },
  conflicts: { columns: ["team", "judge"], label: "Conflicts file" },
};

/** Read one file. Returns its rows, each with the line it came from, and any problems. */
function readRows(kind, text) {
  const { columns, label } = FILES[kind];
  const { data, meta } = Papa.parse(text, {
    header: true,
    delimiter: ",",
    skipEmptyLines: false,
    transformHeader: (header) => header.trim().toLowerCase(),
    transform: (value) => value.trim(),
  });
  const missing = columns.filter((column) => !meta.fields?.includes(column));
  if (missing.length > 0) {
    return {
      rows: [],
      problems: [`${label}: the first line must have these columns: ${columns.join(", ")}`],
    };
  }
  const rows = data
    .map((row, index) => ({ ...row, line: index + 2 }))
    .filter((row) => columns.some((column) => row[column]));
  const problems = rows.flatMap((row) =>
    columns
      .filter((column) => !row[column])
      .map((column) => `${label}, row ${row.line}: ${column} is empty`),
  );
  return { rows, problems };
}

const topic = (value) => value.trim().toLowerCase();

function repeated(rows, column, label) {
  const seen = new Set();
  return rows.flatMap((row) => {
    const again = row[column] && seen.has(row[column]);
    seen.add(row[column]);
    return again ? [`${label}, row ${row.line}: ${row[column]} is listed twice`] : [];
  });
}

/**
 * Turn the CSV files into an event. `problems` must be fixed first; `warnings` are only advice.
 */
export function readEvent({ teams, judges, conflicts }, { reviews, strict }) {
  const teamFile = readRows("teams", teams);
  const judgeFile = readRows("judges", judges);
  const conflictFile = conflicts ? readRows("conflicts", conflicts) : { rows: [], problems: [] };
  const problems = [
    ...teamFile.problems,
    ...judgeFile.problems,
    ...conflictFile.problems,
    ...repeated(teamFile.rows, "team", "Teams file"),
    ...repeated(judgeFile.rows, "judge", "Judges file"),
  ];

  const event = {
    teams: teamFile.rows.map((row) => ({ id: row.team, domain: topic(row.topic ?? "") })),
    judges: judgeFile.rows.map((row) => {
      if (row.capacity && !/^\d+$/.test(row.capacity)) {
        problems.push(`Judges file, row ${row.line}: capacity must be a whole number`);
      }
      const expertise = (row.topics ?? "").split(";").map(topic).filter(Boolean);
      return { id: row.judge, expertise: [...new Set(expertise)], capacity: Number(row.capacity) };
    }),
    conflicts: conflictFile.rows.map((row) => ({ team_id: row.team, judge_id: row.judge })),
  };

  const teamIds = new Set(event.teams.map((team) => team.id));
  const judgeIds = new Set(event.judges.map((judge) => judge.id));
  for (const row of conflictFile.rows) {
    if (row.team && !teamIds.has(row.team)) {
      problems.push(`Conflicts file, row ${row.line}: no team is called ${row.team}`);
    }
    if (row.judge && !judgeIds.has(row.judge)) {
      problems.push(`Conflicts file, row ${row.line}: no judge is called ${row.judge}`);
    }
  }
  if (problems.length === 0 && event.teams.length === 0) problems.push("Teams file has no teams");
  if (problems.length === 0 && event.judges.length === 0) problems.push("Judges file has no judges");

  return { event, problems, warnings: problems.length ? [] : advice(event, reviews, strict) };
}

function advice(event, reviews, strict) {
  const warnings = [];
  const known = new Set(event.judges.flatMap((judge) => judge.expertise));
  const unknown = [...new Set(event.teams.map((team) => team.domain))].filter((t) => !known.has(t));
  if (unknown.length > 0) {
    const effect = strict ? "those teams cannot be reviewed" : "those teams get other judges";
    warnings.push(`No judge knows ${unknown.join(", ")}, so ${effect}.`);
  }
  const needed = event.teams.length * reviews;
  const possible = event.judges.reduce((sum, judge) => sum + judge.capacity, 0);
  if (possible < needed) {
    warnings.push(`Judges can do ${possible} reviews, but ${needed} are needed.`);
  }
  return warnings;
}
