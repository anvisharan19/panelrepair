"""Explain why some reviews cannot be assigned."""

from collections import defaultdict
from dataclasses import dataclass

from panelrepair.model import Pair
from panelrepair.solver import OpenWork


@dataclass(frozen=True)
class Shortage:
    """A group of teams that needs more reviews than its judges can give.

    Swapping reviews inside the group only changes which team goes without.
    """

    teams: tuple[str, ...]
    full_judges: tuple[str, ...]
    needed: int
    possible: int
    strict_expertise: bool = False

    def __str__(self) -> str:
        reviews = "review" if self.needed == 1 else "reviews"
        verb = "needs" if len(self.teams) == 1 else "need"
        text = f"{_names(self.teams)} still {verb} {self.needed} {reviews}, "
        text += f"but only {self.possible} can be given. "
        if self.full_judges:
            text += f"No room left: {_names(self.full_judges)}. Every other"
        else:
            text += "Every"
        reasons = "has a conflict or already reviews them"
        if self.strict_expertise:
            reasons = "lacks the expertise, has a conflict or already reviews them"
        return f"{text} available judge {reasons}."


def find_shortages(work: OpenWork, assigned: frozenset[Pair]) -> tuple[Shortage, ...]:
    """Group the teams that are short with everyone who could have helped them.

    `assigned` holds the open reviews and must already cover as many as possible.

    From a short team, step to each judge it could still use. That judge must be full, so step
    to the teams the judge is assigned to, as one of them could give up its place. Repeat until
    nothing new is found. This is the minimum cut of the flow network.
    """
    judges_of, teams_of = defaultdict(set), defaultdict(set)
    for team_id, judge_id in assigned:
        judges_of[team_id].add(judge_id)
        teams_of[judge_id].add(team_id)
    teams = {team.id: team for team in work.problem.teams}

    groups: list[tuple[set[str], set[str]]] = []
    for team in work.problem.teams:
        if len(judges_of[team.id]) == work.need(team):
            continue
        group_teams, group_judges, to_visit = {team.id}, set(), [team.id]
        while to_visit:
            team_id = to_visit.pop()
            for judge in work.judges:
                if judge.id in judges_of[team_id] or not work.allowed(teams[team_id], judge):
                    continue
                group_judges.add(judge.id)
                new_teams = teams_of[judge.id] - group_teams
                group_teams |= new_teams
                to_visit.extend(new_teams)
        # Groups that share a team or a judge have the same cause, so report them once.
        for other in [g for g in groups if g[0] & group_teams or g[1] & group_judges]:
            groups.remove(other)
            group_teams |= other[0]
            group_judges |= other[1]
        groups.append((group_teams, group_judges))

    return tuple(
        Shortage(
            teams=tuple(sorted(group_teams)),
            full_judges=tuple(sorted(group_judges)),
            needed=sum(work.need(teams[team_id]) for team_id in group_teams),
            possible=sum(len(judges_of[team_id]) for team_id in group_teams),
            strict_expertise=work.problem.strict_expertise,
        )
        for group_teams, group_judges in groups
    )


def _names(ids: tuple[str, ...], limit: int = 5) -> str:
    shown = ", ".join(ids[:limit])
    return shown if len(ids) <= limit else f"{shown} and {len(ids) - limit} more"
