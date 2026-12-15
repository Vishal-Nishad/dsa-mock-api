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

> **Project scope:** This repository provides the backend API and records user-reported outcomes. It is not an online code judge: it does not compile or execute submitted solutions or automatically verify whether code passes test cases.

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
| `questions` | Manage the question bank and question filters. |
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
dsa-mock-api/
├── .github/
│   └── workflows/
├── data/
│   └── seed/
├── docs/
│   └── AUTHENTICATION.md
├── migrations/
│   ├── versions/
│   └── env.py
├── scripts/
│   └── check_db.py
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
│       │   └── topics/
│       └── scripts/
│           ├── seed_permissions.py
│           └── seed_topics.py
├── tests/
│   ├── api/
│   ├── integration/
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
git clone https://github.com/Vishal-Nishad/dsa-mock-api.git
cd dsa-mock-api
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
APP_NAME=DSA Mock API
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/dsa_mock

JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256

ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7
```

Generate a strong local JWT secret with:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `JWT_SECRET_KEY`.

**Important configuration note:** the committed `docker-compose.yml` creates a local database named `dsa_mock` with PostgreSQL user `postgres` and password `postgres`. The committed `.env.example` may contain a different sample database username/password. Make sure `DATABASE_URL` matches the database you actually run. Do not use the local Docker credentials or a development JWT secret in production.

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

The Compose service exposes PostgreSQL on `localhost:5432` and persists database data in the named Docker volume `dsa_mock_postgres_data`.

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
- Port `5432` is not already occupied by another PostgreSQL server.

If port `5432` is already in use, either stop the other service or change the host-side port mapping in `docker-compose.yml` and update the port in `DATABASE_URL` to match. The container-side port remains `5432`.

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
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/dsa_mock
```

### Option B: Existing PostgreSQL installation

Create a database and application user in your PostgreSQL installation, then grant the required privileges.

For example, using `psql` as a database administrator:

```sql
CREATE USER dsa_mock_app WITH PASSWORD 'change-this-password';
CREATE DATABASE dsa_mock OWNER dsa_mock_app;
```

Then configure:

```dotenv
DATABASE_URL=postgresql+psycopg://dsa_mock_app:change-this-password@localhost:5432/dsa_mock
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
| GET | `/api/v1/questions/{question_id}` | Get question details |
| PATCH | `/api/v1/questions/{question_id}` | Update a question |
| DELETE | `/api/v1/questions/{question_id}` | Soft-delete a question |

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

### Progress

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/progress/overview` | Overall progress and recent activity |
| GET | `/api/v1/progress/collections` | Progress by collection |
| GET | `/api/v1/progress/topics` | Progress by topic; supports a collection filter |

For exact request and response schemas, query parameters, and interactive requests, run the application and open [Swagger UI](http://127.0.0.1:8000/docs).

---

## 📚 Documentation

More detailed technical documentation is maintained separately:

- **[Authentication and Authorization](docs/AUTHENTICATION.md)** — registration, login, token lifecycle, and access-control design.
- **[FastAPI Project &  Guide](docs/FASTAPI_PROJECT__GUIDE.md)** — module-by-module business logic, database design, trade-offs, and  questions.

The  guide is a separate document so the main README stays focused on project discovery, architecture, and setup.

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
| `APP_NAME` | Application name | `DSA Mock API` |
| `DATABASE_URL` | SQLAlchemy database connection URL | `postgresql+psycopg://user:password@localhost:5432/dsa_mock` |
| `JWT_SECRET_KEY` | Secret used for signing JWTs | Generate a strong random value |
| `JWT_ALGORITHM` | JWT signing algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime in minutes | `15` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh-token lifetime in days | `7` |
| `REFRESH_TOKEN_COOKIE_SECURE` | Whether refresh cookie requires HTTPS | `False` for local development; `True` in production |

The settings are loaded through `pydantic-settings` from environment variables and the `.env` file. Do not commit `.env`.

---

## 🔐 Security and deployment notes

This repository is configured for local development. Before deploying it publicly:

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

## Code execution (Judge0 CE)

The submission API uses a Judge0 CE-compatible HTTP endpoint. The application does not
execute untrusted source code inside FastAPI. Configure these environment variables
before enabling Run/Submit:

- `JUDGE0_BASE_URL`: Judge0 API base URL, for example `http://localhost:2358`.
- `JUDGE0_AUTH_TOKEN` / `JUDGE0_AUTH_USER`: optional credentials if required by the instance.
- `JUDGE0_REQUEST_TIMEOUT_SECONDS`: HTTP request timeout (default 20 seconds).
- `JUDGE0_CPU_TIME_LIMIT_SECONDS`: per-test-case CPU limit (default 2 seconds).
- `JUDGE0_MEMORY_LIMIT_KB`: per-test-case memory limit (default 262144 KB).

Supported language IDs target the standard Judge0 CE language catalog: Python 3 (71),
JavaScript/Node.js (63), Java (62), and C++ (54). Confirm these IDs against the
deployed Judge0 instance before using it.

### Submission endpoints

- `POST /api/v1/submissions/run`: executes only public sample cases; does not persist an
  attempt or mark a question solved.
- `POST /api/v1/submissions/submit`: executes the complete test suite, stores source
  code and verdict, and updates question progress from the actual verdict.
- `GET /api/v1/submissions?question_id=...`: lists the authenticated user's submissions.
- `GET /api/v1/submissions/{submission_id}`: retrieves one of the authenticated user's
  submissions.
- `PUT /api/v1/questions/{question_id}/test-cases`: admin-only atomic replacement of
  the question's public and hidden test cases.
- `GET /api/v1/questions/{question_id}/test-cases`: admin-only test-case listing.

Only sample test cases are included in question responses. Hidden test inputs and expected
outputs are never returned by the public question or submission APIs.

## Import questions from a public problem URL

1. Register and log in with the account that should administer the question library.
2. Seed role permissions once: `python -m dsa_mock_api.scripts.seed_permissions`.
3. Grant the existing account the admin role: `python -m dsa_mock_api.scripts.make_admin your-email@example.com`.
4. Configure `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.5-flash-lite` in the backend `.env` file. Keep the key server-side; never put it in the frontend.
5. Open **Questions → Import from URL**, provide the public problem URL, topic, and fallback difficulty, then import.

The importer saves the extracted statement and publicly displayed examples in PostgreSQL. It does not generate hidden tests. Difficulty returned by the source takes precedence; the selected difficulty is used only when the source does not provide a recognized value. Review mathematical constraints after import because source-page formatting can be lossy.

The import API is `POST /api/v1/questions/import` and requires `questions:create` permission. The question's sample cases are returned by the normal question-detail API and are used by the coding workspace.
