# Deployment

*Tymur Novikov: DevOps & document Q&A.*

GarageDesk runs on **Streamlit Community Cloud** (free), straight from this
GitHub repository. Every push to the deployed branch updates the app.

## How it is set up

| What | Where |
|---|---|
| Dependencies | `uv.lock` (Community Cloud installs from it with uv, the same versions as on our laptops and in CI) |
| Python | 3.12, chosen under *Advanced settings* when the app is created |
| Entry point | `app.py` |
| Secrets | the app's *Settings → Secrets*, never the repository (see below) |
| Logs | *Manage app* (bottom right of the app) shows the lines from `garagedesk/logs.py` |
| Tests | GitHub Actions (`.github/workflows/tests.yml`) runs all offline tests on every push and pull request |
| Look | `.streamlit/config.toml` (theme, and `server.enableStaticServing` for `static/`: the logo and the font files). No secrets in it; Community Cloud reads it from the repository |

## Secrets

In *Settings → Secrets*, in TOML:

```toml
GOOGLE_API_KEY = "..."
ADMIN_PASSWORD = "..."
# optional
TIMEZONE = "Europe/Lisbon"
LOG_LEVEL = "INFO"
# optional: Langfuse (without the keys it stays off)
LANGFUSE_PUBLIC_KEY = "..."
LANGFUSE_SECRET_KEY = "..."
LANGFUSE_BASE_URL = "..."
```

`config.setting()` reads each one from the environment first (`.env` locally)
and from Streamlit's secrets otherwise, so the same code runs on a laptop and in
the cloud. `.env` and `.streamlit/secrets.toml` are in `.gitignore`.

## Deploy it again from scratch

1. Sign in at share.streamlit.io with GitHub.
2. *Create app* → *Deploy a public app from GitHub*: repository
   `KofeMne/garagedesk`, branch `main`, main file `app.py`.
3. *Advanced settings*: Python 3.12, paste the secrets above.
4. *Deploy*. The first build takes a few minutes.

## Limits

- **Bookings do not survive a restart.** Community Cloud does not keep files
  written by the app, so `data/bookings.json` starts empty after each restart
  or new deploy. Enough for a demo; a hosted database behind the same
  `store.py` functions is the next step.
- The app sleeps after some days without visitors and wakes up on the next
  visit (about a minute).
- The time zone is set in config (`TIMEZONE`), because the cloud server runs in
  UTC (`garagedesk/clock.py`).
- Right after a restart, if the first visitor opens `/admin` directly, Streamlit
  runs `pages/admin.py` without `app.py` (no logo, the menu shows file names).
  Once the main page has been opened, `/admin` works. Open the main page first
  when checking the app.
