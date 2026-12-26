# How the web page works

React, built with Vite and served by the same FastAPI app, so there is one address and one container.

| File | Job |
|---|---|
| `csv.js` | Reads the CSV files and names the row of every problem |
| `plan.js` | Turns an event and a proposal into rows for the screen |
| `Start.jsx` | Import files, or open an event with its access code |
| `EventPage.jsx` | Loads the event every 5 seconds and sends the organizer's actions |
| `Proposal.jsx` | What changes, why something is impossible, approve or reject |
| `Board.jsx` | One row per judge, one slot per review |

## CSV files

| File | Columns | Example row |
|---|---|---|
| Teams | `team`, `topic` | `T01,ai` |
| Judges | `judge`, `topics`, `capacity` | `Asha,ai;web,12` |
| Conflicts (optional) | `team`, `judge` | `T01,Asha` |

Separate columns with commas. Upper and lower case do not matter in topics. There are sample files in
[web/public/sample](../web/public/sample).

## Reading the board

| Slot | Meaning |
|---|---|
| Outlined | Review still to do |
| Filled, with a tick | Done, and locked |
| Green, with a plus | New after the fix |
| Red, crossed out | Lost because its judge is leaving |
| Orange, dashed | Moves to another judge so that the fix works |
| Empty, dashed | Room for one more review |

Every status has a mark, a line style or hidden text as well as a colour.

## Questions to be ready for

**Why check the files in the browser when the API checks too?** The page can point to the exact row at
once. The API never trusts the page, so it still checks everything itself.

**Why ask for updates instead of using WebSockets?** A plan changes a few times an hour, and a 5 second
delay is fine. The server still refuses approvals that are out of date.

**What stops an old answer from replacing a newer one?** Each refresh has a number, and only the latest
one may update the screen.

## Limits

- The access code is kept in this browser's local storage. On a shared computer, others could open the
  event.
- A finished review cannot be undone.
- The screens were checked by hand in one browser, at desktop and phone sizes. Automatic tests cover
  the CSV and plan logic, not the clicks.
