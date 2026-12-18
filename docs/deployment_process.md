# Deployment Process — Production Notes

What was done to put Tech Arena in production, why, and the engineering concepts behind
each step. Updated stage by stage.

| Stage | Service | Status |
|---|---|---|
| 1. Database | Neon (serverless Postgres, Singapore) | **Done** — schema at head, 224 questions imported |
| 2. Backend | Render (FastAPI, Singapore) | **Done** — `https://tech-arena-n7om.onrender.com`, health and register verified |
| 3. Frontend | Cloudflare Workers (static assets + `/api` proxy) | Next |

Step-by-step commands live in [DEPLOYMENT.md](DEPLOYMENT.md). This document explains them.

---

## 1. Target architecture

```mermaid
flowchart LR
    B[Browser] -->|HTTPS| CF[Cloudflare Worker<br/>React static assets]
    CF -->|/api/* proxied| R[Render<br/>FastAPI + uvicorn]
    R -->|SQL over TLS<br/>pooled connection| N[(Neon Postgres<br/>ap-southeast-1)]
    R --> G[Groq / OnlineCompiler]
    Dev[Developer laptop] -.->|SQL over TLS<br/>direct connection<br/>migrations + seeding| N
```

Two kinds of database clients reach Neon:

- **The app (Render)**: many short requests, all day, through the **pooled** endpoint.
- **The operator (laptop)**: a few long admin jobs (migrations, seeding), through the
  **direct** endpoint.

---

## 2. Neon: what "serverless Postgres" means

Neon separates **compute** (the Postgres process that runs queries) from **storage**
(where the data pages live).

```mermaid
flowchart TB
    C[Client] --> P[Neon proxy<br/>TLS, routes by host name]
    P --> CP[Compute<br/>Postgres process<br/>0.25–2 CU, autoscaled]
    CP --> S[(Storage layer<br/>durable, separate from compute)]
```

| Property | Effect |
|---|---|
| **Scale to zero** | Compute is suspended after 5 min idle (`SUSPENDED` in the console). Data is safe in storage. |
| **Cold start** | The first connection wakes the compute (`ACTIVE`), typically < 1 s. |
| **Autoscaling** | Compute size moves between 0.25 and 2 CU with load. |
| **Free plan limits** | 1 GB storage, 100 CU-hours/month. At the storage limit writes fail; nothing is billed. |

Why Neon was chosen:
- It's free without a card.
- It wakes automatically. Aiven's and Supabase's free tiers need a manual restart after
  being idle.

### Region choice: put the database next to the backend

One API request runs several SQL queries **sequentially**, so the network round-trip
time (RTT) between backend and database is paid once per query:

```
request latency ≈ app time + (number of queries × backend↔DB RTT)

Backend and DB in the same region:   10 queries × ~1 ms   =  ~10 ms
Backend in US, DB in Singapore:      10 queries × ~200 ms =  ~2 s
```

Neon has no India region, so **Singapore (ap-southeast-1)** was picked: it's the closest
to Delhi, and Render also offers it. **Rule: colocate the app and its database.** The
user→app distance is paid once per request; the app→DB distance is paid once per query.

---

## 3. Database connections and connection pooling

### 3.1 What a connection costs

A Postgres connection is a long-lived, authenticated session. Postgres serves **each
connection with its own OS process** (several MB of memory), and the server allows only a
limited number at once (`max_connections`).

Opening one is expensive. Before the first query can run:

```mermaid
sequenceDiagram
    participant App
    participant DNS
    participant Neon as Neon proxy / Postgres
    App->>DNS: resolve host name
    DNS-->>App: IP addresses (IPv6 + IPv4)
    App->>Neon: TCP handshake (1 RTT)
    App->>Neon: TLS handshake (1–2 RTT), SNI = host name
    App->>Neon: startup + SCRAM-SHA-256 auth (2–3 RTT)
    Neon-->>App: ready for query
    App->>Neon: SQL ...
```

Across Delhi→Singapore that is about **6 round trips ≈ 0.3–0.5 s before the first query**.
Paying that on every HTTP request would be far too slow, so connections are reused.
That reuse is **pooling**.

### 3.2 Two layers of pooling

```mermaid
flowchart LR
    subgraph Render process
        R1[request 1] --> SP
        R2[request 2] --> SP
        R3[request 3] --> SP
        SP[SQLAlchemy pool<br/>QueuePool, pool_pre_ping]
    end
    SP -->|few client connections| PB[PgBouncer<br/>Neon pooler, '-pooler' host]
    PB -->|fewer server connections| PG[(Postgres)]
```

| Layer | Where | What it solves |
|---|---|---|
| **App-side pool** (SQLAlchemy `QueuePool`) | Inside one app process (`database/session.py`) | Avoids reconnecting on every request. `pool_pre_ping=True` checks a connection before use, so one killed by Neon's idle suspend is replaced instead of failing the request. |
| **Server-side pool** (PgBouncer) | In front of Postgres (Neon's `-pooler` endpoint) | Many app processes or instances share a small number of real Postgres connections. Protects `max_connections` when you scale out. |

The app pool is per process. Ten instances × 5 connections each is already 50 real
connections. A server-side pooler multiplexes them, which is what makes horizontal
scaling safe for the database.

### 3.3 Pooling modes (PgBouncer)

| Mode | A server connection is lent for… | Trade-off |
|---|---|---|
| Session | The whole client session | Safest, least sharing |
| **Transaction** (Neon) | One transaction; returned at `COMMIT`/`ROLLBACK` | High sharing; **session state does not survive between transactions** |
| Statement | One statement | Breaks multi-statement transactions |

In transaction mode these break or behave unexpectedly:
- `SET` session variables
- temporary tables
- session advisory locks
- `LISTEN/NOTIFY`
- protocol-level prepared statements on older PgBouncer versions

The app uses none of them. Its row locks (`SELECT … FOR UPDATE`) are transaction-scoped,
so they are safe.

### 3.4 Direct vs pooled endpoint

Neon gives the same database two host names:

```
direct:  ep-raspy-truth-bi2e8ga3.c-5.ap-southeast-1.aws.neon.tech
pooled:  ep-raspy-truth-bi2e8ga3-pooler.c-5.ap-southeast-1.aws.neon.tech
```

| Use | Endpoint | Reason |
|---|---|---|
| Migrations (Alembic), seeding, `make_admin`, `pg_dump` | **Direct** (pooling off) | One long job on one connection. Migrations rely on a stable session for the whole run. |
| The running app (Render `DATABASE_URL`) | **Pooled** (pooling on) | Many short transactions from many requests. |

Fallback: if the app ever logs `prepared statement "…" does not exist`, switch the app to
the direct URL. At this app's scale the direct endpoint is also fine.

### 3.5 Pooling does not mix users' data

The database connection never knows which app user it serves. It always logs in as the
same role (`neondb_owner`). The user is identified **per HTTP request**:

```mermaid
sequenceDiagram
    participant U as User's browser
    participant API as FastAPI request
    participant DB as Postgres (any pooled connection)
    U->>API: GET /progress  (Authorization: Bearer JWT)
    API->>API: verify JWT → current_user.id = 7
    API->>DB: BEGIN; SELECT … WHERE user_id = 7; COMMIT
    DB-->>API: rows of user 7 only
    API-->>U: JSON
```

- **Stateless auth.** Identity travels with each request in a JWT (plus a refresh cookie).
  web2py-style server sessions store the user on the server instead; both approaches keep
  identity out of the DB connection.
- **Isolation comes from the query** (`WHERE user_id = :id`), not from which connection
  carried it.
- **Transactions are atomic and isolated.** A pooled connection is only handed to the next
  request after `COMMIT`/`ROLLBACK`, and uncommitted changes are never visible to others.

### 3.6 Race conditions are a separate concern

Races come from **concurrent requests** (a double-clicked Submit, two tabs refreshing a
token at once). They exist with or without a pooler. The defences sit in the code and
schema:

| Defence | Used for |
|---|---|
| Row lock `SELECT … FOR UPDATE` | Refresh-token rotation (a token can be used once), per-user AI limits, attempt updates |
| Unique constraints | One account per email; one hint per (question, level) |
| Transactions | All-or-nothing writes per request |

---

## 4. How the laptop talks to the hosted database

### 4.1 Pointing the code at Neon without editing `.env`

```powershell
$env:DATABASE_URL = '<direct Neon URL>'   # this terminal only
uv run alembic upgrade head
...
Remove-Item Env:DATABASE_URL              # back to local Docker DB
```

`core/config.py` uses **pydantic-settings**, which reads in priority order:

```
process environment variables   (highest)  ← $env:DATABASE_URL
.env file                                  ← local Docker URL
default in the Settings class   (lowest)
```

The same code therefore talks to local Docker or Neon depending only on configuration.
This is the **12-factor "config in the environment"** principle; Render injects
`DATABASE_URL` the same way. `migrations/env.py` reads `settings.DATABASE_URL` too, so
Alembic follows the same switch.

### 4.2 Anatomy of the connection URL

```
postgresql+psycopg://neondb_owner:PASSWORD@ep-…-bi2e8ga3.c-5.ap-southeast-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require
└──┬─────┘└──┬───┘  └────┬─────┘ └──┬───┘ └──────────────────┬────────────────────────┘ └──┬──┘ └──────────────────┬──────────────────┘
 dialect   driver       role      secret                    host                         database        connection options
```

| Part | Meaning |
|---|---|
| `postgresql+psycopg` | SQLAlchemy dialect + driver (psycopg 3). Neon shows plain `postgresql://`; SQLAlchemy needs the driver named. |
| `sslmode=require` | Traffic is encrypted with TLS. (`verify-full` would also verify the certificate chain and host name: stronger.) |
| `channel_binding=require` | SCRAM authentication is bound to this TLS session, so a man-in-the-middle cannot relay the login. |
| `hostaddr=…` | Optional: connect to this IP but keep `host` for TLS/SNI. Used for the IPv6 fix (§6). |

### 4.3 What happens when a Python script inserts rows

```mermaid
sequenceDiagram
    participant S as seed_questions.py
    participant ORM as SQLAlchemy Session
    participant D as psycopg driver
    participant N as Neon Postgres
    S->>ORM: query existing questions by leetcode_id
    ORM->>D: SELECT … FROM questions
    D->>N: SQL over the TLS connection
    N-->>S: existing rows
    S->>ORM: add missing Question objects / update changed fields
    S->>ORM: db.commit()
    ORM->>D: INSERT … / UPDATE … (unit of work, flushed in order)
    D->>N: BEGIN … COMMIT
    N-->>S: durable
```

- **ORM unit of work.** The script works with Python objects. SQLAlchemy tracks the
  changes and turns them into `INSERT`/`UPDATE` statements at flush/commit.
- **Idempotent seeding.** `seed_questions` looks up each catalog problem by `leetcode_id`
  and inserts it only if missing, otherwise updates it. Running it twice changes nothing
  ("Added 0, updated 0"). Production scripts must be safe to re-run after a crash.
- **Transaction granularity is a design choice:**
  - `seed_questions` commits **once at the end**: all 224 or nothing.
  - `import_question_details` commits **per question**: progress survives a failure, and a
    re-run only picks up questions whose `details_imported_at` is still empty.
- **External fetch, then write.** The importer downloads each problem from the public
  mirror, parses the HTML in code (`mirror_parser.py`, no AI), and stores the statement,
  constraints, examples (as sample test cases) and starter-code signature. That's about 2
  seconds per question, paced politely.

### 4.4 Why seed rather than copy the local database

| Option | Result |
|---|---|
| `pg_dump` local → `pg_restore` to Neon | Copies everything, including local users, password hashes, attempts and test data. |
| **Run migrations + seed scripts against Neon** (chosen) | Clean production DB: schema from migrations, reference data (permissions, topics, questions) from code. No personal or test data leaves the laptop. |

**Principle:** production reference data should be reproducible from code
(migrations + idempotent seeds), not hand-copied from a developer database.

---

## 5. Schema migrations (Alembic)

```mermaid
flowchart LR
    A[0bd03ec6b670<br/>initial schema] --> B[c9e053ca8959] --> C[…] --> H[b8d4f2a6c1e9<br/>NeetCode 150<br/>HEAD]
```

- Each migration file has a `revision` and a `down_revision`, which form a chain.
  `alembic_version` in the database stores the current revision, and `upgrade head`
  applies the missing links in order.
- **Transactional DDL.** Postgres can run `CREATE TABLE` and `ALTER TABLE` inside a
  transaction. This project runs **all pending migrations in one transaction**
  (`Will assume transactional DDL`).

  When the connection dropped mid-run (§6), Postgres rolled everything back. The
  database was left empty, never half-migrated, so a plain re-run was safe.

  MySQL auto-commits most DDL, so a failure there can leave a schema half-migrated. This
  is a common interview point.
- **Migrations are a separate deploy step**, run once by the operator, not on every app
  start. If several instances migrated at startup they could race each other, and Render's
  free plan has no guaranteed pre-deploy hook.
- **Order of a schema-changing release:** migrate the database first, then deploy code
  that uses the new columns. Keep migrations backward compatible (add columns before using
  them; drop them only after no code reads them). Old and new code can then briefly run
  side by side.

---

## 6. Incident: intermittent connection drops over IPv6

### Symptoms
- `alembic upgrade head` failed with
  `server closed the connection unexpectedly` at a **different migration on each run**.
- Some runs hung while connecting and had to be stopped with Ctrl+C.
- Neon showed nothing wrong, and the code had not changed.

### Diagnosis

```powershell
Resolve-DnsName ep-raspy-truth-bi2e8ga3.c-5.ap-southeast-1.aws.neon.tech
#  AAAA 2406:da18:…   (3 IPv6 addresses)
#  A    54.255.3.74   (3 IPv4 addresses)
Test-NetConnection <host> -Port 5432
#  RemoteAddress: 2406:da18:…   ← the OS chose IPv6
Test-NetConnection 54.255.3.74 -Port 5432
#  TcpTestSucceeded: True        ← IPv4 path works
```

| Observation | Conclusion |
|---|---|
| Failures at random points, not at one statement | Not a SQL or migration bug: a **transport** problem |
| Host has both AAAA and A records; Windows connected over IPv6 | The OS prefers IPv6 when both exist (RFC 6724 address selection) |
| Same symptom earlier with Groq (IPv6 stalled ~20 s; IPv4 fine) | The local network's IPv6 path is unreliable |

### Root cause

The IPv6 route between this network and AWS Singapore intermittently drops packets. A
short `Test-NetConnection` succeeds, but a connection held for tens of seconds eventually
hits a loss window:

- **Mid-transaction:** the TCP session dies and the server closes it.
- **While connecting:** the handshake stalls until a timeout.

The likely place is the ISP or home router's IPv6 handling. A common cause of this
pattern is a **path-MTU black hole**: large packets are silently dropped while small ones
pass, so small checks succeed and bigger transfers stall.

```mermaid
flowchart LR
    L[Laptop] -- "IPv6 (preferred by OS)<br/>intermittent packet loss ✗" --> N[(Neon)]
    L -- "IPv4<br/>stable ✓" --> N
```

### Fix

Force the IPv4 address while keeping the host name:

```powershell
$env:DATABASE_URL += '&hostaddr=54.255.3.74'
```

libpq uses `hostaddr` to open the TCP connection and still uses `host` for TLS **SNI**
and certificate checks. Neon's proxy routes a connection to the right database by the
SNI host name (the `ep-…` part), so dropping the host name entirely would break routing.
With `hostaddr` set, all migrations, seeds and 224 imports completed without a drop.

### Why this fix is local-only
- **It is only needed on this network.** Render's servers are in a datacenter with a
  healthy network path.
- **The IP is not stable.** Neon's IPs belong to AWS load balancers and can change.
  Hard-coding one in production config would break later. Re-resolve it if the laptop
  workaround stops working.
- The general alternative is to prefer IPv4 at the OS or socket level. The Groq client
  (`coach/llm.py`) does this by binding its socket to `0.0.0.0`, which forces IPv4.

### Lessons
- **Intermittent failures at varying points point to the network, not the code.**
- **Check which address family is actually used.** Dual-stack hosts can take a different
  path from the one you tested.
- **Transactional, idempotent operations made the retries safe.** No cleanup was needed
  after any failed run.

---

## 7. Security baseline (database)

| Practice | Status |
|---|---|
| Secrets only in environment variables, never in git or chat | `.env` is gitignored. Neon URLs are kept in a private note and set per terminal. |
| Encrypted transport | `sslmode=require` plus `channel_binding=require` |
| Separate secrets per environment | Production gets its own `JWT_SECRET_KEY`, never the local one |
| No personal data copied to production | Seeded from code (§4.4) |
| Least privilege | Improvement for later: the app uses the owner role. A production setup would give the app a role limited to DML, and keep DDL for the migration role. |
| Backups | Neon keeps history for point-in-time restore within its free window. Take a `pg_dump` (direct URL) before risky migrations. |

---

## 8. Interview quick reference

| Question | Short answer |
|---|---|
| Why pool connections? | Connections are expensive (process per connection, TCP+TLS+auth round trips) and limited. Reuse removes the handshake cost and caps load on the DB. |
| App-side vs server-side pool? | App pool = per process (SQLAlchemy). Server pool = shared across all instances (PgBouncer). You need the server pool once you scale out horizontally. |
| PgBouncer transaction mode caveats? | No session state across transactions: `SET`, temp tables, session advisory locks, `LISTEN`, (older) prepared statements. |
| Why a direct connection for migrations? | Long jobs need a stable session; poolers in transaction mode can swap the server connection. |
| Does pooling leak data between users? | No. Identity is per request (JWT). Isolation is in the `WHERE` clause and the transaction. The DB role is the same for everyone. |
| How do you prevent double-submit races? | Row locks (`FOR UPDATE`), unique constraints, idempotent operations, and transactions. |
| Why is transactional DDL valuable? | A failed migration rolls back completely: no half-applied schema. (Postgres yes; MySQL mostly no.) |
| Where should the DB live relative to the app? | Same region: latency is paid per query, not per request. |
| Serverless DB trade-off? | Scale to zero saves cost but adds cold-start latency. Use `pool_pre_ping` and accept a slower first request. |
| How do you debug "connection closed unexpectedly" at random points? | Suspect the network: check DNS (A vs AAAA), which address family is used, and test IPv4 vs IPv6 separately. |
| Config across environments? | 12-factor: the same code, with config from environment variables (`DATABASE_URL`) and secrets never in the repo. |

---

## 9. Backend on Render

### 9.1 What Render runs

```mermaid
flowchart LR
    GH[GitHub main] -->|push triggers deploy| BLD[Build<br/>pip install uv<br/>uv sync --frozen --no-dev]
    BLD --> IMG[Immutable build artifact]
    IMG --> RUN[Start<br/>uvicorn dsa_mock_api.main:app<br/>--host 0.0.0.0 --port $PORT]
    RUN --> HC{Health check<br/>/api/v1/health}
    HC -->|200| LIVE[Traffic switched to new version]
    HC -->|fails| OLD[Old version keeps serving]
```

| Setting | Value | Why |
|---|---|---|
| Build | `pip install uv && uv sync --frozen --no-dev` | `--frozen` installs exactly the versions in `uv.lock`, so production matches what was tested (**reproducible builds**). `--no-dev` leaves out pytest and ruff: a smaller, safer image. |
| Start | `uv run --no-sync uvicorn … --host 0.0.0.0 --port $PORT` | `0.0.0.0` listens on all interfaces; `127.0.0.1` would be unreachable from Render's router. `$PORT` is assigned by the platform. `--no-sync` stops installs at start time. No `--reload` (dev-only file watcher). |
| Health check | `/api/v1/health` | Render routes traffic to a new deploy only after this returns 200. A broken build never replaces a working one (**zero-downtime deploy**). The endpoint doesn't touch the database, so checks don't keep Neon awake. |
| Region | Singapore | Same region as Neon (§2). |
| `DATABASE_URL` | **Pooled** Neon URL, no `hostaddr` | Many short app transactions (§3.4). The IPv6 workaround (§6) was only for the laptop's network. |

### 9.2 Configuration and secrets

- **The same code runs locally and on Render.** Only the environment variables differ
  (12-factor config):
  - `DATABASE_URL`
  - `JWT_SECRET_KEY`: a new random value for production. Whoever holds it can create a
    login token for any account, so it is never shared with local or development
    environments.
  - `REFRESH_TOKEN_COOKIE_SECURE=True`: the refresh cookie is sent only over HTTPS.
  - `GROQ_API_KEY`, `ONLINECOMPILER_API_KEY`
  - `PYTHON_VERSION`
- Secrets live in Render's environment settings, never in git. Every other setting falls
  back to the code defaults in `core/config.py`.

### 9.3 Stateless service

The API process keeps no user state in memory:
- Identity is in the JWT and the refresh cookie.
- Data is in Postgres.

So the platform can stop, restart, or redeploy the process at any time without logging
anyone out. The same property allows **horizontal scaling**: several identical instances
behind a load balancer, with the database pooler (§3.2) absorbing the extra connections.

### 9.4 Free-plan behaviour

| Behaviour | Effect | Production equivalent |
|---|---|---|
| Sleeps after 15 min without traffic | First request after idle takes ~30–60 s (**cold start**) | Paid plans keep a minimum of one instance always running |
| 512 MB RAM, shared CPU | Fine for a small group | Scale vertically (bigger instance) or horizontally (more instances) |
| Random suffix in URL (`-n7om`) | Name was taken; hidden behind the Cloudflare proxy anyway | Custom domain |

Worst case after everything is idle: Render wake (~30–60 s) + Neon wake (< 1 s).

### 9.5 Release discipline

- Auto-deploy is on: **every push to `main` is a production release.**
- A release with a new migration follows this order:
  1. Run `alembic upgrade head` on Neon (direct URL).
  2. Push the code.

  Migrations stay backward compatible, so the old code keeps working during the switch
  (§5).
- Rollback: Render can redeploy an earlier successful build from its dashboard. A
  database change is rolled back separately (a new migration or a `downgrade`), which is
  why backward-compatible migrations matter.

### 9.6 Verification done

1. `GET /api/v1/health` returned `{"status":"healthy"}`. The process is up and routable.
2. `POST /api/v1/auth/register` succeeded. The full path works: Render, then the pooled
   connection, then a Neon write.

### 9.7 Session lifetime: absolute vs sliding

The login uses two tokens:
- **Access token** (JWT, 15 min): sent with every API call.
- **Refresh token** (httpOnly cookie, stored hashed in Postgres): gets a new access token.
  Each refresh **rotates** it: the old token is revoked and a new one issued in the same
  family. Reuse of an old token revokes the whole family, a theft signal.

| Policy | Rule | Effect |
|---|---|---|
| Sliding (before) | Each refresh issued a token valid 7 more days | An active user was never logged out |
| **Absolute (now)** | Rotated tokens keep the login's end time; `REFRESH_TOKEN_EXPIRE_HOURS=6` | Sign-in again 6 h after login, however active |

```
login ─────────── refresh ── refresh ── refresh ────────▶ 6 h: refresh → 401 → login page
       expires_at = login + 6 h, copied to every rotated token
```

Notes:
- **Worst case after the 6 hours:** an already-issued access token works for up to
  15 more minutes. That is the usual trade-off of stateless JWTs: short access tokens
  limit the window.
- **No migration was needed.** On rotation the new end time is
  `min(old end time, now + 6 h)`, so tokens issued under the old 7-day rule were cut to
  at most 6 h at their next refresh.
- **Common production pattern:** an idle timeout plus an absolute cap. Here only the
  absolute cap is used.

## 10. Frontend on Cloudflare Workers

*To be written when this stage is done.*
