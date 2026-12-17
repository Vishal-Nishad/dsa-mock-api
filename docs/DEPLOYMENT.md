# Deployment Plan — Free, No Credit Card

> **Status:** ready to deploy. The code changes in [§5](#5-code-changes-required-before-deploying)
> are made (2026-12-16). Free-tier terms below were checked on **2026-12-16**. Providers
> change these often, so re-check each one (links in [Sources](#10-sources)) before you deploy.

This is a personal revision tool. The hard requirement: **no money spent and no card
details given anywhere**, from question extraction to hosting.

---

## 1. Target architecture

```text
 Browser
    │  https://app.techarena.workers.dev
    ▼
 Cloudflare Worker ────────────── React (Vite) static assets
    │  /api/*  (Worker proxy, see §4)
    ▼
 Render free web service ──────── FastAPI (uvicorn)
    │                    │
    │ SQL (TLS)          ├── Groq API ............ extract question details (once per question)
    ▼                    ├── Jina Reader ......... render LeetCode pages (once per question)
 Neon free Postgres      └── OnlineCompiler.io ... Run / Submit code
```

| Piece | Service | Card needed? | Cost |
|---|---|---|---|
| Frontend | Cloudflare Workers (static assets) | No | Free |
| Backend | Render (free web service) | Officially no (see §3.2) | Free |
| Database | **Neon** (free plan) | No | Free |
| Question extraction | Groq API | No | Free tier |
| LeetCode page fetch | Jina Reader | No (no key needed) | Free |
| Code execution | OnlineCompiler.io | No | Free tier |

### Why Neon and not Aiven

Aiven's free Postgres was the original plan. It needs no card, but **it is powered off after
a period of inactivity and you have to power it back on manually in the Aiven console**.
A revision app that is opened a few times a week would keep finding its database off.

Neon's free plan also **scales to zero** (after 5 minutes idle), but it **wakes up
automatically** on the next connection, usually in under a second. Nothing has to be
restarted by hand. (Supabase free is the other option, but it pauses after a week of
inactivity and also needs a manual restore.)

---

## 2. Free-tier limits and what they mean for this app

| Service | Free limit | Effect on this app |
|---|---|---|
| **Render** | 512 MB RAM, 750 instance-hours/month, sleeps after **15 min** idle | First request after idle takes **~30–60 s** (cold start). One service running all month is ~744 h, inside 750. |
| **Neon** | 1 GB storage per project, 100 CU-hours/month, suspends after **5 min** idle (cannot be disabled on free) | Wakes on connect (<1 s). A question bank with submissions is a few MB. Writes fail (no bill) if 1 GB is ever exceeded. |
| **Groq** (`openai/gpt-oss-120b`) | 30 req/min, **1,000 req/day**, **8K tokens/min**, 200K tokens/day | One request per question, **only the first time it is opened**. The importer caps page text at 15,000 chars and asks for ≤3,000 output tokens to stay under 8K tokens/min. Opening many *new* questions within one minute can hit 429; wait a minute. |
| **Jina Reader** | ~20 req/min without a key | Only used for LeetCode (once per question). A free key (`JINA_API_KEY`) raises the limit. |
| **OnlineCompiler.io** | ~100,000 runs/month (sources disagree on concurrency) | One request per Run/Submit (all test cases in one request). Far more than personal use needs. |
| **Cloudflare Workers** | Static asset requests free and unlimited; 100K Worker requests/day (only `/api/*` runs the Worker) | Plenty. |

**Worst case latency** for opening a *new LeetCode* question right after everything was
idle: Render cold start (~30–60 s) + Neon wake (<1 s) + Jina render (~20 s) + Groq
(~2–20 s). Every later open of that question is served from Postgres.

---

## 3. Accounts to create (all without a card)

### 3.1 Neon (database)

1. Sign up at neon.com (GitHub or Google login). Choose the **Free** plan.
2. Create a project in the region closest to your Render region (e.g. both in Frankfurt or
   both in Singapore / Oregon).
3. Copy the connection string. Neon gives `postgresql://user:pass@host/db?sslmode=require`.
   This app uses psycopg 3, so change the scheme:

   ```text
   postgresql+psycopg://USER:PASSWORD@HOST/DBNAME?sslmode=require
   ```

   Use the **pooled** host (contains `-pooler`) for the app if available; use the
   **direct** host for running migrations.

### 3.2 Render (backend)

Render's pricing page says free web services need no card, but some users report being
asked for card verification during sign-up. **Sign up early and confirm you can create a
free web service without a card.** If Render insists on a card, stop: pick a different
host rather than adding one. Do not use Fly.io: it no longer has a free tier for new users
and requires a card.

### 3.3 Cloudflare (frontend)

Sign up at dash.cloudflare.com. Workers needs no card.

### 3.4 API keys

| Key | Where | Note |
|---|---|---|
| `GROQ_API_KEY` | console.groq.com/keys | Free tier; keep server-side only |
| `ONLINECOMPILER_API_KEY` | onlinecompiler.io dashboard | Free tier; keep server-side only |
| `JINA_API_KEY` | jina.ai (optional) | Only if 20 req/min is not enough |

---

## 4. Cross-site cookies: the one real deployment problem

Login uses a short-lived access token plus a **refresh-token cookie** set with
`SameSite=Lax` (`modules/auth/router.py`). Locally the frontend (`localhost:5173`) and
API (`localhost:8000`) count as the **same site**, so it works.

Deployed, the frontend is on `*.workers.dev` and the API on `*.onrender.com`. These are
**different sites**, so the browser will not send a `Lax` cookie on the frontend's API
calls. Refresh would fail and you would be logged out every 15 minutes.

**Fix: a Cloudflare Worker proxy (free).** The frontend Worker serves the React build and
forwards `/api/*` to Render. The browser then only talks to
`https://app.techarena.workers.dev`, so it is same-site: the `Lax` cookie keeps
working and CORS is no longer involved.

```js
// frontend: worker/index.js (simplified)
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname.startsWith("/api/")) {
      const target = new URL(url.pathname + url.search, env.BACKEND_ORIGIN);
      return fetch(new Request(target, request));
    }
    return env.ASSETS.fetch(request); // static files, index.html for app routes
  },
};
```

`BACKEND_ORIGIN` is set under `vars` in `wrangler.jsonc`, and the production build calls
relative URLs (`/api/v1/...`).

**Alternative (simpler, less reliable):** set the cookie to `SameSite=None; Secure` and
add the frontend origin to CORS. Safari and any browser that blocks third-party cookies will
still break refresh.

---

## 5. Code changes required before deploying

Done:

| # | Change | Where | Why |
|---|---|---|---|
| 1 | CORS origins come from `CORS_ORIGINS` (comma-separated; defaults to the local dev servers) | `core/config.py`, `main.py` | Only needed if you skip the proxy in §4; harmless either way |
| 2 | Worker proxy (Cloudflare Workers, as new Pages projects are no longer offered) | frontend `worker/index.js` + `wrangler.jsonc` | Keeps the refresh cookie same-site |
| 3 | Production build calls relative `/api/v1` | frontend `.env.production` | Calls go through the proxy |

Still to do on the hosts (not code):

| # | Change | Where | Why |
|---|---|---|---|
| 4 | Set `REFRESH_TOKEN_COOKIE_SECURE=True` | Render env vars | Cookie only over HTTPS |
| 5 | Run migrations yourself (§6.2) | your machine | Render free has no pre-deploy hook guarantee |

---

## 6. Step-by-step deployment

### 6.1 Before you start

- [ ] Everything works locally: login/refresh, opening a new LeetCode and a new GFG
      question, Run, Submit, mocks, progress.
- [ ] `uv run pytest tests -v` passes.
- [ ] `uv run python scripts/check_question_import.py` succeeds with your real keys.
- [ ] Code changes in §5 are done.

### 6.2 Database (Neon)

From your machine, point Alembic at Neon once, using the **direct** (non-pooler) URL:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://USER:PASSWORD@HOST/DBNAME?sslmode=require"
uv run alembic upgrade head
uv run python -m dsa_mock_api.scripts.seed_permissions
uv run python -m dsa_mock_api.scripts.seed_topics
uv run python -m dsa_mock_api.scripts.seed_questions          # Blind 75, Top 150, NeetCode 150
uv run python -m dsa_mock_api.scripts.import_question_details # statements + examples (~5 min)
Remove-Item Env:DATABASE_URL
```

`seed_questions` adds the 224 questions of the three collections (safe to run again).
`import_question_details` reads each LeetCode problem from the public mirror
(leetcode.doocs.org) in code: no Groq tokens, about a second per question.

After you register your account on the deployed app, make it admin the same way:

```powershell
$env:DATABASE_URL = "...neon url..."
uv run python -m dsa_mock_api.scripts.make_admin you@example.com
Remove-Item Env:DATABASE_URL
```

Alternative: copy your local database instead (questions, users and progress). Back it
up from Docker and restore it into Neon (`pg_restore` from PostgreSQL 19 tools):

```powershell
docker exec tech-arena-db pg_dump -U tech_arena_app -d tech_arena -Fc -f /tmp/all.dump
docker cp tech-arena-db:/tmp/all.dump backups\all.dump
pg_restore --no-owner --no-acl -d "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require" backups\all.dump
```

Use either the seed scripts or the restore, not both.

Run `uv run alembic upgrade head` against Neon again whenever a new migration is added.

### 6.3 Backend (Render)

Create a **Web Service** from the GitHub repo, instance type **Free**.

| Setting | Value |
|---|---|
| Runtime | Python 3 |
| Build command | `pip install uv && uv sync --frozen --no-dev` |
| Start command | `uv run --no-sync uvicorn dsa_mock_api.main:app --host 0.0.0.0 --port $PORT` |
| Health check path | `/api/v1/health` |
| Environment: `PYTHON_VERSION` | `3.12.8` (matches `.python-version` 3.12) |

Environment variables (Render → Environment; never commit them):

```dotenv
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@POOLER-HOST/DBNAME?sslmode=require
JWT_SECRET_KEY=<new long random value, not your local one>
REFRESH_TOKEN_COOKIE_SECURE=True
GROQ_API_KEY=...
ONLINECOMPILER_API_KEY=...
# optional
JINA_API_KEY=
```

Do **not** use `--reload` in production.

### 6.4 Frontend (Cloudflare Workers)

The dashboard no longer offers new Pages projects, so the frontend is a Worker with static
assets. `wrangler.jsonc` serves `dist/` with SPA fallback, and `worker/index.js` forwards
`/api/*` to `BACKEND_ORIGIN` (set under `vars` in `wrangler.jsonc`).

Workers & Pages → Create application → From Git repository → Continue with GitHub →
`tech-arena-web`.

| Setting | Value |
|---|---|
| Project name | `app` (must match `name` in `wrangler.jsonc`); account subdomain `techarena` → `app.techarena.workers.dev` |
| Build command | `npm run build` |
| Deploy command | `npx wrangler deploy` |

Node version comes from `.node-version` (22). No `VITE_API_BASE_URL` is needed:
`.env.production` sets `/api/v1`.

### 6.5 Smoke test after deploying

1. `https://<service>.onrender.com/api/v1/health` returns OK (first call may take ~1 min).
2. Register and log in through `https://app.techarena.workers.dev`.
3. Wait 16 minutes (access token expires), click around: you should **stay logged in**.
   If you are logged out, the refresh cookie is not reaching the API (see §4).
4. Open a never-opened LeetCode question: details and examples appear (~20–45 s the first
   time). Open it again: instant.
5. Run and Submit a solution.

---

## 7. Keeping it free

- **Do not add a card anywhere**, even "for verification". If a provider requires one,
  switch providers.
- Don't add a keep-alive pinger to stop Render sleeping. It isn't needed, and pings that
  touch the database would also keep Neon awake and use up compute hours.
- Neon will not charge on the free plan; at 1 GB, writes fail instead. Check usage in the
  Neon console now and then.
- Groq and OnlineCompiler free tiers return HTTP 429 when exceeded; the API turns these
  into clear error messages. Nothing is billed.

---

## 8. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| First request hangs ~1 min | Render cold start | Expected on free tier |
| Logged out every ~15 min | Refresh cookie not sent cross-site | Use the proxy in §4 |
| Question opens without examples | Import failed (blocked page, rate limit) | Check Render logs for `Automatic question enrichment failed`; it retries after 10 min, or call `POST /questions/{id}/import-details` as admin |
| `Groq rate limit reached` | >8K tokens/min or >1,000 requests/day | Wait a minute (or until the next day) |
| `Jina Reader rate limit reached` | >20 LeetCode imports/min | Wait a minute, or set `JINA_API_KEY` |
| `Code execution is not configured` (503) | `ONLINECOMPILER_API_KEY` missing | Set it in Render env vars |
| `could not connect` / SSL errors to DB | Wrong URL scheme or missing `sslmode=require` | Use `postgresql+psycopg://...?sslmode=require` |

---

## 9. Configuration reference

All settings are in `src/dsa_mock_api/core/config.py` and are read from environment
variables (or `.env` locally). See the README's *Environment variables* table for the
full list and defaults.

---

## 10. Sources

Checked 2026-12-16:

- Render free tier: <https://render.com/articles/platforms-with-a-real-free-tier-for-developers-in-2026>,
  card reports: <https://community.render.com/t/use-render-web-service-without-card/23252>
- Neon free plan: <https://neon.com/docs/introduction/free-plan>, <https://neon.com/faqs/free-plan-limits-and-quotas>
- Aiven free plan power-off: <https://aiven.io/docs/platform/concepts/free-plan>
- Groq rate limits: <https://console.groq.com/docs/rate-limits>
- Jina Reader limits: <https://jina.ai/reader>
- OnlineCompiler.io free tier: <https://freetier.co/directory/products/onlinecompilerio>
