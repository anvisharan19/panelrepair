# Putting it online

The app is one container and needs a PostgreSQL database. Any host that runs Docker works. This guide
uses two free plans: Render for the app and Neon for the database. Check their current limits first.

1. **Database:** create a Neon project in **Oregon**, the same region as the app. Choose **Connect**, turn
   **Connection pooling** off and copy the connection string.
2. **App:** in Render, choose **New > Blueprint** and pick this repository. It reads
   [render.yaml](../render.yaml).
3. When asked for `DATABASE_URL`, paste the connection string. Never put it in a file in this repository.
4. Open the address Render gives you and create the sample event.

| Setting | Meaning |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string. Required |
| `PORT` | Port to listen on. 8000 if not set |
| `PUBLIC_DEMO` | `true` shows a notice asking visitors to use made-up names |
| `EVENTS_PER_HOUR` | New events allowed per hour for the whole site. 100 if not set |

## What protects a public site

- At most 100 new events an hour, and 20 plans a minute for each event.
- At most two plans are worked out at once. Others wait up to 5 seconds, then are asked to try again.
- Requests over 2 MB are refused.
- Browsers are told to run only this site's own scripts and never to show it inside another page.

The limits cover the whole site because a visitor's address can be faked behind a proxy. The cost is that
one person could use up the hour's events for everyone, which is acceptable for a demo.

## Good to know

- Render's free plan sleeps after 15 minutes without visitors. The next visit takes about a minute.
- Old events are never deleted automatically. For a public demo, empty the database now and then.
