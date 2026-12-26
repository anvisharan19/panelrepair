const pairKey = (team, judge) => JSON.stringify([team, judge]);
const pairKeys = (pairs) => new Set(pairs.map(([team, judge]) => pairKey(team, judge)));
const byName = (a, b) => a.localeCompare(b, undefined, { numeric: true });

/**
 * One row per judge with the teams they review.
 *
 * view "before" shows the current plan and marks what the proposal would take away.
 * view "after" shows the plan as it would be, and marks what is new.
 */
export function boardRows(event, proposal = null, view = "before") {
  const cancelled = pairKeys(proposal?.cancelled ?? []);
  const moved = pairKeys(proposal?.moved ?? []);
  const tiles = new Map(event.judges.map((judge) => [judge.id, []]));

  for (const { team_id: team, judge_id: judge, completed } of event.assignments) {
    const key = pairKey(team, judge);
    const removed = !completed && (cancelled.has(key) || moved.has(key));
    if (removed && view === "after") continue;
    let status = completed ? "done" : "open";
    if (removed) status = cancelled.has(key) ? "cancelled" : "moved";
    tiles.get(judge).push({ team, status });
  }
  if (view === "after") {
    for (const [team, judge] of proposal?.added ?? []) {
      // In a first plan everything is new, so marking it would say nothing.
      tiles.get(judge).push({ team, status: event.assignments.length ? "added" : "open" });
    }
  }

  return [...event.judges]
    .sort((a, b) => byName(a.id, b.id))
    .map((judge) => ({
      ...judge,
      leaving: proposal?.leaving.includes(judge.id) ?? false,
      comingBack: proposal?.coming_back.includes(judge.id) ?? false,
      tiles: tiles.get(judge.id).sort((a, b) => byName(a.team, b.team)),
    }));
}

/** One row per team in the current plan, with how many reviews it is missing. */
export function teamRows(event) {
  const reviews = new Map(event.teams.map((team) => [team.id, []]));
  for (const { team_id, judge_id, completed } of event.assignments) {
    reviews.get(team_id).push({ judge: judge_id, completed });
  }
  return [...event.teams]
    .sort((a, b) => byName(a.id, b.id))
    .map((team) => {
      const judges = reviews.get(team.id).sort((a, b) => byName(a.judge, b.judge));
      return { ...team, judges, missing: event.reviews_per_team - judges.length };
    });
}

/** One row per affected team: who no longer reviews it, and who does instead. */
export function changesByTeam(proposal) {
  const teams = new Map();
  const add = (pairs, side) => {
    for (const [team, judge] of pairs) {
      if (!teams.has(team)) teams.set(team, { team, before: [], after: [] });
      teams.get(team)[side].push(judge);
    }
  };
  add([...proposal.cancelled, ...proposal.moved], "before");
  add(proposal.added, "after");
  return [...teams.values()].sort((a, b) => byName(a.team, b.team));
}

/**
 * Explain shortages in as few lines as possible. Teams that nobody can take all have the same
 * problem, so they share one line. Teams competing for full judges stay in their own group.
 */
export function explainShortages(event, { shortages }) {
  const topics = new Map(event.teams.map((team) => [team.id, team.domain]));
  const nobodyLeft = shortages.filter((shortage) => shortage.full_judges.length === 0);
  const groups = shortages
    .filter((shortage) => shortage.full_judges.length > 0)
    .map(({ teams, full_judges, needed, possible }) => ({
      teams,
      missing: needed - possible,
      reason: `The judges who could help are full: ${full_judges.join(", ")}.`,
    }));
  if (nobodyLeft.length > 0) {
    groups.push({
      teams: nobodyLeft.flatMap((shortage) => shortage.teams).sort(byName),
      missing: nobodyLeft.reduce((sum, { needed, possible }) => sum + needed - possible, 0),
      reason: event.strict_expertise
        ? "Every available judge has a conflict, does not know the topic or already reviews them."
        : "Every available judge has a conflict or already reviews them.",
    });
  }
  return groups.map((group) => ({
    ...group,
    topics: [...new Set(group.teams.map((team) => topics.get(team)))].sort(),
  }));
}

export const count = (number, word) => `${number} ${word}${number === 1 ? "" : "s"}`;

export function describe({ action, details }) {
  switch (action) {
    case "event created":
      return `Created the event with ${count(details.teams, "team")} and ${count(details.judges, "judge")}`;
    case "review completed":
      return `Marked ${details.team}'s review by ${details.judge} as done`;
    case "proposal rejected":
      return `Rejected proposal ${details.proposal}`;
    default: {
      const verb = action === "proposal approved" ? "Approved" : "Made";
      const reasons = [
        details.leaving.length && `${details.leaving.join(", ")} leaving`,
        details.coming_back.length && `${details.coming_back.join(", ")} back`,
      ].filter(Boolean);
      const why = reasons.length ? ` (${reasons.join("; ")})` : "";
      return `${verb} proposal ${details.proposal}${why}: ${count(details.added, "new assignment")}`;
    }
  }
}
