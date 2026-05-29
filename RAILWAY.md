# Deploying the watchers to Railway

The two Python watchers (`index.py` for Crowdworks, `lancers.py` for Lancers)
are long-running pollers — a perfect fit for Railway. The frontend lives on
Vercel; this guide is only about the **backend**.

## Architecture

One Railway **project** with **two services**, both pointing at this repo:

| Service     | Start command       | Purpose                             |
| ----------- | ------------------- | ----------------------------------- |
| `cw`        | `python index.py`   | Watches Crowdworks → Slack + Sheet  |
| `lancers`   | `python lancers.py` | Watches Lancers → Slack + Sheet     |

Each service gets its own env vars (different Slack token per channel) but
both read the same Google Sheet.

## Prerequisites

1. **Rotate the Slack tokens** in `index.py` / `lancers.py`. The previously
   committed values are effectively leaked — generate fresh `xoxb-…` tokens
   in Slack and use the new ones below.
2. Make sure `service_account.json` is **not** in the repo (it's already
   gitignored — verify with `git ls-files service_account.json`).
3. Run `python login.py` **locally** once to get `lancers_cookies.json`.
   `login.py` uses Selenium + Chrome and is meant to stay on your machine;
   the cookies it produces get shipped to Railway as an env var.

## Step-by-step

### 1. Push the repo to GitHub

The root `requirements.txt` is what Railway will detect as a Python project.

### 2. Create the Railway project

- New Project → Deploy from GitHub Repo → pick this repo.
- Railway will create one service by default — rename it to `cw`.

### 3. Configure the `cw` service

- **Settings → Start Command**: `python index.py`
- **Variables**, add:
  ```
  CW_SLACK_BOT_TOKEN          xoxb-...
  CW_SLACK_CHANNEL_ID         C0ACHPMNU4F
  GOOGLE_SHEET_ID             1-PL8BvUVVczQ86XJY_e3wm8BMHs3fU4AzBeoI6Yryvk
  GOOGLE_SERVICE_ACCOUNT_JSON {"type":"service_account",...}
  ```
  For `GOOGLE_SERVICE_ACCOUNT_JSON` paste the entire contents of your local
  `service_account.json` as a single line. The script calls `json.loads` on it.
- Deploy. Logs should show `~~~~~ Count: 1 …` cycles.

### 4. Create the `lancers` service

- In the same project → New Service → GitHub Repo → same repo.
- Rename it to `lancers`.
- **Settings → Start Command**: `python lancers.py`
- **Settings → Volumes**: add a volume mounted at `/data` (any small size).
  This makes `posted_job_ids.json` survive redeploys.
- **Variables**, add:
  ```
  LANCERS_SLACK_BOT_TOKEN     xoxb-...
  LANCERS_SLACK_CHANNEL_ID    C0ADGTM2F5X
  GOOGLE_SHEET_ID             1-PL8BvUVVczQ86XJY_e3wm8BMHs3fU4AzBeoI6Yryvk
  GOOGLE_SERVICE_ACCOUNT_JSON {"type":"service_account",...}
  LANCERS_COOKIES_JSON        [{"name":"LANCERS","value":"…",…},…]
  STATE_DIR                   /data
  ```
  For `LANCERS_COOKIES_JSON` paste the entire contents of your local
  `lancers_cookies.json` (the array). The script writes it back to disk on
  startup if no cookie file exists yet.
- Deploy. Logs should show `Using Lancers cookies: …` then polling cycles.

### 5. When Lancers cookies expire

Cookies are valid until June 2026. After that:

1. Run `python login.py` locally to regenerate `lancers_cookies.json`.
2. Update the `LANCERS_COOKIES_JSON` env var on Railway with the new contents.
3. Redeploy the `lancers` service.

## Notes

- **Restart safety.** Both watchers start with a silent warm-up cycle, so a
  redeploy never re-notifies jobs that already existed. The Railway Volume on
  the Lancers service is just an extra safety net.
- **Discovery latency.** The watchers poll roughly every 3-5 seconds per
  category. New posts reach Slack and the sheet within one cycle.
- **Local dev still works.** With a `.env` file (copied from `.env.example`)
  the scripts run exactly as before — env vars take precedence, but the
  existing hardcoded fallback values still apply if no env var is set.
