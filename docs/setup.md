# Setup and operation

Set variables in the environment or in `.env` in the working directory, then restart the adapter. The environment wins, but the [automatic session](#automatic-session) refuses a username or password that differs between the two.

## Settings

| Variable | Holds | Default |
| --- | --- | --- |
| `ADAPTER_API_KEY` | the key Prowlarr uses, at least 24 characters | required |
| `ADAPTER_PUBLIC_URL` | the address Prowlarr and your other apps use for the adapter | required |
| `WTFNZB_AUTH_FILE` | the path of the file with your WTFNZB session | required |
| `WTFNZB_SITE_TIMEZONE` | the timezone of dates on the site's pages, which don't name one | required |
| `ADAPTER_STATE_DIR` | the folder for the request count and lock | `.state` |

`Europe/Copenhagen` matched the site's feed in summer. Its winter time has not been checked. A wrong timezone only shifts the age of TV and movie results.

## Searches

| Search | What you get |
| --- | --- |
| Empty | The newest releases in the site's feed, normally 50. |
| TV | The show's releases from the site's TV catalogue. The title must match exactly one show. Season and episode are optional. |
| Movie or other text | At most five releases that contain every word. The site's archive search must finish, and often doesn't. |

- In Prowlarr's own search, select only TV categories for a show. Otherwise the adapter uses the archive search.
- Searches by IMDb, TVDB or other ID are refused.
- An error means the search could not be completed. It doesn't mean there are no releases.
- Sizes in TV and movie results are rounded by the site. Releases shown as 0 MB are left out.
- Movie searches can take a minute, because requests are spaced out. After 85 seconds the adapter gives up.

## Request limits

Run one adapter per WTFNZB account, with one worker, and keep its state folder. A second copy or a deleted folder starts a new count, and the account can then exceed the limits.

| Limit | Value |
| --- | --- |
| Requests at a time | 1 |
| Time between requests | at least 10 seconds |
| Requests per hour | 60 |
| Requests per day | 500 |

Searches, details and downloads all count. These are cautious guesses: WTFNZB has not published a limit.

Results are reused for 30 minutes, the feed for 5, and errors for 2 or until you renew the session. Failed requests are not repeated. After a site or connection error the adapter waits a minute. After a "too many requests" answer it waits as long as the site asks, or an hour if it doesn't say.

## Expired session

The adapter stops contacting WTFNZB when the site refuses the session. Sign in again in your browser, then replace `session` in the auth file and search again. The adapter can be running or stopped. A block saved by an older version stays until you replace the login while the adapter runs, or clear the block as below.

If nothing in the file changed, the adapter stays blocked. To try the same login again, stop the adapter, change `"auth_blocked":true` to `false` in `budget.json` in the state folder, and start it again. Leave the rest of that file alone.

> [!WARNING]
> If the site shows a ban or a challenge, resolve that in your browser first. Don't keep clearing the block.

## Automatic session

This is experimental, and sign-in after a session expires has not been tested. It needs Ego Lite running, with its `ego-browser` command. Add to `.env`:

```dotenv
ADAPTER_STATE_DIR=".state"
WTFNZB_BASE_URL="https://your-wtfnzb-address"
WTFNZB_USERNAME='your-login'
WTFNZB_PASSWORD='your-password'
```

> [!WARNING]
> Check the password before you run this. WTFNZB warns that one wrong login blocks your IP address. If the adapter could read the username or password in `.env` wrongly, it refuses and says why. A line that worked before may now be refused.

Write the username and password like this:

- Put them in single quotes.
- If one contains `'` or `\`, leave out the quotes.
- If it then starts with a quote, has a space at either end, or is refused, remove the line from `.env` and set the variable in the environment.

Restart the adapter after each change.

Stop the adapter and run `uv run wtfnzb-session`. It reuses the browser's session, or signs in once, and writes the auth file. If the adapter is still blocked after that, the session is probably the same as before: see [Expired session](#expired-session).

If it fails, look for `login-blocked` in the state folder:

- **The file is there:** it won't sign in again by itself. Find the cause in the browser, delete the file and wait an hour.
- **No file:** it didn't try to sign in. If the command printed a setup error, fix that. Otherwise a request limit or waiting time applies, so try again later.

`WTFNZB_AUTO_SESSION="true"` lets the running adapter do the same when a session is refused. Leave it off unless you can watch it.

## Network and secrets

Keep the adapter on a trusted network, or behind HTTPS. Newznab puts the API key in the address, so turn off query strings in your reverse proxy's logs.

`.env` and the auth file are not encrypted. Keep both at mode `0600`, and out of backups that others can read.

The adapter runs on Linux and macOS. For health checks, use `/health`. It never contacts WTFNZB.

## Development

```sh
uv python install 3.15
uv sync --locked
uv run prek install
uv run prek run --all-files --hook-stage manual
uv build
uv run python scripts/smoke.py
```

The adapter uses Python 3.14, and some hooks use 3.15. The `prek run` line runs formatting, lint, types and tests. None of it contacts WTFNZB. Use Conventional Commits, and fix type warnings in code, as the [typing policy](typing-policy.md) requires.
