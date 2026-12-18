<div align="center">

# DSA Mock  Platform

### Practice with intent. Build consistency. Measure progress.

A FastAPI-powered backend for structured Data Structures & Algorithms  preparation. Organize problems into curated collections, prioritize questions you have not attempted, run persistent mock s, record outcomes, and understand your progress.

[Features](#-what-this-project-does) · [Architecture](#-architecture) · [Quick Start](#-quick-start) · [API](#-api-overview) · [Documentation](#-documentation)

</div>

---

## Why I built this

Preparing for coding s is not just about solving a large number of problems. It is also about practicing consistently, revisiting problems at the right time, and knowing where you are improving or falling behind.

I wanted to build a platform around that workflow instead of relying on disconnected question lists and manually maintained progress trackers.

The idea behind this project is simple:

- **Structured practice:** organize DSA problems by topic and curated collections such as Blind 75 and Top 150.
- **Less repetition, better coverage:** prioritize questions a user has never attempted before. When the unseen pool is not large enough, bring back previously attempted questions that have not been practiced recently.
- **A persistent  experience:** create a mock session with a fixed question set and order, record an outcome for every question, and calculate a final result.
- **Visible progress:** measure attempted and solved questions across the full problem bank, collections, and topics.

This project is also a practical exercise in designing a modular backend: API contracts, relational data modeling, SQL aggregation, transaction management, concurrency control, database migrations, and automated testing.

> **Project scope:** This repository is the backend API for a personal DSA revision platform. Problem statements and public examples are imported automatically from the source page (LeetCode / GeeksforGeeks) the first time a question is opened, then served from PostgreSQL. Code is never executed inside FastAPI: Run/Submit send it to the external OnlineCompiler.io API, and the verdict updates practice progress. Everything is designed to run on free tiers with no credit card — see [Deployment](docs/DEPLOYMENT.md).

---

## ✨ What this project does

| Capability | Description |
|---|---|
| Topic management | Organize questions into DSA topics such as Arrays, Strings, Trees, Graphs, and Dynamic Programming. |
| Question bank | Create, browse, filter, update, and soft-delete questions. |
| Curated collections | Browse `ALL`, `BLIND_75`, and `TOP_150` question sets. |
| Attempt tracking | Record a user's outcome, time taken, and notes for a question. |
| Mock s | Generate a session using the user's collection, topic selection, and practice history. |
| Submission and results | Record one outcome per mock question, complete the session, and calculate a result. |
| Progress analytics | View overall, collection-wise, and topic-wise practice metrics. |
| Problem import | On first open, fetch the question's source page, extract statement, constraints and public examples with Groq, and cache them in PostgreSQL. |
| Code execution | Run code against public examples, or submit against all test cases, through the OnlineCompiler.io API. |
| AI coach | Dashboard overview of recent attempts; an AI chat tutor; AI Mock Quiz (technical interview MCQs, each answer checked by a second AI pass); AI Algo Talk (short explanations of DSA, ML and DL topics, with follow-up chat); and AI Curated Questions Mock: 3 questions picked from your history (fix, learn, stretch) with step-by-step hints, code review and a debrief. Uses the free Groq key. |
| API documentation | Explore and try the endpoints through the automatically generated Swagger UI and ReDoc. |

### Mock question selection

The mock generator follows an **unattempted-first** strategy:

1. Find active questions eligible for the selected collection and topics.
2. Select never-attempted questions first, in random order.
3. If more questions are needed, select previously attempted questions.
4. Order those previously attempted questions by their **latest attempt timestamp**, oldest first.
5. Persist the selected questions and their positions in the session.

For example, if a user requests 5 questions and only 3 eligible questions have never been attempted, the session contains those 3 questions plus the 2 previously attempted questions whose latest attempts are oldest.

This approach balances new problem coverage with spaced revision.

### Mock session lifecycle

```text
Create session
      |
      v
 IN_PROGRESS
      |
      | Submit an outcome for each selected question
      v
 All questions have an outcome
      |
      | Complete session
      v
  COMPLETED
      |
      v
  Final result
```

A question outcome can be `SOLVED`, `PARTIALLY_SOLVED`, `NOT_SOLVED`, or `SKIPPED`. A session cannot be completed until every selected question has an outcome.

The score is calculated as:

```text
score_percentage = (solved_count / total_questions) * 100
```

Only `SOLVED` outcomes contribute to the solved count.

---

## 🧰 Tech stack

| Area | Technology |
|---|---|
| Language | Python 3.12+ |
| API framework | FastAPI |
| Request/response validation | Pydantic v2 |
| ORM | SQLAlchemy 2.x |
| Database | PostgreSQL |
| Database driver | Psycopg 3 |
| Migrations | Alembic |
| Configuration | pydantic-settings |
| ASGI server | Uvicorn |
| Automated testing | Pytest |
| Linting | Ruff |
| Type checking | Mypy |
| Python environment and dependency management | uv |
| Local database option | Docker Compose |
| Question extraction (external, free tier) | Groq API (`openai/gpt-oss-120b`) |
| Page fetching for LeetCode (external, free) | Jina Reader (`r.jina.ai`) |
| Code execution (external, free tier) | OnlineCompiler.io run-tests API |

---

## 🏛️ Architecture

The backend follows a modular, layered architecture. Each business module separates HTTP handling, request/response validation, business rules, and persistence logic.

```text
                    API Consumer
                         |
                         v
                 FastAPI Application
                         |
                         v
                  API v1 Router
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
       Topics         Questions      Collections
          |              |              |
          +--------------+--------------+
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
       Attempts         Mocks          Progress
          |              |              |
          +--------------+--------------+
                         |
                         v
                   Service Layer
                         |
                         v
                  Repository Layer
                         |
                         v
                  SQLAlchemy ORM
                         |
                         v
                     PostgreSQL
```

### Request flow

A typical write request follows this flow:

1. **Router:** matches the HTTP method and endpoint, resolves dependencies, and defines the response model.
2. **Schema:** validates incoming data and serializes outgoing data.
3. **Service:** applies business rules and coordinates the operation.
4. **Repository:** performs database reads and writes using SQLAlchemy.
5. **Database:** enforces foreign keys, unique constraints, and transaction guarantees.

### Why this structure?

- **Separation of concerns:** HTTP concerns, business rules, and SQL queries do not need to live in one file.
- **Testability:** service and repository behavior can be tested independently.
- **Maintainability:** changes to an API contract or query can be isolated to the relevant layer.
- **Consistency:** transaction handling and domain rules have a clear home.
- **Extensibility:** new modules can follow the same structure.

### Module responsibilities

| Module | Responsibility |
|---|---|
| `topics` | Manage the DSA topic taxonomy. |
| `questions` | Manage the question bank and question filters; import statement and public examples from the source page (`importer.py`). |
| `test_cases` | Admin management of a question's public (sample) and hidden test cases. |
| `submissions` | Run code against sample cases, submit against all cases via OnlineCompiler.io, and store verdicts. |
| `collections` | Expose logical question sets: `ALL`, `BLIND_75`, and `TOP_150`. |
| `attempts` | Store standalone practice attempts and mock-linked outcomes. |
| `mocks` | Create sessions, select questions, manage lifecycle, and calculate results. |
| `progress` | Aggregate attempts and sessions into user progress metrics. |
| `auth` | Registration, login, token lifecycle, and access-control integration. See the dedicated authentication documentation. |

---

## 🧠 Important design decisions

### 1. Collections are logical views, not separate tables

The current product has three predefined collections:

- `ALL`: all eligible active questions.
- `BLIND_75`: questions where `is_blind_75 = true`.
- `TOP_150`: questions where `is_top_150 = true`.

The two curated collections are represented by boolean membership flags on the `questions` table. `ALL` is derived dynamically from eligible active questions.

This avoids adding collection and mapping tables for a small, fixed set of collections. If user-created collections or arbitrary collection metadata are introduced later, a normalized `collections` table and a many-to-many `collection_questions` table may be more appropriate.

### 2. Attempts are separate from questions

A question is shared problem-bank data; an attempt is a user's activity. Keeping attempts in a separate table supports multiple users, repeated practice, attempt history, and progress analytics without putting user-specific state on the shared question row.

### 3. A mock session stores its selected questions

The selected question IDs and their positions are persisted in `session_questions`. The question list therefore remains stable when a user refreshes or reopens a session. The session is not regenerated on every read.

### 4. Database constraints protect business invariants

Examples include:

- Unique topic names.
- Unique non-null LeetCode IDs.
- Foreign keys between questions and topics, sessions and users, and attempts and questions.
- A unique `session_question_id` on attempts to prevent multiple submissions for the same mock question.
- Unique question positions within a session.

Application-level checks provide useful error messages. Database constraints remain the final protection when concurrent requests race.

### 5. Transactions and PostgreSQL row locking protect mock lifecycle operations

Mock creation persists the parent session and all selected session-question rows as one logical transaction.

Submission and completion operations lock the parent mock-session row in PostgreSQL. This serializes operations that depend on the same session state. The unique constraint on `attempts.session_question_id` provides an additional guarantee against duplicate submissions.

### 6. Progress counts unique questions, not attempt rows

A user can attempt the same problem multiple times. Progress aggregates attempts by question so five attempts on one question still count as one distinct question attempted. A question counts as solved if the user has at least one `SOLVED` attempt.

### 7. Soft deletion preserves history

Topics and questions are deactivated rather than physically deleted. Historical attempts and sessions can continue referencing the original records, while inactive items are excluded from active practice workflows.

---

## 📁 Project structure

```text
tech-arena-api/
├── .github/
│   └── workflows/
├── data/
│   └── seed/
├── docs/
│   ├── ARCHITECTURE.md
│   ├── AUTHENTICATION.md
│   ├── DEPLOYMENT.md
│   └── PROJECT_GUIDE.md
├── integration/
│   └── postgres/
├── migrations/
│   ├── versions/
│   └── env.py
├── scripts/
│   ├── check_db.py
│   ├── check_question_import.py
│   └── upgrade_test_db.py
├── src/
│   └── dsa_mock_api/
│       ├── api/
│       │   └── v1/
│       │       ├── health.py
│       │       └── router.py
│       ├── common/
│       │   └── enums.py
│       ├── core/
│       │   ├── config.py
│       │   ├── dependencies.py
│       │   └── security.py
│       ├── database/
│       │   ├── base.py
│       │   ├── session.py
│       │   └── models/
│       ├── modules/
│       │   ├── attempts/
│       │   ├── auth/
│       │   ├── collections/
│       │   ├── mocks/
│       │   ├── progress/
│       │   ├── questions/
│       │   ├── submissions/
│       │   ├── test_cases/
│       │   └── topics/
│       └── scripts/
│           ├── make_admin.py
│           ├── seed_permissions.py
│           └── seed_topics.py
├── tests/
│   ├── api/
│   ├── unit/
│   └── conftest.py
├── .env.example
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── pyproject.toml
├── uv.lock
└── README.md
```

> The tree is representative of the repository layout. Some directories may be empty until additional tests, workflows, or documentation are added.

---

## 🚀 Quick Start

Follow these steps to run the API locally.

### Prerequisites

Install the following:

- **Python 3.12 or later**
- **uv** — Python package and project manager
- **Docker Desktop with Docker Compose** — for the local PostgreSQL container

You can also use an existing PostgreSQL server instead of Docker.

Verify installations:

```powershell
python --version
uv --version
docker --version
docker compose version
```

### 1. Clone the repository

```powershell
git clone https://github.com/Vishal-Nishad/tech-arena-api.git
cd tech-arena-api
```

### 2. Install dependencies

```powershell
uv sync
```

`uv sync` creates the project virtual environment and installs the dependencies declared in `pyproject.toml`, including the development dependency group.

### 3. Configure environment variables

Create your local `.env` file:

```powershell
Copy-Item .env.example .env
```

Open `.env` and configure at least the database URL and JWT secret.

For the Docker Compose database in this repository, use:

```dotenv
APP_NAME=Tech Arena API
DATABASE_URL=postgresql+psycopg://tech_arena_app:change-me@localhost:5433/tech_arena
POSTGRES_PASSWORD=change-me   # same password as in DATABASE_URL; docker-compose.yml reads it

JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256

ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_HOURS=6

# Needed for question import and Run/Submit (both have free tiers, no card)
GROQ_API_KEY=
ONLINECOMPILER_API_KEY=
```

Generate a strong local JWT secret with:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `JWT_SECRET_KEY`.

**Important configuration note:** `docker-compose.yml` creates PostgreSQL 19 with database `tech_arena` and user `tech_arena_app`, whose password is `POSTGRES_PASSWORD` from `.env`. Use the same password in `DATABASE_URL`. The password is applied only when the volume is first created; changing it later needs `ALTER ROLE tech_arena_app PASSWORD '...'` inside the database. Do not use the local Docker credentials or a development JWT secret in production.

The `.env` file is ignored by Git. Never commit real credentials or secrets.

### 4. Start PostgreSQL

From the project root:

```powershell
docker compose up -d db
```

Check the container:

```powershell
docker compose ps
```

The Compose service exposes PostgreSQL on `localhost:5433` (container port 5432) and persists database data in the named Docker volume `tech_arena_postgres_data`.

To view database logs:

```powershell
docker compose logs -f db
```

To stop the database container:

```powershell
docker compose down
```

To stop it and delete its persisted volume (this deletes local database data):

```powershell
docker compose down -v
```

Do not use `down -v` if you want to keep your local database data.

### 5. Verify the database connection

```powershell
uv run python scripts/check_db.py
```

A successful connection prints a success message and the PostgreSQL server version.

If the connection fails, check:

- PostgreSQL container is running.
- `DATABASE_URL` host and port are correct.
- Database name, username, and password match the Compose configuration.
- Port `5433` is not already occupied by another PostgreSQL server (for example a PostgreSQL installed on Windows: stop its service).

If port `5433` is already in use, either stop the other service or set `POSTGRES_PORT` in `.env` to another host port and update the port in `DATABASE_URL` to match. The container-side port remains `5432`.

### 6. Apply database migrations

Run:

```powershell
uv run alembic upgrade head
```

This applies all migrations up to the latest revision and creates/updates the schema.

Check the current migration revision:

```powershell
uv run alembic current
```

Migrations are the source of truth for database schema changes. Do not use `Base.metadata.create_all()` as a replacement for migrations in a real environment.

### 7. Seed initial application data

Seed the predefined DSA topics:

```powershell
uv run python -m dsa_mock_api.scripts.seed_topics
```

Add the question bank (Blind 75, LeetCode Top Interview 150 and NeetCode 150: 224
problems, safe to run again), then import their statements and examples:

```powershell
uv run python -m dsa_mock_api.scripts.seed_questions
uv run python -m dsa_mock_api.scripts.import_question_details
```

Seed the role/permission records required by the application's access-control setup:

```powershell
uv run python -m dsa_mock_api.scripts.seed_permissions
```

The seed scripts are designed to avoid inserting already-existing topic names and permission entries. They can be run again when necessary.

The repository does not currently provide a question-bank import command in this setup guide. Add questions through the API or your own controlled data-import process.

### 8. Start the FastAPI server

```powershell
uv run uvicorn dsa_mock_api.main:app --reload
```

The API is now available at:

- API root: http://127.0.0.1:8000/
- Health check: http://127.0.0.1:8000/api/v1/health
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc
- OpenAPI schema: http://127.0.0.1:8000/openapi.json

The `--reload` option is intended for local development. Do not use it as the production server configuration.

### Quick Start checklist

- [ ] Python 3.12+ and uv installed.
- [ ] Dependencies installed with `uv sync`.
- [ ] `.env` created and configured.
- [ ] PostgreSQL running.
- [ ] Database connection verified.
- [ ] Alembic migrations applied.
- [ ] Initial topics and permission data seeded.
- [ ] FastAPI server starts.
- [ ] Swagger UI opens successfully.

---

## 🗄️ Database setup options

### Option A: Docker Compose (recommended for local development)

The repository includes a PostgreSQL 16 Alpine service.

```powershell
docker compose up -d db
```

Configure `.env` to match the Compose credentials:

```dotenv
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/tech_arena
```

### Option B: Existing PostgreSQL installation

Create a database and application user in your PostgreSQL installation, then grant the required privileges.

For example, using `psql` as a database administrator:

```sql
CREATE USER tech_arena_app WITH PASSWORD 'change-this-password';
CREATE DATABASE tech_arena OWNER tech_arena_app;
```

Then configure:

```dotenv
DATABASE_URL=postgresql+psycopg://tech_arena_app:change-this-password@localhost:5432/tech_arena
```

Use a strong password and ensure the database user has the privileges needed to run the migrations and application queries.

---

## 🧪 Running tests

The API test suite uses an isolated in-memory SQLite database through the test fixtures. It does not require the local PostgreSQL container to be running for the standard test command.

Run all tests:

```powershell
uv run pytest -v
```

Run a specific module's tests:

```powershell
uv run pytest tests/api/test_questions.py -v
uv run pytest tests/api/test_mocks.py -v
uv run pytest tests/api/test_attempts.py -v
uv run pytest tests/api/test_progress.py -v
```

Run with coverage:

```powershell
uv run pytest --cov=dsa_mock_api --cov-report=term-missing
```

### Why PostgreSQL integration tests matter

SQLite is useful for fast tests, but it does not reproduce all PostgreSQL behavior. In particular, PostgreSQL row-level locking and concurrent transaction behavior need to be validated against PostgreSQL itself.

Use PostgreSQL integration tests for database-specific constraints, locking, and concurrency guarantees when those tests are present and configured in the checked-out repository.

---

## 🔌 API overview

All versioned endpoints are mounted under `/api/v1`.

### Health

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/health` | Returns API health status |

### Topics

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/topics/` | Create a topic |
| GET | `/api/v1/topics/` | List topics |
| GET | `/api/v1/topics/{topic_id}` | Get topic details |
| PATCH | `/api/v1/topics/{topic_id}` | Update a topic |
| DELETE | `/api/v1/topics/{topic_id}` | Soft-delete a topic |

### Questions

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/questions/` | Create a question |
| GET | `/api/v1/questions/` | List and filter questions |
| POST | `/api/v1/questions/import` | Create a question from a public problem URL (admin) |
| GET | `/api/v1/questions/{question_id}` | Get question details (imports details on first open) |
| POST | `/api/v1/questions/{question_id}/import-details` | Re-import details from the source page (admin) |
| PATCH | `/api/v1/questions/{question_id}` | Update a question |
| DELETE | `/api/v1/questions/{question_id}` | Soft-delete a question |
| GET | `/api/v1/questions/{question_id}/test-cases` | List public and hidden test cases (admin) |
| PUT | `/api/v1/questions/{question_id}/test-cases` | Replace all test cases atomically (admin) |

Question listing supports pagination and filters such as topic, difficulty, and collection.

### Collections

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/collections/` | List available collections |
| GET | `/api/v1/collections/{collection_name}` | Get collection details |
| GET | `/api/v1/collections/{collection_name}/questions` | List collection questions |
| GET | `/api/v1/collections/{collection_name}/stats` | Get collection statistics |

Supported collection names: `ALL`, `BLIND_75`, `TOP_150`.

### Attempts

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/attempts/` | Create an attempt |
| GET | `/api/v1/attempts/` | List the current user's attempts |
| GET | `/api/v1/attempts/{attempt_id}` | Get attempt details |

### Mock sessions

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/mocks/` | Create a mock session |
| GET | `/api/v1/mocks/` | List the current user's sessions |
| GET | `/api/v1/mocks/{session_id}` | Get session details and ordered questions |
| POST | `/api/v1/mocks/{session_id}/questions/{session_question_id}/submit` | Submit a question outcome |
| POST | `/api/v1/mocks/{session_id}/complete` | Complete a session |
| GET | `/api/v1/mocks/{session_id}/result` | Retrieve a completed session result |

### Submissions

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/submissions/run` | Run code against public sample cases only (nothing is saved) |
| POST | `/api/v1/submissions/submit` | Run code against all cases, store the submission, update progress |
| GET | `/api/v1/submissions/` | List the current user's submissions; filter by `question_id` |
| GET | `/api/v1/submissions/{submission_id}` | Get one of the current user's submissions |

### Progress

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/progress/overview` | Overall progress and recent activity |
| GET | `/api/v1/progress/collections` | Progress by collection |
| GET | `/api/v1/progress/topics` | Progress by topic; supports a collection filter |

### AI coach

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/coach/insights` | Dashboard AI overview, with the next question and one to retry |
| POST | `/api/v1/coach/insights/refresh` | Rewrite the overview now (once per cooldown) |
| GET | `/api/v1/coach/quota` | Curated mocks, chat messages and quizzes left in the last 24 hours, and the unfinished mock |
| POST | `/api/v1/coach/sessions` | Start an AI session of 3 picked questions, or resume the unfinished one |
| GET, POST | `/api/v1/coach/sessions/{session_id}/questions/{session_question_id}/hints` | List hints, or get the next one (3 levels) |
| GET, POST | `/api/v1/coach/submissions/{submission_id}/review` | AI review of a submission made in an AI session |
| GET | `/api/v1/coach/sessions/{session_id}/debrief` | Debrief of a completed AI session |
| POST | `/api/v1/coach/chat` | Chat with the AI tutor (send the conversation; optional `topic_key` for Algo Talk) |
| GET | `/api/v1/coach/algo-talk/topics` | Algo Talk catalog: DSA, ML and DL topics by group |
| GET | `/api/v1/coach/algo-talk/topics/{key}` | Short explanation of one topic (generated once, then shared) |
| GET | `/api/v1/coach/quizzes/topics` | Quiz topics |
| POST | `/api/v1/coach/quizzes` | Create a quiz (topic, difficulty, 5 or 10 questions) |
| GET | `/api/v1/coach/quizzes` | Your recent quizzes |
| GET | `/api/v1/coach/quizzes/{quiz_id}` | One quiz; answers stay hidden until each question is answered |
| POST | `/api/v1/coach/quizzes/{quiz_id}/answers` | Answer one question; returns the reveal and the score |

For exact request and response schemas, query parameters, and interactive requests, run the application and open [Swagger UI](http://127.0.0.1:8000/docs).

---

## 📚 Documentation

More detailed technical documentation is maintained separately:

- **[Architecture & Design](docs/ARCHITECTURE.md)** — high-level and low-level design, data model, and design trade-offs.
- **[Authentication and Authorization](docs/AUTHENTICATION.md)** — registration, login, token lifecycle, and access-control design.
- **[Project Guide](docs/PROJECT_GUIDE.md)** — module-by-module business logic, database design, and trade-offs.
- **[Deployment](docs/DEPLOYMENT.md)** — free, no-credit-card hosting plan (Cloudflare Pages, Render, Neon) and free-tier limits of every external service.

The detailed guides are separate documents so the main README stays focused on project discovery, architecture, and setup.

---

## 🛠️ Development commands

Run the application:

```powershell
uv run uvicorn dsa_mock_api.main:app --reload
```

Run tests:

```powershell
uv run pytest -v
```

Lint the code:

```powershell
uv run ruff check .
```

Apply automatic Ruff fixes where safe:

```powershell
uv run ruff check . --fix
```

Run type checking:

```powershell
uv run mypy src
```

Create a new Alembic migration after changing SQLAlchemy models:

```powershell
uv run alembic revision --autogenerate -m "describe_schema_change"
```

Review the generated migration before applying it. Autogeneration is a starting point, not a substitute for reviewing the SQL and migration behavior.

Apply migrations:

```powershell
uv run alembic upgrade head
```

Roll back one migration revision (only when appropriate for your development database):

```powershell
uv run alembic downgrade -1
```

---

## ⚙️ Environment variables

| Variable | Purpose | Example / default |
|---|---|---|
| `APP_NAME` | Application name | `Tech Arena API` |
| `DATABASE_URL` | SQLAlchemy database connection URL | `postgresql+psycopg://user:password@localhost:5432/tech_arena` |
| `JWT_SECRET_KEY` | Secret used for signing JWTs | Generate a strong random value |
| `JWT_ALGORITHM` | JWT signing algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime in minutes | `15` |
| `REFRESH_TOKEN_EXPIRE_HOURS` | Login length in hours from sign-in (refresh does not extend it) | `6` |
| `REFRESH_TOKEN_COOKIE_SECURE` | Whether refresh cookie requires HTTPS | `False` for local development; `True` in production |
| `GROQ_API_KEY` | Groq key for question extraction ([console.groq.com/keys](https://console.groq.com/keys)) | empty = import disabled |
| `GROQ_MODEL` | Groq model used for extraction | `openai/gpt-oss-120b` |
| `GROQ_MAX_TOKENS` / `GROQ_REASONING_EFFORT` | Output budget and reasoning effort for extraction | `3000` / `low` |
| `JINA_API_KEY` | Optional Jina Reader key; without it the limit is ~20 requests/minute | empty |
| `QUESTION_IMPORT_MAX_PAGE_CHARS` | Max page text sent to Groq (keeps requests under the free 8K tokens/minute) | `15000` |
| `QUESTION_IMPORT_RETRY_COOLDOWN_SECONDS` | Wait before retrying a failed automatic import | `600` |
| `ONLINECOMPILER_API_KEY` | OnlineCompiler.io key for Run/Submit | empty = code execution disabled |
| `ONLINECOMPILER_REQUEST_TIMEOUT_SECONDS` | HTTP timeout for a run-tests request | `65` |
| `ONLINECOMPILER_TIME_LIMIT_SECONDS` | Per-test-case time limit | `2` |
| `ONLINECOMPILER_MAX_TESTS_PER_REQUEST` | Max test cases sent in one request | `32` |

The settings are loaded through `pydantic-settings` from environment variables and the `.env` file. Do not commit `.env`.

---

## Code execution (OnlineCompiler.io)

Run and Submit use the [OnlineCompiler.io](https://onlinecompiler.io) `run-tests` REST API
(`modules/submissions/onlinecompiler.py`). Source code is never executed inside FastAPI.
Set `ONLINECOMPILER_API_KEY` in `.env`; without it Run/Submit return HTTP 503.

- All test cases of a question go in **one** request; the API returns a verdict per test.
- Output is compared after trimming surrounding whitespace (`checker: "trim"`).
- Supported languages and compiler IDs: Python (`python-3.14`), JavaScript (`nodejs-24`),
  Java (`openjdk-25`), C++ (`g++-15`).
- Hidden test inputs, outputs and per-test details are never returned to the client.

**Input format:** a test case's `input_data` is sent to the program as **stdin**, and stdout
must match `expected_output`. Imported examples keep the source's wording, e.g.
`nums = [2,7,11,15], target = 9` → `[0,1]`, so a solution must read that line and print the
answer exactly (`[0,1]`, not `[0, 1]`).

## Question details import

The first time a question is opened (`GET /api/v1/questions/{id}`, from the question page
or a mock), the backend checks `questions.details_imported_at`:

- **Already imported** → statement, constraints and examples are served from PostgreSQL.
  No external call is made.
- **Not imported** → it fetches the question's `problem_url`, extracts the details with
  Groq, saves them, and marks the question imported. Public examples are stored as sample
  test cases (`is_sample = true`). Hidden and admin-managed test cases are never touched.

How each source is fetched (`modules/questions/importer.py`):

| Source | How the page is read | Why |
|---|---|---|
| LeetCode, with its number (`leetcode_id`) | Public mirror `leetcode.doocs.org/en/lc/{number}/`, problem section only; accepted only if it links to the same LeetCode problem | About 1 second and not behind Cloudflare |
| LeetCode (no number, or mirror failed) | Jina Reader, asking only for the title, difficulty badge and description as HTML | LeetCode returns 403 to server requests and Cloudflare often blocks Jina; selecting the HTML keeps exponents (`10^4`, not `104`) |
| GeeksforGeeks | Direct request; the problem is read from the page's embedded `__NEXT_DATA__` JSON | The statement is rendered by JavaScript, and GFG blocks Jina Reader |
| Any other site | Direct request and HTML-to-text; Jina Reader if blocked | Generic fallback |

If an automatic import fails, the question still opens (without details) and shows a
Retry button; otherwise it is retried on a later open after
`QUESTION_IMPORT_RETRY_COOLDOWN_SECONDS` (default 10 minutes). With the mirror, a first
open takes about a second (the page is parsed in code, no Groq); through Jina it takes 20–120 seconds. GFG takes
2–3 seconds. To import every missing question ahead of time:
`uv run python -m dsa_mock_api.scripts.import_question_details`.

Check the import against the live services without touching the database:

```bash
uv run python scripts/check_question_import.py
uv run python scripts/check_question_import.py https://leetcode.com/problems/3sum/
```

### Admin import from a URL

1. Register and log in with the account that should administer the question library.
2. Seed role permissions once: `python -m dsa_mock_api.scripts.seed_permissions`.
3. Grant the account the admin role: `python -m dsa_mock_api.scripts.make_admin your-email@example.com`.
4. Set `GROQ_API_KEY` in the backend `.env` (keep it server-side; never put it in the frontend).
5. Open **Questions → Import from URL**, give the public problem URL, topic and fallback
   difficulty, then import (`POST /api/v1/questions/import`, needs `questions:create`).

Difficulty from the source takes precedence; the selected difficulty is used only when the
source has no recognized value. To refresh an already imported question, call
`POST /api/v1/questions/{id}/import-details` (needs `questions:update`).

---

## 🔐 Security and deployment notes

This repository is configured for local development. The free hosting plan (Cloudflare Pages + Render + Neon, no credit card) and every free-tier limit are documented in **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**. Before deploying it publicly:

- Use a managed PostgreSQL database or a properly secured PostgreSQL deployment.
- Set a strong, unique `JWT_SECRET_KEY` using the hosting provider's secret manager.
- Set `REFRESH_TOKEN_COOKIE_SECURE=True` when serving over HTTPS.
- Review cookie `SameSite` behavior and implement an appropriate CSRF defense for cookie-based refresh/logout flows.
- Configure explicit CORS origins for the deployed frontend. Do not combine credentialed requests with wildcard origins.
- Add rate limiting to authentication endpoints.
- Use HTTPS only.
- Use a least-privilege database account.
- Keep `.env`, database passwords, signing keys, and tokens out of source control and logs.
- Run migrations as a controlled deployment step.
- Configure database backups, application logging, error monitoring, and health checks.
- Do not run Uvicorn with `--reload` in production.

A successful local setup is not the same as a production security review. Review the authentication documentation and deployment configuration before exposing the service to the internet.

---

## 🧭 Current scope and future direction

The current backend focuses on question organization, practice history, mock-session workflows, and progress reporting.

Potential future improvements include:

- Frontend integration with a React + TypeScript client.
- Controlled question-bank import and administration workflows.
- More detailed analytics and historical performance trends.
- Explicit mock-session abandon/resume workflows.
- Server-enforced  deadlines if strict timing becomes a requirement.
- Additional PostgreSQL concurrency and transaction integration tests.
- Production observability, rate limiting, and deployment automation.

These are potential extensions, not claims that they are already implemented.

---

## 🤝 Contributing

Contributions and suggestions are welcome.

A useful contribution workflow:

1. Fork the repository.
2. Create a focused feature branch.
3. Keep business logic in the appropriate module service.
4. Add or update schemas and repository queries as needed.
5. Add tests for normal behavior, invalid input, and relevant edge cases.
6. Run `uv run pytest -v` and `uv run ruff check .`.
7. Open a pull request describing the change and its impact.

For database changes, include an Alembic migration and review it before applying.

---

## 📄 License

No license has been specified in this repository yet. Unless a license is added, normal copyright restrictions apply; do not assume the code is available for unrestricted reuse.

---

<div align="center">

**Built to make DSA preparation more structured, measurable, and consistent.**

</div>
