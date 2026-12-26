import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { readEvent } from "./csv.js";

const options = { reviews: 1, strict: true };
const teams = "team,topic\nT1,AI\nT2,Web";
const judges = "judge,topics,capacity\nAsha,ai; web,2";
const read = (files, extra) => readEvent({ teams, judges, ...files }, { ...options, ...extra });

describe("readEvent", () => {
  it("reads teams, judges and conflicts, ignoring case in topics", () => {
    const { event, problems, warnings } = read({ conflicts: "team,judge\nT1,Asha" });
    expect(problems).toEqual([]);
    expect(warnings).toEqual([]);
    expect(event).toEqual({
      teams: [{ id: "T1", domain: "ai" }, { id: "T2", domain: "web" }],
      judges: [{ id: "Asha", expertise: ["ai", "web"], capacity: 2 }],
      conflicts: [{ team_id: "T1", judge_id: "Asha" }],
    });
  });

  it("handles files saved by Excel: a hidden first character, quotes and blank lines", () => {
    const { event, problems } = read({ teams: '\uFEFFTeam,Topic\r\n"Nova, Inc",AI\r\n\r\n,\r\n' });
    expect(problems).toEqual([]);
    expect(event.teams).toEqual([{ id: "Nova, Inc", domain: "ai" }]);
  });

  it("names the row of every problem, counting blank lines", () => {
    const { problems } = read({
      teams: "team,topic\nT1,ai\n\nT1,web\nT3,",
      judges: "judge,topics,capacity\nAsha,ai,two\nBen,web,-1",
      conflicts: "team,judge\nT9,Asha\nT1,Nobody",
    });
    expect(problems).toEqual([
      "Teams file, row 5: topic is empty",
      "Teams file, row 4: T1 is listed twice",
      "Judges file, row 2: capacity must be a whole number",
      "Judges file, row 3: capacity must be a whole number",
      "Conflicts file, row 2: no team is called T9",
      "Conflicts file, row 3: no judge is called Nobody",
    ]);
  });

  it("explains a missing column and an empty file", () => {
    expect(read({ teams: "name;topic\nT1;ai" }).problems[0]).toContain("team, topic");
    expect(read({ teams: "team,topic\n" }).problems).toEqual(["Teams file has no teams"]);
  });

  it("warns when the event cannot work", () => {
    const files = { teams: "team,topic\nT1,robotics\nT2,ai\nT3,ai" };
    expect(read(files).warnings).toEqual([
      "No judge knows robotics, so those teams cannot be reviewed.",
      "Judges can do 2 reviews, but 3 are needed.",
    ]);
  });

  it("accepts the sample files", () => {
    const sample = (kind) => readFileSync(new URL(`../public/sample/${kind}.csv`, import.meta.url), "utf8");
    const files = { teams: sample("teams"), judges: sample("judges"), conflicts: sample("conflicts") };
    const { problems, warnings } = readEvent(files, { reviews: 3, strict: true });
    expect([...problems, ...warnings]).toEqual([]);
  });
});
