<p align="center">
  <img src="docs/assets/wtfnzb-adapter-logo.svg" alt="wtfnzb-adapter logo" width="160" height="160">
</p>

<h1 align="center">wtfnzb-adapter</h1>

<p align="center">
  <strong>Search WTFNZB from Prowlarr</strong>
</p>

<p align="center">
  <a href="https://github.com/edbfi/wtfnzb-adapter/actions/workflows/ci.yml?query=branch%3Amain"><img src="https://img.shields.io/github/actions/workflow/status/edbfi/wtfnzb-adapter/ci.yml?branch=main&amp;event=push&amp;label=CI&amp;style=flat" alt="CI on main"></a>
  <a href="https://github.com/python/cpython" title="CPython source"><img src="https://img.shields.io/badge/Python-3776AB?style=flat&amp;logo=python&amp;logoColor=white" alt="Python"></a>
  <a href="https://github.com/litestar-org/litestar" title="Litestar source"><img src="https://img.shields.io/badge/Litestar-EDB641?style=flat" alt="Litestar"></a>
  <a href="https://github.com/emmett-framework/granian" title="Granian source"><img src="https://img.shields.io/badge/Granian-2094F3?style=flat" alt="Granian"></a>
  <br>
  <a href="https://github.com/edbfi/wtfnzb-adapter/blob/main/LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--or--later-blue?style=flat" alt="License: AGPL-3.0-or-later"></a>
</p>

WTFNZB is a Usenet indexer that Prowlarr can't use directly. This small self-hosted service translates between the two, using your own WTFNZB account.

**This is an experiment.** New releases and TV shows work. Movie searches often fail, because the site's archive search [stops before it is done](docs/findings.md).

<p align="center">
  <img src="docs/assets/search.gif" alt="Prowlarr searching WTFNZB for a TV show through the adapter and listing its episodes" width="800">
</p>

## Quick start

You need [uv](https://docs.astral.sh/uv/), Linux or macOS, and a WTFNZB account.

1. Get the adapter and create two private files:

   ```sh
   git clone https://github.com/edbfi/wtfnzb-adapter
   cd wtfnzb-adapter
   (umask 077 && mkdir .state && touch .env .state/auth.json)
   ```

2. Put this in `.env`, with a key from `openssl rand -hex 24`:

   ```dotenv
   ADAPTER_API_KEY="your-new-key"
   ADAPTER_PUBLIC_URL="http://127.0.0.1:8765"
   WTFNZB_AUTH_FILE=".state/auth.json"
   WTFNZB_SITE_TIMEZONE="Europe/Copenhagen"
   ```

3. Sign in to WTFNZB in your browser and put this in `.state/auth.json`:

   ```json
   {
     "base_url": "https://your-wtfnzb-address",
     "api_key": "apikey in the example link on the site's /apihelp page",
     "user_id": "i in the same link, as a number",
     "session": "value of the PHPSESSID cookie"
   }
   ```

   If `i` isn't a number, change any `%3D` in it to `=` and decode it with `printf %s 'VALUE' | base64 -d`.

4. Start it:

   ```sh
   uv run litestar --app wtfnzb_adapter.app:create_app run --port 8765
   ```

If Prowlarr runs in a container or on another machine, add `--host 0.0.0.0` and use this machine's address in `ADAPTER_PUBLIC_URL`. Sonarr and your other apps must reach that address too, because they download from it.

## Add it to Prowlarr

1. Open **Indexers > Add Indexer** and choose **Generic Newznab**.
2. Set **Url** to your `ADAPTER_PUBLIC_URL` and **API Key** to your `ADAPTER_API_KEY`. Leave **Redirect** on.
3. Select **Test**, then **Save**.

Try a few searches before you sync it to other apps. For a TV show, use its exact title and select the TV category.

## Protect your account

- **Never guess your password.** WTFNZB warns that one wrong login blocks your IP address.
- **Run only one copy per account.** The adapter sends one request at a time, at least 10 seconds apart, and at most 60 an hour and 500 a day. These limits are a cautious guess, not WTFNZB's own.
- **Keep both files private.** They give access to your account and the adapter. Never expose the adapter to the internet without HTTPS.

When your session expires, the adapter stops contacting WTFNZB until you [renew it](docs/setup.md#expired-session). [Setup and operation](docs/setup.md) also covers searches, limits and settings.

## License

[AGPL-3.0-or-later](LICENSE). Third-party components and captured upstream material are excluded and keep their own terms and notices.
