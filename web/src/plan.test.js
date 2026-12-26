import { describe as group, expect, it } from "vitest";
import { boardRows, changesByTeam, describe, explainShortages, teamRows } from "./plan.js";
import { accessCode, readAccessCode } from "./storage.js";

const event = {
  reviews_per_team: 2,
  teams: [{ id: "T10", domain: "ai" }, { id: "T2", domain: "ai" }],
  judges: ["x", "y", "z"].map((id) => ({ id, expertise: ["ai"], capacity: 2, available: true })),
  assignments: [
    { team_id: "T10", judge_id: "x", completed: true },
    { team_id: "T2", judge_id: "x", completed: false },
    { team_id: "T10", judge_id: "y", completed: false },
  ],
};
const proposal = {
  leaving: ["x"],
  coming_back: [],
  cancelled: [["T2", "x"]],
  moved: [["T10", "y"]],
  added: [["T2", "y"], ["T10", "z"]],
};
const tiles = (rows) => Object.fromEntries(rows.map((row) => [row.id, row.tiles]));

group("boardRows", () => {
  it("marks what goes away before, and what is new after", () => {
    expect(tiles(boardRows(event, proposal, "before"))).toEqual({
      x: [{ team: "T2", status: "cancelled" }, { team: "T10", status: "done" }],
      y: [{ team: "T10", status: "moved" }],
      z: [],
    });
    expect(tiles(boardRows(event, proposal, "after"))).toEqual({
      x: [{ team: "T10", status: "done" }],
      y: [{ team: "T2", status: "added" }],
      z: [{ team: "T10", status: "added" }],
    });
    expect(boardRows(event, proposal)[0].leaving).toBe(true);
  });

  it("shows the plain plan without a proposal", () => {
    expect(tiles(boardRows(event)).x.map((tile) => tile.status)).toEqual(["open", "done"]);
  });
});

it("changesByTeam pairs each team's old and new judges", () => {
  expect(changesByTeam(proposal)).toEqual([
    { team: "T2", before: ["x"], after: ["y"] },
    { team: "T10", before: ["y"], after: ["z"] },
  ]);
});

it("teamRows counts missing reviews and sorts T2 before T10", () => {
  expect(teamRows(event).map(({ id, missing }) => [id, missing])).toEqual([["T2", 1], ["T10", 0]]);
});

it("describe explains a history entry", () => {
  const details = { proposal: 4, leaving: ["x"], coming_back: ["y"], added: 1 };
  expect(describe({ action: "proposal approved", details })).toBe(
    "Approved proposal 4 (x leaving; y back): 1 new assignment",
  );
});

it("access codes can be read back, and partial ones are refused", () => {
  const access = { id: "abc", key: "k_-1" };
  expect(readAccessCode(` ${accessCode(access)} `)).toEqual(access);
  expect(readAccessCode("abc")).toBeNull();
});

it("explainShortages puts teams nobody can take on one line, and keeps full judges apart", () => {
  const shortages = [
    { teams: ["T10"], full_judges: [], needed: 2, possible: 1 },
    { teams: ["T2"], full_judges: ["x"], needed: 2, possible: 1 },
    { teams: ["T2"], full_judges: [], needed: 2, possible: 0 },
  ];
  const lines = explainShortages(event, { shortages });
  expect(lines.map(({ teams, missing }) => [teams, missing])).toEqual([
    [["T2"], 1],
    [["T2", "T10"], 3],
  ]);
  expect(lines[0].reason).toContain("full: x");
  expect(lines[1].topics).toEqual(["ai"]);
});
