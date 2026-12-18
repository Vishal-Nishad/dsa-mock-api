# DSA Mock Interview Platform — Architecture & Design

> **Purpose:** An interview-oriented technical design document for explaining the system's High-Level Design (HLD), Low-Level Design (LLD), data model, workflows, integrations, security model, consistency guarantees, trade-offs, and evolution strategy.
>
> **Scope:** This document describes the backend implementation represented by the project source snapshot reviewed on 9 December 2026. It distinguishes implemented behavior from proposed production evolution. It is not a setup guide or product README.

---

## 0. How to use this document in an interview

Explain the system in this order:

1. **Problem and requirements** — what problem the platform solves.
2. **HLD** — clients, API, application layers, database, and request boundaries.
3. **Core domain model** — users, permissions, topics, questions, collections, mock sessions, session questions, and attempts.
4. **Critical workflows** — authentication, question discovery, mock generation, submission, completion, and progress aggregation.
5. **Correctness and security** — authorization, ownership, transactions, constraints, token rotation, and concurrency.
6. **Trade-offs and evolution** — why the current design is appropriate and what changes when traffic or product scope grows.

A useful interview rule: describe the **implemented design first**, then explain alternatives and future improvements separately. Do not describe a proposed cache, queue, microservice, code execution engine, or cloud integration as if it already exists.

---

# Part I — HLD: High-Level Design

## 1. Problem statement

The platform provides a structured environment for preparing for Data Structures and Algorithms interviews. A user can:

- Register and authenticate.
- Browse curated question collections: `BLIND_75`, `TOP_150`, and `ALL`.
- Explore active questions by topic and difficulty.
- Record attempts and outcomes.
- Generate a mock interview using a chosen collection, topic filter, and question count.
- Submit an outcome for each question in a mock session.
- Complete a session and inspect its result.
- Review progress across all questions, collections, and topics.

Administrators can manage topics and questions through permission-protected endpoints.

### 1.1 Functional requirements

| Area | Requirement |
|---|---|
| Identity | Register, login, current-user lookup, refresh, logout |
| Authorization | Role/group-based resource-action permissions |
| Content | Topic and question CRUD with active/inactive lifecycle |
| Discovery | Collections, filters, pagination, collection statistics |
| Practice | Record independent attempts |
| Mock interview | Generate a stable ordered question set |
| Submission | Record one outcome per mock question |
| Lifecycle | Complete a session only after every question has an outcome |
| Results | Return status counts, score percentage, time, and question outcomes |
| Analytics | Aggregate attempted/solved progress by collection and topic |

### 1.2 Non-functional requirements and quality attributes

The current implementation emphasizes:

- **Correctness:** database constraints backstop application validation.
- **Data isolation:** user-facing reads are scoped to the authenticated user.
- **Security:** password hashing, short-lived access JWTs, opaque refresh tokens, and permission checks.
- **Maintainability:** feature-oriented modules and service/repository separation.
- **Testability:** dependency-injected database sessions and SQLite-based API tests.
- **Relational integrity:** foreign keys, uniqueness constraints, and Alembic migrations.
- **Predictable mock behavior:** selected questions and their positions are persisted.

The repository snapshot does not establish production-scale SLOs, throughput targets, multi-region availability, or a formal disaster-recovery objective. Those should be defined before making quantitative scalability claims.

## 2. System context and boundaries

### 2.1 Context diagram

```mermaid
flowchart LR
    U[End User]
    A[Administrator]
    FE[Web Client / API Consumer]
    API[DSA Mock API<br/>FastAPI]
    DB[(PostgreSQL)]
    EXT[External Problem Pages<br/>problem_url links]

    U --> FE
    A --> FE
    FE <-->|HTTPS / JSON / Bearer access token<br/>Refresh cookie on auth endpoints| API
    API <-->|SQLAlchemy / SQL| DB
    FE -.->|User opens a problem link| EXT
```

**Interpretation**

- The FastAPI application is the backend boundary.
- PostgreSQL is the persistent system of record.
- Clients communicate with the API over HTTP and JSON.
- Authentication uses a bearer access token and an HttpOnly refresh-token cookie.
- A question's `problem_url` is a stored outbound link. The backend does not integrate with or scrape the linked problem website.

### 2.2 What is inside the current system

- Authentication and authorization.
- User, role, membership, permission, and refresh-token persistence.
- Topic and question management.
- Collection filtering and statistics.
- Attempts and mock-session lifecycle.
- Progress aggregation.
- Question-detail import: on first open, the source page (LeetCode from the public leetcode.doocs.org mirror by problem number, else via Jina Reader; GeeksforGeeks directly) is read, Groq extracts the statement, constraints and public examples, and the result is cached in PostgreSQL.
- Code execution through the external OnlineCompiler.io API (Run against sample cases, Submit against all cases) with stored submissions and verdicts.
- Database schema migrations and seed scripts.
- Automated API tests.

### 2.3 What is outside the current system

The reviewed source does **not** implement:

- A self-hosted code execution sandbox (execution is delegated to OnlineCompiler.io; no code runs inside FastAPI).
- Bulk synchronization of question banks from LeetCode or other sites (only per-question import of a known `problem_url`).
- Payments or subscriptions.
- Email delivery or password-reset workflow.
- Redis caching.
- RabbitMQ, Kafka, Celery, or background workers.
- WebSockets or server-pushed timer events.
- Object/file storage.
- A frontend application inside this backend repository.
- A third-party analytics or observability platform integration.

A timed interview experience can be implemented in the client using persisted `started_at` and session state. The backend currently records answer time supplied in `time_taken_seconds`; it does not run a timer process or independently verify elapsed coding time.

## 3. HLD: Runtime architecture

### 3.1 Logical component diagram

```mermaid
flowchart TB
    CLIENT[Browser / API Client]

    subgraph APP[FastAPI Application]
        ROUTER[API v1 Router]
        AUTH[Authentication Module]
        TOPICS[Topics Module]
        QUESTIONS[Questions Module]
        COLLECTIONS[Collections Module]
        ATTEMPTS[Attempts Module]
        MOCKS[Mocks Module]
        PROGRESS[Progress Module]

        DEP[Core Dependencies<br/>DB session / current user / permission]
        SEC[Core Security<br/>password hashing / JWT]
        CFG[Settings]
    end

    subgraph DATA[Persistence]
        ORM[SQLAlchemy Models + Repositories]
        PG[(PostgreSQL)]
        MIG[Alembic Migrations]
    end

    CLIENT --> ROUTER
    ROUTER --> AUTH
    ROUTER --> TOPICS
    ROUTER --> QUESTIONS
    ROUTER --> COLLECTIONS
    ROUTER --> ATTEMPTS
    ROUTER --> MOCKS
    ROUTER --> PROGRESS

    AUTH --> DEP
    TOPICS --> DEP
    QUESTIONS --> DEP
    COLLECTIONS --> DEP
    ATTEMPTS --> DEP
    MOCKS --> DEP
    PROGRESS --> DEP

    AUTH --> SEC
    AUTH --> ORM
    TOPICS --> ORM
    QUESTIONS --> ORM
    COLLECTIONS --> ORM
    ATTEMPTS --> ORM
    MOCKS --> ORM
    PROGRESS --> ORM

    ORM --> PG
    CFG --> APP
    MIG -.-> PG
```

### 3.2 Layered request flow

```mermaid
flowchart TD
    REQ[HTTP Request]
    R[FastAPI Router]
    V[Request Schema Validation<br/>Pydantic]
    D[Dependencies<br/>DB / identity / permission]
    S[Service Layer<br/>Business rules]
    REP[Repository Layer<br/>SQLAlchemy queries]
    DB[(PostgreSQL)]
    OUT[Response Schema]
    RES[HTTP Response]

    REQ --> R --> V --> D --> S --> REP --> DB
    DB --> REP --> S --> OUT --> RES
```

The exact order of dependency resolution and body validation is managed by FastAPI. The diagram expresses the logical responsibility boundaries, not a claim about every internal framework execution step.

### 3.3 Architectural style

The backend is a **modular monolith with layered, feature-oriented organization**.

It is not currently a microservice architecture.

Why this is appropriate for the current product:

1. The domain is cohesive and still evolving.
2. Most workflows require transactions across a small number of related tables.
3. One deployable application keeps local development and deployment straightforward.
4. Module boundaries allow the codebase to evolve without introducing network calls between internal components.
5. A single relational database makes ownership, constraints, and reporting easier to reason about.

A modular monolith does not mean one large file. The modules have distinct domain responsibilities and communicate through Python service/repository calls.

### 3.4 Technology responsibility map

| Technology | Responsibility | Current use |
|---|---|---|
| Python 3.12+ | Application language | Backend implementation |
| FastAPI | HTTP routing, dependency injection, OpenAPI | API layer |
| Pydantic | Request validation and response serialization | API schemas |
| SQLAlchemy 2.x | ORM, query construction, unit-of-work session | Persistence access |
| PostgreSQL | Durable relational storage and concurrency control | Main database target |
| Alembic | Versioned schema evolution | Database migrations |
| PyJWT | Access JWT creation and validation | Authentication |
| `pwdlib` + Argon2 | Password hashing and verification | Credential storage |
| `secrets` | Cryptographically secure refresh-token generation | Refresh-token issuance |
| SHA-256 | Hash raw refresh tokens before persistence | Refresh-token lookup/storage |
| Pytest | Automated tests | API and service behavior |
| SQLite | Fast isolated test database | Existing API test fixtures |
| Docker Compose | Local PostgreSQL container option | Development infrastructure |
| `uv` | Python dependency and project workflow | Project tooling |

---

## 4. API surface and module ownership

All application routers are mounted below `/api/v1`.

| Module | Route prefix | Main responsibility |
|---|---|---|
| Health | `/api/v1/health` | Health endpoint |
| Auth | `/api/v1/auth` | Registration, login, refresh, `/me`, logout |
| Topics | `/api/v1/topics` | Topic listing and admin CRUD |
| Questions | `/api/v1/questions` | Question listing, filtering, admin CRUD |
| Collections | `/api/v1/collections` | Fixed collection discovery, question listing, statistics |
| Attempts | `/api/v1/attempts` | Record and retrieve a user's attempts |
| Mocks | `/api/v1/mocks` | Create, retrieve, submit, complete, and inspect mock sessions |
| Progress | `/api/v1/progress` | User progress overview and breakdowns |

### 4.1 Endpoint responsibility matrix

| Resource | Read | Create | Update | Delete / lifecycle |
|---|---|---|---|---|
| Auth | `/me` | register/login | — | refresh/logout |
| Topics | list/detail | Admin | Admin | soft deactivate |
| Questions | list/detail | Admin | Admin | soft deactivate |
| Collections | list/detail/questions/stats | Not supported | Not supported | Not supported |
| Attempts | list/detail | Authenticated user | Not exposed | Not exposed |
| Mocks | list/detail/result | Authenticated user | Submit/complete lifecycle | Abandon status exists in model; no public abandon endpoint in reviewed router |
| Progress | overview/collections/topics | Derived | Derived | Derived |

The exact route definitions and response schemas are the source of truth. The table summarizes the reviewed routers and should be updated when routes change.

---

# Part II — Domain Model and Data Architecture

## 5. Core domain concepts

### 5.1 User and authorization

- `AuthUser` represents an application account.
- `AuthGroup` represents a role such as `USER` or `ADMIN`.
- `AuthMembership` assigns users to groups.
- `AuthPermission` maps a group to a `(resource, action)` permission.
- `AuthRefreshToken` stores refresh-token lifecycle metadata.
- `AuthEvent` is a model for authentication-related event records; the reviewed request flows do not establish a complete audit-event writing pipeline.

### 5.2 Content

- `Topic` groups related DSA questions.
- `Question` represents a coding problem.
- `Question.topic_id` associates each question with one topic.
- `is_active` supports soft deactivation.
- `is_blind_75` and `is_top_150` define membership in the curated collections.

### 5.3 Practice

- `Attempt` records a user's outcome for a question.
- `MockSession` represents one generated mock interview.
- `SessionQuestion` is the persisted ordered membership of a question in a particular session.
- A session-linked attempt references its `SessionQuestion`.

## 6. Entity relationship diagram

```mermaid
erDiagram
    AUTH_USER ||--o{ AUTH_MEMBERSHIP : has
    AUTH_GROUP ||--o{ AUTH_MEMBERSHIP : assigned_to
    AUTH_GROUP ||--o{ AUTH_PERMISSION : grants

    AUTH_USER ||--o{ AUTH_REFRESH_TOKEN : owns
    AUTH_REFRESH_TOKEN o|--o| AUTH_REFRESH_TOKEN : replaces

    AUTH_USER ||--o{ AUTH_EVENT : generates
    AUTH_USER ||--o{ ATTEMPT : records
    AUTH_USER ||--o{ MOCK_SESSION : starts

    TOPIC ||--o{ QUESTION : categorizes
    QUESTION ||--o{ ATTEMPT : receives
    QUESTION ||--o{ SESSION_QUESTION : selected_as

    MOCK_SESSION ||--|{ SESSION_QUESTION : contains
    SESSION_QUESTION ||--o| ATTEMPT : submitted_as

    AUTH_USER {
        int id PK
        string email UK
        string password_hash
        string first_name
        string last_name
        boolean is_active
        datetime created_at
        datetime updated_at
    }

    AUTH_GROUP {
        int id PK
        string role UK
        string description
    }

    AUTH_MEMBERSHIP {
        int id PK
        int user_id FK
        int group_id FK
        datetime created_at
    }

    AUTH_PERMISSION {
        int id PK
        int group_id FK
        string resource
        string action
    }

    AUTH_REFRESH_TOKEN {
        int id PK
        int user_id FK
        string token_hash UK
        string family_id
        datetime expires_at
        datetime revoked_at
        int replaced_by_id FK
    }

    AUTH_EVENT {
        int id PK
        int user_id FK
        string event
        string origin
        string ip_address
        datetime created_at
    }

    TOPIC {
        int id PK
        string name UK
        string description
        boolean is_active
    }

    QUESTION {
        int id PK
        string title
        string description
        int leetcode_id UK
        string difficulty
        int topic_id FK
        string problem_url
        boolean is_blind_75
        boolean is_top_150
        boolean is_active
    }

    MOCK_SESSION {
        int id PK
        int user_id FK
        string collection
        int total_questions
        json selected_topic_ids
        string status
        datetime started_at
        datetime completed_at
    }

    SESSION_QUESTION {
        int id PK
        int session_id FK
        int question_id FK
        int position
    }

    ATTEMPT {
        int id PK
        int user_id FK
        int question_id FK
        int session_question_id FK
        string status
        int time_taken_seconds
        string notes
        datetime attempted_at
    }
```

**Relationship note:** `Attempt.session_question_id` is nullable because an attempt can be made outside a mock session. The database enforces uniqueness for non-null session-question references through `uq_attempts_session_question_id`; PostgreSQL permits multiple `NULL` values in a standard unique constraint.

## 7. Important data-model decisions

### 7.1 Fixed collections use question flags, not collection join tables

**Implemented design**

- `CollectionType` has `ALL`, `BLIND_75`, and `TOP_150`.
- `Question` has boolean flags `is_blind_75` and `is_top_150`.
- `ALL` means every eligible active question.
- `BLIND_75` filters `is_blind_75 = true`.
- `TOP_150` filters `is_top_150 = true`.

**Why**

The product currently has a small, fixed set of curated collections. Boolean membership flags are simple to query and easy to administer.

**Trade-off**

- A question can belong to both curated collections.
- Adding a new curated collection requires a schema change and code changes.
- This is not ideal for user-created, dynamic, or frequently changing collections.

**Evolution path**

If collections become dynamic, introduce `collections` and `collection_questions` tables with a many-to-many relationship. Migrate existing flags into join rows, then remove the flags after compatibility checks.

### 7.2 Attempts are separate from questions

A question describes reusable content. An attempt describes a user's interaction with that content.

This separation allows:

- Many users to attempt the same question.
- One user to attempt a question multiple times outside mock sessions.
- Progress to be computed per user.
- Attempt history to be retained independently of question metadata.

### 7.3 SessionQuestion is a snapshot of mock membership and order

A mock session does not merely store a query/filter and recalculate questions every time.

Instead, each selected question is persisted in `session_questions` with a stable `position`.

Benefits:

- The same session can be reloaded with the same question set.
- Question order does not change when a user revisits the session.
- The result can be tied to the exact question membership.
- A question's later collection flags or topic assignment do not silently regenerate an existing session.

`MockSession.selected_topic_ids` also snapshots the topic filter used when the session was created. This field is nullable to support sessions created before the snapshot column existed.

### 7.4 Attempts can be independent or session-linked

| Case | `session_question_id` |
|---|---|
| User records practice outside a mock | `NULL` |
| User submits an outcome for a mock question | SessionQuestion ID |

The nullable link avoids creating fake mock sessions for ordinary practice.

### 7.5 Soft deactivation preserves historical references

Topics and questions have `is_active` flags. Delete endpoints deactivate records rather than physically deleting them.

Why:

- Attempts and mock results may reference historical questions.
- Existing foreign-key references remain valid.
- Admins can remove content from future discovery without destroying history.

The question foreign key uses `ON DELETE RESTRICT`; the topic foreign key also restricts deletion. The application-level soft-deactivation approach is therefore consistent with historical retention.

### 7.6 Database constraints are correctness controls

Important constraints include:

| Constraint | Why it exists |
|---|---|
| Unique `auth_user.email` | Prevent duplicate accounts |
| Unique `auth_group.role` | Prevent duplicate role definitions |
| Unique `(user_id, group_id)` | Prevent duplicate role memberships |
| Unique `(group_id, resource, action)` | Prevent duplicate permission grants |
| Unique `auth_refresh_token.token_hash` | Prevent duplicate token hashes |
| Unique `questions.leetcode_id` | Prevent duplicate external problem IDs when provided |
| Unique `(session_id, position)` | One question per position in a session |
| Unique `(session_id, question_id)` | Prevent duplicate questions in one session |
| Unique `attempts.session_question_id` | At most one submitted attempt per mock question |

Application checks provide useful error messages. Database constraints remain the final protection against concurrent requests and race conditions.

### 7.7 Indexes

The model includes indexes for common access paths:

- User email lookup.
- User-owned attempts, mock sessions, refresh tokens.
- Attempt timestamp and question/session-question references.
- Question topic lookup and `(topic_id, difficulty)`.
- Refresh-token family lookup.
- Permission lookup by `(resource, action)`.

Index selection should be validated against real PostgreSQL query plans and production data volume. Indexes improve reads but increase write cost and storage.

---

# Part III — LLD: Modules and Workflows

## 8. Internal module structure

Each feature generally separates responsibilities into:

```text
modules/<feature>/
    router.py       # HTTP endpoints and dependency declarations
    schemas.py      # Pydantic request/response contracts
    service.py      # Domain rules and transaction orchestration
    repository.py   # SQLAlchemy persistence queries
```

Not every feature needs every file. The separation is a convention, not a requirement to create empty layers.

### 8.1 Router layer

Responsibilities:

- Define route and HTTP method.
- Declare request and response schemas.
- Apply authentication and permission dependencies.
- Parse query parameters and pagination.
- Delegate domain work to services.
- Return HTTP responses.

The router should not contain large SQL queries or orchestrate multi-step business workflows.

### 8.2 Schema layer

Responsibilities:

- Validate incoming request shape.
- Constrain values, for example positive IDs, bounded page sizes, nonnegative time.
- Normalize fields such as notes and email where implemented.
- Serialize ORM objects into API response models.
- Avoid exposing sensitive fields such as password hashes.

Pydantic validation is not a substitute for database constraints or authorization.

### 8.3 Service layer

Responsibilities:

- Enforce domain invariants.
- Coordinate repository calls.
- Decide transaction boundaries.
- Convert domain failures into appropriate HTTP errors.
- Keep business rules independent from HTTP request parsing where practical.

### 8.4 Repository layer

Responsibilities:

- Build SQLAlchemy statements.
- Encapsulate filters, joins, eager loading, aggregation and locking queries.
- Return domain model instances or aggregate values.
- Avoid embedding API-specific response formatting where possible.

### 8.5 Core and database infrastructure

- `core/config.py`: environment-backed settings.
- `core/security.py`: password hashing and access JWT primitives.
- `core/dependencies.py`: request-scoped SQLAlchemy session dependency.
- `modules/auth/dependencies.py`: current-user and permission dependencies.
- `database/session.py`: engine and session factory.
- `database/models/`: declarative ORM entities.
- `database/base.py`: shared declarative base and naming convention.
- `api/v1/router.py`: API composition root.
- `main.py`: FastAPI application construction.

## 9. Authentication and authorization

### 9.1 Authentication mechanism

The application uses two different token types:

| Token | Format | Client handling | Server persistence |
|---|---|---|---|
| Access token | Signed JWT | Returned to client and sent as Bearer token | Not persisted as a token record |
| Refresh token | Opaque random string | HttpOnly cookie | SHA-256 hash only |

Access JWT claims include:

- `sub`: user ID represented as a string.
- `type`: `access`.
- `iat`: issued-at time.
- `exp`: expiry time.

The configured access lifetime is 15 minutes by default. The refresh-token lifetime is 6 hours from sign-in by default (refreshing does not extend it).

### 9.2 Registration flow

```mermaid
sequenceDiagram
    actor Client
    participant Router as Auth Router
    participant Service as Auth Service
    participant Repo as Auth Repository
    participant DB as PostgreSQL

    Client->>Router: POST /auth/register
    Router->>Service: register_user(request)
    Service->>Service: Normalize email
    Service->>Repo: Find user by email
    Repo->>DB: SELECT auth_user
    DB-->>Repo: Existing user / none
    alt Email already exists
        Service-->>Client: 409 Conflict
    else New email
        Service->>Repo: Find USER group
        Repo->>DB: SELECT auth_group
        DB-->>Repo: USER group
        Service->>Service: Argon2 password hash
        Service->>Repo: Insert user + membership
        Repo->>DB: INSERT + flush
        Service->>DB: COMMIT
        Service-->>Client: 201 UserResponse
    end
```

Design details:

1. Email is normalized to lowercase and stripped.
2. Existing email is checked for a user-friendly conflict response.
3. The `USER` group must already exist; if missing, registration returns a service-unavailable error.
4. Password is hashed before persistence.
5. User and role membership are created in the same transaction.
6. A database uniqueness violation is handled as a duplicate registration race and returned as `409`.

**Why transactionally create user and membership?** A user without the expected default role would be an incomplete account. The transaction ensures both writes succeed or neither is committed.

### 9.3 Login flow

```mermaid
sequenceDiagram
    actor Client
    participant Router as Auth Router
    participant Service as Auth Service
    participant Security as Security Utilities
    participant Token as Refresh Token Service
    participant DB as PostgreSQL

    Client->>Router: POST /auth/login
    Router->>Service: login_user(credentials)
    Service->>DB: Find user by normalized email
    DB-->>Service: User record
    Service->>Security: Verify password hash
    alt Invalid credentials
        Service-->>Client: 401 generic error
    else Valid active account
        Service->>Security: Create short-lived access JWT
        Service->>Token: Create opaque refresh token record
        Token->>DB: Store SHA-256 hash + family + expiry
        Service->>DB: COMMIT
        Service-->>Router: Access token + raw refresh token
        Router-->>Client: JSON access token + HttpOnly cookie
    end
```

The login response avoids revealing whether the email or password was incorrect. Inactive accounts are rejected separately with `403`.

### 9.4 Refresh-token rotation

The raw refresh token is generated with `secrets.token_urlsafe(48)`. Only its SHA-256 hash is stored.

On refresh:

1. Hash the cookie value.
2. Locate the corresponding token row.
3. Lock the row using `SELECT ... FOR UPDATE`.
4. Reject unknown tokens.
5. If the token was already revoked, revoke all remaining active tokens in its family (reuse detection).
6. Reject expired tokens.
7. Verify the associated user still exists and is active.
8. Revoke the old token.
9. Create a replacement token in the same family.
10. Set `replaced_by_id`.
11. Commit and return a new access token and refresh cookie.

```mermaid
sequenceDiagram
    actor Client
    participant API as Refresh Endpoint
    participant Token as Token Service
    participant DB as PostgreSQL

    Client->>API: POST /auth/refresh + HttpOnly cookie
    API->>Token: rotate_refresh_token(raw token)
    Token->>Token: SHA-256(raw token)
    Token->>DB: SELECT token FOR UPDATE
    DB-->>Token: Token record
    alt Unknown / expired token
        Token-->>API: Reject
        API-->>Client: 401
    else Previously revoked token reused
        Token->>DB: Revoke active tokens in same family
        Token->>DB: COMMIT
        Token-->>API: Reject
        API-->>Client: 401
    else Valid token
        Token->>DB: Revoke old token
        Token->>DB: Insert replacement in same family
        Token->>DB: Link replaced_by_id + COMMIT
        Token-->>API: New access JWT + raw refresh token
        API-->>Client: JSON + rotated HttpOnly cookie
    end
```

**Why token families?** A family links successive refresh tokens from one login session. If an old rotated token is presented again, it can indicate token theft or replay. Revoking the remaining active family tokens limits continued use of that session.

**Why hash refresh tokens?** A database read or backup leak does not directly reveal reusable raw refresh credentials.

**Why row locking?** Concurrent refresh requests using the same token must not both successfully rotate it. PostgreSQL row-level locking serializes the critical section.

### 9.5 Logout flow

- Read the refresh cookie.
- Find the matching token record.
- Lock the record.
- Revoke all active tokens in its family.
- Delete the refresh cookie in the response.

**Important implemented limitation:** logout revokes refresh tokens, but an already-issued access JWT remains valid until its expiry. The access token is stateless and there is no access-token denylist or per-user token-version check in the reviewed implementation.

### 9.6 Authorization: RBAC with resource-action permissions

Authorization is implemented as:

```text
User -> Membership -> Group/Role -> Permission(resource, action)
```

Example permission:

```text
group = ADMIN
resource = questions
action = create
```

A route declares the required permission:

```python
Depends(require_permission("questions", "create"))
```

The dependency:

1. Extracts the Bearer credential.
2. Decodes and validates the access JWT.
3. Loads the user and checks `is_active`.
4. Queries whether one of the user's groups grants the requested resource-action pair.
5. Returns the user if authorized; otherwise returns `403`.

**401 vs 403**

- `401 Unauthorized`: caller is not authenticated or the credential is invalid.
- `403 Forbidden`: caller is authenticated but lacks the requested permission.

### 9.7 Why not only hard-code `if user.role == "ADMIN"`?

A role-to-permission model is more flexible. Permissions can be granted to multiple groups, users can have multiple memberships, and route code declares the capability it requires instead of knowing every role name.

### 9.8 Authorization seed data

The permission seed script currently defines:

- `USER`: read questions, topics, collections, progress; create/read mocks; create/read attempts.
- `ADMIN`: content CRUD, read users, and the listed user capabilities.

The registration path assigns only the `USER` group. Public self-registration does not allow a caller to choose `ADMIN`.

**Operational requirement:** run the permission seed after migrations and before registration. Otherwise the expected groups or permission rows may not exist.

### 9.9 Authentication hardening still required before production

The code comments identify important frontend/deployment requirements:

- Configure CORS with exact trusted frontend origins.
- Enable credentialed requests only for trusted origins when cookie refresh is required.
- If frontend and API are cross-site, cookie policy may require `SameSite=None; Secure`.
- Add CSRF protection to cookie-authenticated refresh/logout endpoints (for example Origin/Referer validation and/or a CSRF token pattern).
- Set `REFRESH_TOKEN_COOKIE_SECURE=True` behind HTTPS.
- Rate-limit registration, login, and refresh.
- Rotate any secrets that have been exposed.
- Use a secrets manager or protected deployment environment variables.
- Decide whether immediate access-token revocation is required.

Do not claim that CORS alone is CSRF protection.

---

## 10. Topics and questions

### 10.1 Topic lifecycle

A topic has a unique name, optional description, timestamps, and an `is_active` flag.

- Authenticated users with `topics:read` can list and retrieve topics.
- Users with `topics:create`, `topics:update`, or `topics:delete` can perform administrative operations.
- Delete is implemented as deactivation.
- Duplicate names are rejected.
- Question creation/update validates that the selected topic exists and is active.

### 10.2 Question lifecycle

Question fields include:

- Title and description.
- Optional unique `leetcode_id`.
- Difficulty: `EASY`, `MEDIUM`, `HARD`.
- Required topic.
- Optional `problem_url`.
- Collection membership flags.
- Active state and timestamps.

Admin operations:

- Create a question.
- Update question fields.
- Deactivate a question.

Read operations:

- List active questions.
- Filter by topic, difficulty, and collection.
- Retrieve a question by ID.

### 10.3 Why validate topic activity in the service layer?

The foreign key guarantees that the topic row exists. It does not guarantee that the topic is active. The service layer enforces the business rule that new/updated active content must be associated with an active topic.

### 10.4 Why soft-delete questions?

Question rows can be referenced by attempts and historical mock sessions. Deactivation prevents future discovery without breaking historical records or deleting user history.

---

## 11. Collections

### 11.1 Collection semantics

| Collection | Eligibility rule |
|---|---|
| `ALL` | Every active question under an active topic |
| `BLIND_75` | Active question with `is_blind_75 = true`, under active topic |
| `TOP_150` | Active question with `is_top_150 = true`, under active topic |

Collection membership is a query-time filter over question flags; there is no separate collection table in the current schema.

### 11.2 Collection operations

- List available collections.
- Retrieve collection metadata.
- List questions in a collection.
- Apply topic and difficulty filters.
- Paginate question results.
- Return difficulty and topic breakdown statistics.

### 11.3 Why collections are read-only

These collections are product-defined curated sets. The current product does not support users creating or editing collections. Keeping them read-only avoids introducing ownership, permissions, membership management, and lifecycle complexity before those capabilities are needed.

---

## 12. Attempts

### 12.1 Attempt statuses

```text
SOLVED
PARTIALLY_SOLVED
NOT_SOLVED
SKIPPED
```

An attempt stores the user, question, optional session-question link, status, optional elapsed time, optional notes, and timestamp.

### 12.2 Independent attempt flow

```mermaid
sequenceDiagram
    actor User
    participant API as Attempts Router
    participant Service as Attempts Service
    participant DB as PostgreSQL

    User->>API: POST /attempts
    API->>Service: create_attempt(user_id, payload)
    Service->>DB: Verify active question
    DB-->>Service: Question
    opt SessionQuestion ID supplied
        Service->>DB: Verify session question and owner
        Service->>DB: Lock parent mock session
        Service->>Service: Verify question match and session IN_PROGRESS
    end
    Service->>DB: INSERT attempt
    DB-->>Service: Attempt row
    Service->>DB: COMMIT
    API-->>User: Attempt response
```

When the attempt is linked to a mock question, the service verifies ownership and session state. The unique database constraint ensures that a session question cannot be submitted twice.

### 12.3 Why persist attempt history rather than overwrite one status on Question?

The same question can be attempted by many users and multiple times by one user. Keeping attempts as independent rows preserves history and supports meaningful analytics.

---

## 13. Mock interview generation

This is one of the platform's central domain workflows.

### 13.1 Input contract

A mock creation request includes:

- Collection.
- Question count (bounded from 1 to 150).
- Optional list of topic IDs.

If `topic_ids` is omitted, all eligible topics represented in the selected collection are used. If provided, IDs must be unique and must refer to active topics that contain eligible questions in that collection.

### 13.2 Selection policy

The implemented strategy is **unattempted-first**:

1. Determine eligible active questions from collection and selected topics.
2. Find questions the user has never attempted.
3. Randomly select unattempted questions first.
4. If there are not enough, fill remaining slots from previously attempted questions.
5. For previously attempted questions, order by each question's latest attempt timestamp ascending (least recently attempted first).
6. Persist the final question list and one-based positions.

The policy is isolated behind `UnattemptedFirstSelectionPolicy` and `MockSelectionEngine`, so the selection algorithm can evolve without moving the whole workflow into the router.

### 13.3 Selection algorithm

```mermaid
flowchart TD
    START[Create mock request]
    ELIGIBLE[Resolve eligible topics and questions]
    VALIDATE{Enough eligible questions?}
    UNATTEMPTED[Select random never-attempted questions]
    ENOUGH{Requested count reached?}
    OLD[Select previously attempted questions<br/>oldest latest-attempt first]
    EXACT{Selected count equals requested?}
    PERSIST[Create MockSession]
    SNAPSHOT[Insert SessionQuestion rows<br/>with stable positions]
    COMMIT[Commit transaction]
    ERROR[Return validation/conflict error<br/>and persist no partial session]

    START --> ELIGIBLE --> VALIDATE
    VALIDATE -- No --> ERROR
    VALIDATE -- Yes --> UNATTEMPTED --> ENOUGH
    ENOUGH -- Yes --> EXACT
    ENOUGH -- No --> OLD --> EXACT
    EXACT -- No --> ERROR
    EXACT -- Yes --> PERSIST --> SNAPSHOT --> COMMIT
```

### 13.4 Why check eligible count before selection?

It provides an early, understandable validation error instead of silently returning a smaller session.

The service also verifies the actual selected count after selection. If the pool changes between count and selection, it returns a conflict and rolls back rather than persisting an incomplete session.

### 13.5 Why randomize only unattempted questions?

Random selection adds variety among questions the user has not practiced. For previously attempted questions, oldest-latest-attempt-first deliberately prioritizes questions the user has not revisited recently.

### 13.6 Why use latest attempt per question?

A user may have multiple attempts for a question. The selection query groups attempts by `question_id` and derives the latest timestamp. This avoids treating every attempt as a separate candidate and ensures recency is measured at the question level.

### 13.7 Why persist the selected set?

A mock is an instance of an interview, not a saved query. Persisting membership and order ensures the interview remains reproducible after content changes or page reloads.

### 13.8 Mock creation sequence

```mermaid
sequenceDiagram
    actor User
    participant Router as Mocks Router
    participant Service as Mock Service
    participant Policy as Selection Engine
    participant Repo as Mock Repository
    participant DB as PostgreSQL

    User->>Router: POST /mocks
    Router->>Service: create_mock(user_id, request)
    Service->>Repo: Resolve eligible topic IDs
    Repo->>DB: Query collection/topic eligibility
    DB-->>Service: Eligible topics
    Service->>Repo: Count eligible questions
    Repo->>DB: COUNT eligible questions
    DB-->>Service: Available count
    Service->>Policy: select_questions(...)
    Policy->>Repo: Select random unattempted
    Repo->>DB: Aggregate attempts + random order
    DB-->>Policy: Unattempted question rows
    opt Need additional questions
        Policy->>Repo: Select least-recently attempted
        Repo->>DB: Latest-attempt subquery + ordering
        DB-->>Policy: Previously attempted rows
    end
    Policy-->>Service: Ordered selected question objects
    Service->>Repo: Insert MockSession and SessionQuestion rows
    Repo->>DB: INSERT session + ordered membership
    Service->>DB: COMMIT
    Service-->>Router: Reload user-owned session
    Router-->>User: Session + ordered questions
```

### 13.9 Complexity discussion

Let:

- `Q` = eligible question count in the selected collection/topic scope.
- `A` = number of the user's attempt rows relevant to those questions.
- `K` = requested mock question count.

The database performs eligibility filtering, grouping/latest-attempt aggregation, and limited selection. The service returns and persists `K` selected questions.

The exact runtime depends on indexes, query plan, data distribution, and PostgreSQL statistics. Avoid claiming a strict `O(K)` end-to-end complexity: the database may need to scan or sort eligible rows, and `ORDER BY random()` can be expensive for a large candidate set.

**Potential scale improvement:** replace `ORDER BY random()` with a more scalable sampling strategy if the eligible pool becomes large, after measuring query plans and fairness requirements.

---

## 14. Mock session lifecycle and concurrency

### 14.1 State machine

```mermaid
stateDiagram-v2
    [*] --> IN_PROGRESS: Create session
    IN_PROGRESS --> COMPLETED: All session questions have outcomes
    IN_PROGRESS --> ABANDONED: Future/administrative transition
    COMPLETED --> [*]
    ABANDONED --> [*]
```

The model defines `IN_PROGRESS`, `COMPLETED`, and `ABANDONED`. The reviewed public router exposes completion but not a public abandon operation.

### 14.2 Submit one mock outcome

The submit operation:

1. Locks the parent `MockSession` row using `SELECT FOR UPDATE`.
2. Verifies that the session belongs to the current user.
3. Requires `IN_PROGRESS`.
4. Verifies that the supplied `SessionQuestion` belongs to that session.
5. Rejects a question already submitted.
6. Inserts an `Attempt` linked to the `SessionQuestion`.
7. Commits.

### 14.3 Complete a mock

The completion operation:

1. Locks the same parent session row.
2. Checks ownership.
3. Returns the existing result if already completed (idempotent completion).
4. Rejects an abandoned session.
5. Counts submitted session questions.
6. Requires the submitted count to equal `total_questions`.
7. Changes state to `COMPLETED`, sets `completed_at`, and commits.
8. Builds and returns the result.

An unanswered question must receive an explicit `SKIPPED` outcome before completion. This ensures each session question has exactly one recorded outcome.

### 14.4 Why lock the parent session row?

Submission and completion must not race.

Consider two concurrent operations:

- Request A submits the final question.
- Request B attempts to complete the session.

Both lock the same parent row. In PostgreSQL, one waits for the other. After acquiring the lock, the second operation sees the committed state and validates against it.

The attempt service also locks the parent session when a session-linked attempt is created through the general attempts endpoint. This keeps that path aligned with completion.

### 14.5 Why also enforce a unique constraint?

Application-level existence checks alone are vulnerable to races. Two requests could both check that no attempt exists before either inserts.

`uq_attempts_session_question_id` is the final database-level invariant. If two inserts race, only one can succeed. The losing request maps the integrity error to `409 Conflict`.

### 14.6 Submission sequence

```mermaid
sequenceDiagram
    actor Client
    participant API as Submit Endpoint
    participant Service as Mock Service
    participant DB as PostgreSQL

    Client->>API: Submit outcome for session_question_id
    API->>Service: submit_mock_answer(...)
    Service->>DB: SELECT parent session FOR UPDATE
    DB-->>Service: Locked session
    Service->>Service: Verify owner and IN_PROGRESS
    Service->>DB: Verify SessionQuestion belongs to session
    Service->>DB: Check existing Attempt
    alt Already submitted
        Service-->>API: 409 Conflict
    else Not submitted
        Service->>DB: INSERT Attempt
        Note over DB: Unique session_question_id constraint
        Service->>DB: COMMIT
        Service-->>API: Persisted attempt
    end
    API-->>Client: Attempt response / error
```

### 14.7 Completion sequence

```mermaid
sequenceDiagram
    actor Client
    participant API as Complete Endpoint
    participant Service as Mock Service
    participant DB as PostgreSQL

    Client->>API: POST /mocks/{id}/complete
    API->>Service: complete_mock(user_id, session_id)
    Service->>DB: SELECT session FOR UPDATE
    DB-->>Service: Locked session
    alt Already COMPLETED
        Service->>DB: Load existing result
        Service-->>API: Existing result
    else ABANDONED
        Service-->>API: 409 Conflict
    else IN_PROGRESS
        Service->>DB: Count submitted session questions
        DB-->>Service: Submitted count
        alt Count != total_questions
            Service-->>API: 409; submit remaining outcomes
        else All questions submitted
            Service->>DB: Set COMPLETED + completed_at
            Service->>DB: COMMIT
            Service->>DB: Load result details
            Service-->>API: Result
        end
    end
    API-->>Client: Session result
```

### 14.8 Transaction boundaries

| Operation | Transaction intent |
|---|---|
| Registration | User and default membership commit together |
| Login | Refresh-token record is committed before credentials are returned |
| Refresh | Old token revocation and replacement creation commit together |
| Logout | Entire refresh-token family is revoked |
| Create mock | Session and all ordered session-question rows commit together |
| Submit outcome | One attempt insert commits after ownership/state validation |
| Complete mock | State transition commits only after all outcomes exist |

The session dependency creates a SQLAlchemy session per request and closes it afterward. Services explicitly commit or roll back operations that write data.

---

## 15. Result calculation

The result builder derives:

- Total questions.
- Submitted questions.
- Remaining questions.
- Count of each attempt status.
- Total recorded time.
- Start and completion timestamps.
- Per-question attempt details.
- Score percentage.

Current score formula:

\[
\text{Score \%} =
\frac{\text{SOLVED count}}{\text{Total questions}} \times 100
\]

The value is rounded to two decimal places.

Important semantics:

- `PARTIALLY_SOLVED` does not contribute to the current score numerator.
- `NOT_SOLVED` and `SKIPPED` do not contribute to solved count.
- The result is based on recorded attempt outcomes. A Submit through `/submissions/submit` writes that outcome from the actual verdict (`ACCEPTED` → `SOLVED`); the manual outcome endpoint records a self-reported outcome.

---

## 16. Progress analytics

### 16.1 Progress definitions

Progress is computed per authenticated user and only over active questions under active topics.

For each question, the query aggregates that user's attempts:

- `attempt_count`: number of attempts.
- `solved_ever`: whether at least one attempt has status `SOLVED`.
- `last_attempted_at`: latest attempt timestamp.

The platform reports:

- Total eligible questions.
- Unique attempted questions.
- Unique solved questions.
- Unattempted questions.
- Attempted but never solved questions.
- Completion percentage.
- Mock session counts by state.
- Total attempts and recent attempts.

### 16.2 Why count unique questions for progress?

Repeatedly attempting one question should not inflate the number of distinct questions practiced. The aggregation groups by `question_id`, so a question contributes once to attempted count and once to solved count if it has ever been solved.

### 16.3 Formula

\[
\text{Completion \%} =
\frac{\text{Unique questions solved at least once}}
{\text{Eligible active questions}} \times 100
\]

If there are no eligible questions, the percentage is `0`.

### 16.4 Analytics query shape

```mermaid
flowchart TD
    USER[Authenticated user ID]
    ATT[Attempts filtered by user]
    AGG[Group by question_id<br/>attempt count / solved_ever / latest timestamp]
    Q[Active Questions]
    T[Active Topics]
    JOIN[Join questions to active topics<br/>and left join attempt aggregate]
    COLL[Apply collection filter]
    METRICS[Aggregate total / attempted / solved]
    RESPONSE[Progress response]

    USER --> ATT --> AGG
    Q --> JOIN
    T --> JOIN
    AGG --> JOIN
    JOIN --> COLL --> METRICS --> RESPONSE
```

### 16.5 Why calculate progress in SQL?

The database is already the source of truth for attempts and questions. Aggregating in SQL avoids loading every attempt row into application memory and lets PostgreSQL perform grouping and conditional aggregation close to the data.

### 16.6 Current endpoint responsibilities

- `/progress/overview`: all-question metrics, mock-session metrics, total attempts, recent attempts.
- `/progress/collections`: metrics for each fixed collection.
- `/progress/topics`: topic-level metrics, optionally filtered by collection.

### 16.7 Scaling path

If analytics becomes expensive:

1. Measure query plans and add/adjust indexes.
2. Cache read-heavy aggregate responses with explicit invalidation/TTL.
3. Introduce materialized views or maintained aggregate tables if query latency warrants it.
4. Move expensive recomputation to background processing only when the consistency model is defined.
5. Preserve a clear distinction between exact transactional attempt data and eventually consistent analytics.

No cache, materialized view, or asynchronous analytics pipeline is implemented in the reviewed source.

---

# Part IV — Integrations, Infrastructure, and Operations

## 17. Integration inventory

An interview answer should distinguish an integration from a dependency or library.

| Integration / dependency | Current status | Purpose | Boundary |
|---|---|---|---|
| PostgreSQL | Implemented | Durable relational storage | SQLAlchemy engine/session |
| SQLAlchemy | Implemented | ORM and query execution | Repository/model layer |
| Alembic | Implemented | Versioned database schema changes | Deployment/developer operation |
| FastAPI | Implemented | HTTP API and dependency injection | Application boundary |
| Pydantic | Implemented | Input/output validation | API boundary |
| PyJWT | Implemented | Access-token signing/validation | Security utility |
| Argon2 via pwdlib | Implemented | Password hashing | Security utility |
| Python `secrets` + SHA-256 | Implemented | Refresh-token generation and hashed persistence | Token service |
| Docker Compose PostgreSQL | Local option implemented | Reproducible local DB service | Developer environment |
| SQLite | Test usage implemented | Fast API tests without PostgreSQL service | Test fixture |
| External coding problem site | Implemented (read-only) | Source of statement and public examples for `problem_url` | `questions/importer.py`, on first open |
| Jina Reader | Implemented | Renders LeetCode pages, which block direct server requests | `questions/importer.py` |
| Groq API | Implemented | Extracts structured question details from page text | `questions/importer.py` |
| OnlineCompiler.io | Implemented | Executes Run/Submit test suites | `submissions/onlinecompiler.py` |
| React frontend | Separate project / integration in progress | User interface | HTTP API |
| Redis / message broker | Not implemented | Potential cache or async work | Future |
| Email provider | Not implemented | Potential verification/reset notifications | Future |

### 17.1 Database integration

The SQLAlchemy engine is built from `DATABASE_URL` and uses `pool_pre_ping=True`. A `SessionLocal` factory creates sessions. The FastAPI `get_db` dependency yields a session and closes it in `finally`.

The database URL is environment-driven through Pydantic Settings. It should never be hard-coded with production credentials in source.

### 17.2 Alembic integration

Alembic migrations represent schema evolution as ordered revisions.

Current reviewed migration history includes:

1. Initial relational schema.
2. Refresh-token table.
3. Unique session-attempt constraint and `selected_topic_ids` snapshot column.

The migration environment imports the application's model metadata and uses configured database settings. A deployment should apply migrations as a controlled release step, not rely on application startup to mutate the schema.

### 17.3 Docker Compose

The repository includes a PostgreSQL 16 Alpine service with:

- Persistent named volume.
- Port mapping.
- Health check using `pg_isready`.
- Restart policy.

This is a local development database option, not evidence that the API itself is containerized or deployed as a production Docker service.

### 17.4 Test database integration

The checked-in API test setup uses SQLite in-memory database fixtures and dependency overrides. This is fast and isolates API tests, but SQLite is not behaviorally identical to PostgreSQL.

PostgreSQL-specific behavior—especially row-level locks, concurrent writes, and constraint behavior—must be verified against PostgreSQL. The project workflow has separately exercised PostgreSQL migrations and integration/concurrency tests; ensure those tests remain in the repository and CI configuration if you want to claim they are part of the checked-in automated suite. The uploaded source snapshot reviewed for this document contained the SQLite API test suite but did not include the later `integration/postgres` directory.

### 17.5 Frontend integration contract

The separate React application should call the FastAPI API; it must not duplicate business logic.

Expected client responsibilities:

- Send the access JWT in the `Authorization: Bearer` header.
- Send credentialed requests to auth refresh/logout endpoints so the browser includes the HttpOnly refresh cookie.
- Handle `401` by attempting refresh once, then redirecting to login if refresh fails.
- Handle `403` as an authorization failure, not as an expired session.
- Render API validation errors and domain conflict responses.
- Treat the backend as the source of truth for mock selection, session state, submission acceptance, result calculation, and progress.

Backend requirements before browser deployment:

- Exact CORS origin allowlist.
- `allow_credentials=True` only where required.
- Secure cookie settings under HTTPS.
- CSRF defense for cookie-authenticated endpoints.
- Correct cookie domain/path and SameSite policy for the actual deployment topology.

---

## 18. Configuration and deployment boundaries

Important settings in the reviewed code:

| Setting | Default / role |
|---|---|
| `APP_NAME` | `DSA Mock API` |
| `DATABASE_URL` | PostgreSQL connection URL |
| `JWT_SECRET_KEY` | Required secret |
| `JWT_ALGORITHM` | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 15 |
| `REFRESH_TOKEN_EXPIRE_HOURS` | 6 |
| `REFRESH_TOKEN_COOKIE_SECURE` | `False` for local development; set `True` in HTTPS production |

### 18.1 Logical deployment view

```mermaid
flowchart TB
    B[User Browser]
    HOST[Frontend Hosting<br/>e.g. static web hosting]
    APIHOST[Python API Hosting<br/>FastAPI / Uvicorn]
    DBHOST[(Managed PostgreSQL)]

    B --> HOST
    B <-->|HTTPS API calls| APIHOST
    APIHOST <-->|Private DB connection / TLS as configured| DBHOST
```

This is a **target deployment shape**, not a claim that the repository currently contains deployment manifests or a deployed environment.

### 18.2 Deployment responsibilities

- Frontend host serves the static React application.
- API host runs the FastAPI application.
- Managed PostgreSQL stores durable data.
- Secrets and environment variables are configured in the hosting environment.
- Migrations are applied before or during a controlled release.
- HTTPS terminates at the host/load balancer.
- CORS and cookie settings match the actual frontend/API domains.

### 18.3 Database connection pooling

SQLAlchemy's engine owns the connection pool. `pool_pre_ping=True` checks pooled connections before use to reduce failures from stale connections.

Production pool size and overflow should be explicitly sized for:

- Number of API worker processes.
- Maximum concurrent requests that need DB access.
- PostgreSQL connection limits.
- Other clients such as migration jobs and administrative tools.

Do not multiply worker count and pool size without considering the database's connection budget.

---

# Part V — Correctness, Security, and Reliability

## 19. Ownership and tenant isolation

The application is not a multi-tenant SaaS with tenant organizations in the reviewed schema. Its principal isolation boundary is the authenticated user.

For user-owned resources:

- Attempt queries include `user_id`.
- Mock-session queries include `user_id`.
- Session-question access is validated through the owning session.
- Progress queries aggregate attempts for the current user.

The service should never trust a user ID supplied by the client for ownership-sensitive operations. It should derive the user ID from the authenticated principal.

### 19.1 Concealing resource existence

For session-question identifiers belonging to another user's session, the implementation returns `404` rather than confirming that the identifier exists. This reduces resource enumeration and avoids leaking another user's session structure.

## 20. Error semantics

| HTTP status | Meaning in this API |
|---|---|
| 201 | Resource created |
| 204 | Deactivation completed |
| 401 | Missing/invalid authentication or refresh credential |
| 403 | Authenticated caller lacks permission or account is inactive |
| 404 | Resource missing or not owned by current user |
| 409 | Duplicate resource, duplicate submission, invalid lifecycle transition, or concurrent eligibility conflict |
| 422 | Request validation or business input is invalid |
| 503 | Registration unavailable because required role seed data is missing |

A useful API design principle: use `422` for invalid input, `404` for inaccessible/missing resources, and `409` when the request conflicts with the current persisted state.

## 21. Concurrency controls

Current controls include:

1. Database uniqueness for email, memberships, permissions, collection problem IDs, session positions, session question membership, refresh-token hashes, and one attempt per session question.
2. `SELECT FOR UPDATE` on refresh-token rows during rotation/revocation.
3. `SELECT FOR UPDATE` on the parent mock session during session-linked submission and completion.
4. Transactional writes with commit/rollback.
5. Post-selection count verification to avoid persisting a partial mock if the eligible pool changes during generation.

These controls are complementary. A row lock serializes a critical workflow; a unique constraint protects the invariant even if another code path fails to perform the expected pre-check.

## 22. Security model

### Implemented controls

- Argon2 password hashing.
- No plaintext password storage.
- Password hash excluded from user response schema.
- Short-lived signed access JWT.
- Access token type validation.
- Configured JWT algorithm allowlist during decode.
- Opaque refresh token generated from cryptographically secure randomness.
- SHA-256 hash persisted instead of raw refresh token.
- Refresh-token rotation and token-family reuse detection.
- Refresh-token family revocation on logout.
- Active-account validation.
- Role/resource/action permission checks.
- User ownership checks.
- Pydantic request validation.
- Foreign keys and unique constraints.

### Remaining production controls

- CSRF defense for cookie-authenticated endpoints.
- Strict CORS allowlist.
- Secure cookie in HTTPS production.
- Rate limiting and abuse detection.
- Login/register/refresh monitoring.
- Secret rotation and secret manager.
- HTTPS-only deployment.
- Database least-privilege account.
- Backups and restore drills.
- Audit logging policy and retention.
- Dependency vulnerability scanning.
- Security headers and deployment hardening.
- Explicit policy for access-token revocation after logout.
- Password reset and email verification, if required by product.

## 23. Failure scenarios and expected behavior

| Failure / race | Expected behavior |
|---|---|
| Two registrations with same email | Unique constraint allows one; other receives conflict |
| Permission seed missing | Registration fails closed with service unavailable |
| Refresh token unknown | 401 |
| Expired refresh token | Revoke token and reject |
| Previously rotated refresh token reused | Revoke active family tokens and reject |
| User deactivated before refresh | Refresh is rejected |
| Mock request asks for too many questions | 422; no session created |
| Eligible pool changes between count and selection | 409; transaction rolled back |
| Two submissions target same session question | Unique constraint allows one; other receives 409 |
| Submit races with completion | Parent-session row lock serializes operations |
| Complete with unanswered questions | 409; caller must submit `SKIPPED` outcomes |
| Complete already-completed session | Return existing result |
| Access token used after logout | Remains valid until JWT expiry in current implementation |
| PostgreSQL unavailable | Database-dependent requests fail; operational health/alerting must detect outage |

---

# Part VI — Testing and Verification Strategy

## 24. Testing layers

### 24.1 API tests with SQLite

The existing API test fixture creates an isolated SQLite database and overrides the `get_db` dependency. It is suitable for fast tests of:

- Request validation.
- Response serialization.
- Authentication flows.
- Permission enforcement.
- CRUD behavior.
- Ownership checks.
- Mock selection behavior.
- Lifecycle rules.
- Progress calculations.

SQLite tests do not prove PostgreSQL row-lock semantics.

### 24.2 PostgreSQL integration tests

PostgreSQL-specific integration tests should verify:

- Alembic schema matches the model.
- Unique constraint exists.
- Concurrent submissions cannot create duplicate attempts.
- Row-lock behavior serializes submit/complete or refresh operations as intended.
- Transactions roll back cleanly after integrity failures.

The project has previously exercised PostgreSQL migrations and a separate PostgreSQL concurrency test patch. The source archive inspected for this document predates inclusion of the `integration/postgres` directory, so confirm that the current working tree contains those tests before treating them as checked-in project assets.

### 24.3 Test pyramid

```mermaid
flowchart TB
    E2E[Small number of end-to-end tests<br/>Browser + API]
    PG[PostgreSQL integration tests<br/>Constraints / transactions / locks]
    API[API tests<br/>Routes / auth / validation / ownership]
    UNIT[Unit tests<br/>Selection policy / calculations / helpers]

    E2E --> PG --> API --> UNIT
```

The current backend suite is primarily API-level tests using SQLite, with PostgreSQL verification maintained separately in the development workflow. A browser E2E suite is future work.

### 24.4 Important test cases

**Authentication**
- Valid registration.
- Duplicate email.
- Invalid password.
- Inactive account.
- Missing/invalid/expired access token.
- Valid refresh.
- Refresh rotation.
- Reuse of rotated token.
- Logout family revocation.

**Authorization**
- USER can read questions.
- USER cannot create/update/delete questions.
- ADMIN can manage questions and topics.
- Authenticated user without a permission receives 403.

**Mock generation**
- Random unattempted questions selected first.
- Previously attempted questions fill remaining slots.
- Oldest latest-attempt timestamp wins among attempted questions.
- Topic filters are enforced.
- Inactive questions/topics are excluded.
- Insufficient pool creates no partial session.
- Selected order persists after reload.

**Mock lifecycle**
- Only session owner can view or submit.
- Session question must belong to the requested session.
- Duplicate submission rejected.
- Completed session rejects further submission.
- Completion requires all questions to have an outcome.
- Completion is idempotent.
- Result counts and score are correct.

**Progress**
- Repeated attempts count as one attempted question.
- A question counts solved if it has ever been solved.
- Inactive content is excluded.
- Collection and topic filters are applied.
- Data is scoped to the authenticated user.

---

# Part VII — Design Decisions and Alternatives

## 25. Decision log

| Design question | Current decision | Alternative | Reason / trade-off |
|---|---|---|---|
| Overall architecture | Modular monolith | Microservices | Simpler deployment and transactions while domain is cohesive |
| API framework | FastAPI | Django REST Framework, Flask | Typed request/response models and dependency injection |
| Persistence | PostgreSQL + SQLAlchemy | Document DB | Relational constraints and reporting fit the domain |
| Schema evolution | Alembic migrations | Runtime table creation | Explicit, reviewable production schema changes |
| Authentication | JWT access + opaque refresh | Server-side session only | Stateless short-lived API access with revocable refresh sessions |
| Password storage | Argon2 | Plain hash / reversible encryption | Purpose-built password hashing |
| Refresh storage | SHA-256 hash | Raw token storage | Limits impact of DB disclosure |
| Authorization | RBAC resource/action permissions | Role checks hard-coded in routes | More flexible permission mapping |
| Collections | Boolean flags | Collection join tables | Simple for a fixed curated set; less flexible at scale |
| Question deletion | Soft deactivation | Hard delete | Preserves attempts and historical sessions |
| Attempt history | Separate rows | One status field on user-question | Supports repeated attempts and historical analysis |
| Mock membership | Persisted SessionQuestion rows | Re-run selection on every read | Stable session contents and ordering |
| Selection policy | Unattempted random first, then least-recently attempted | Pure random / difficulty weighted | Encourages new practice while revisiting stale attempts |
| Duplicate mock submission | Unique DB constraint | Application check only | Correct under concurrent requests |
| Session concurrency | Parent row lock | No lock | Serializes submit and completion |
| Progress | SQL aggregation on demand | Precomputed counters | Simpler consistency model for current scale |
| Tests | SQLite API suite + PostgreSQL integration verification | PostgreSQL for every test | Fast feedback plus explicit DB-specific verification |

## 26. Alternatives worth discussing

### 26.1 Why not microservices now?

Splitting auth, questions, mocks, attempts, and analytics into separate services would introduce:

- Network failure modes.
- Distributed tracing and service discovery.
- Cross-service authentication and authorization contracts.
- Distributed transaction or saga concerns.
- More deployment and operational overhead.

The current domain is small enough that a modular monolith offers cleaner transaction boundaries. A future extraction should be driven by independent scaling, team ownership, or operational isolation—not by a desire to use microservices as a default.

### 26.2 Why not Redis now?

The current platform does not need Redis to satisfy its implemented behavior. Adding it prematurely would create cache invalidation, consistency, deployment, and monitoring responsibilities.

Potential future uses:

- Cache frequently requested question/collection metadata.
- Rate-limit authentication endpoints.
- Store ephemeral interview coordination state if multiple workers need it.
- Support distributed locks only where a database transaction is not sufficient.

PostgreSQL remains the source of truth.

### 26.3 Why not a message broker now?

The current workflows are synchronous database transactions. Code execution and question import call external HTTP APIs synchronously within the request (with timeouts); there is no asynchronous email, import, or analytics job requiring a queue.

If such tasks are introduced, a broker/worker architecture can isolate slow or retryable work from request latency. It should not be added merely to make the diagram look distributed.

### 26.4 Why not execute code inside the API process?

Running arbitrary user-submitted code inside the API server would expose the application host and database credentials to untrusted code.

Code execution needs a separate isolated boundary, with strict CPU/memory/time limits, network restrictions, filesystem isolation, and lifecycle cleanup. The project delegates this to the external OnlineCompiler.io API: FastAPI only sends source code and test cases and receives verdicts. It never calls `exec` on user code.

### 26.5 Why compute progress from attempts?

Progress is derived from canonical attempt records. This avoids maintaining multiple mutable counters that can drift when attempts are inserted or corrected.

The trade-off is query cost as history grows. Optimize only after measuring.

---

# Part VIII — Scalability and Evolution

## 27. Scaling plan by bottleneck

| Potential bottleneck | First response | Later evolution |
|---|---|---|
| Question listing latency | Inspect SQL plans; tune indexes and pagination | Cache read-heavy content |
| Random mock selection | Measure `ORDER BY random()` cost | Sampling strategy or precomputed candidate pools |
| Progress query latency | Optimize aggregate query and indexes | Materialized views / maintained aggregates |
| DB connection exhaustion | Tune worker count and pool limits | Connection pooler and capacity planning |
| API CPU saturation | Profile and scale API workers/instances | Separate CPU-heavy workloads |
| Slow external code execution | Keep out of API request process | Isolated judge workers and queue |
| High auth abuse | Rate-limit and monitor | Distributed rate-limit store |
| Growing audit history | Define retention and indexes | Partitioning/archive strategy |
| Large content catalog | Tune filters, indexes, pagination | Search service only if database search becomes insufficient |

## 28. Future target architecture (not current implementation)

```mermaid
flowchart TB
    WEB[React Web Client]
    API[FastAPI Modular Monolith]
    PG[(PostgreSQL)]
    CACHE[(Optional Redis)]
    QUEUE[(Optional Message Broker)]
    WORKER[Background Workers]
    JUDGE[Isolated Code Execution Service]
    OBS[Metrics / Logs / Traces]

    WEB --> API
    API <--> PG
    API -. optional cache .-> CACHE
    API -. async jobs .-> QUEUE
    QUEUE -. consume .-> WORKER
    WORKER <--> PG
    WORKER -. controlled execution request .-> JUDGE
    API -. telemetry .-> OBS
    WORKER -. telemetry .-> OBS
```

This is an evolution diagram only. Redis, the broker, worker fleet, judge service, and observability stack are not part of the reviewed implementation.

## 29. Suggested architecture evolution sequence

1. Finish frontend/API integration and production security controls.
2. Add CI that runs lint, type checks, SQLite tests, migrations, and PostgreSQL integration tests.
3. Add structured logs, request IDs, error monitoring, metrics, and health/readiness checks.
4. Measure database query performance under representative data.
5. Optimize indexes, query plans, and connection-pool settings.
6. Add caching only for measured read bottlenecks.
7. Add asynchronous workers only when a real slow/background workload exists.
8. Isolate code execution into a separate security boundary if automatic judging becomes a product requirement.
9. Consider service extraction only when scaling or team boundaries justify the operational cost.

---

# Part IX — Interview Explanation

## 30. Two-minute project explanation

> I built a DSA Mock Interview Platform as a FastAPI modular monolith backed by PostgreSQL. The platform allows users to browse curated coding-question collections, filter questions by topic and difficulty, record attempts, generate mock interviews, submit outcomes, and track progress.
>
> I organized the backend by feature. Each feature has routers for HTTP contracts, Pydantic schemas for validation and serialization, services for business rules, and repositories for SQLAlchemy queries. Shared infrastructure handles database sessions, configuration, authentication, and authorization.
>
> For identity, I use Argon2 password hashing, short-lived JWT access tokens, and opaque refresh tokens. Refresh tokens are stored only as SHA-256 hashes. Rotation is transactional, uses row-level locking, and detects reuse through token families. Authorization is resource-action RBAC, where users are assigned to groups and groups receive permissions.
>
> The core mock-interview design separates MockSession from SessionQuestion and Attempt. When a mock is created, I select never-attempted eligible questions randomly first, then fill remaining slots using questions whose latest attempt is oldest. I persist the selected questions and their positions so a session remains stable when reopened.
>
> For correctness, I combine service-level validation with database constraints. A unique constraint prevents more than one attempt per mock question, and the parent session row is locked during submission and completion so those operations cannot race. Progress is computed from per-user attempt aggregates, counting unique questions and considering a question solved if it has ever been solved.
>
> I chose a modular monolith rather than microservices because the domain is cohesive and transactional. It keeps deployment and consistency simple while preserving module boundaries that can evolve independently.

## 31. Five-minute HLD explanation

1. Start with the browser/API client and the `/api/v1` FastAPI boundary.
2. Explain the feature modules: auth, topics, questions, collections, attempts, mocks, progress.
3. Explain the router → schema/dependencies → service → repository → SQLAlchemy/PostgreSQL flow.
4. Show the ER diagram and explain why attempts and session questions are separate entities.
5. Explain the mock generation policy and why selected questions are persisted.
6. Explain row locks and unique constraints as complementary concurrency controls.
7. Close with the modular monolith trade-off and future scaling path.

## 32. Deep-dive interview questions

### Architecture

**Q: Why did you choose a modular monolith?**  
A: The domain is cohesive and many workflows rely on relational transactions. A modular monolith gives clear code ownership without distributed transaction and deployment complexity.

**Q: What is the responsibility of each layer?**  
A: Routers handle HTTP, schemas validate and serialize, services enforce business rules and transaction orchestration, repositories encapsulate SQL queries, and models represent persistence.

**Q: Why PostgreSQL?**  
A: The domain is relational, with strong ownership and referential integrity requirements. Constraints, transactions, grouping, and row-level locks are useful for attempts and mock-session lifecycle correctness.

### Data modeling

**Q: Why is Attempt a separate table?**  
A: It represents a user's event/history against reusable question content. It supports repeated practice and per-user analytics.

**Q: Why do you have SessionQuestion?**  
A: It persists exact question membership and ordering for a mock. It also gives a stable identity to which the one allowed mock outcome can be attached.

**Q: Why are collections boolean flags?**  
A: The current collections are fixed and few. A join table becomes preferable if collections are dynamic or user-managed.

**Q: Why soft-delete questions?**  
A: Historical attempts and mock sessions should remain readable even after a question is removed from future practice.

### Authentication and authorization

**Q: Why both access and refresh tokens?**  
A: Short-lived access tokens limit exposure, while refresh tokens allow session renewal without asking users to log in frequently.

**Q: Why store only a refresh-token hash?**  
A: A database leak should not reveal reusable refresh credentials.

**Q: Why rotate refresh tokens?**  
A: Each refresh invalidates the old token and issues a replacement. Reuse of a rotated token can indicate replay, so the family is revoked.

**Q: Why use RBAC permissions rather than checking `role == ADMIN`?**  
A: Routes declare resource-action capabilities. Permission assignments can change without rewriting every route's role logic.

**Q: Does logout invalidate an access token immediately?**  
A: No. Current logout revokes the refresh-token family. An access JWT remains valid until its short expiry because there is no access-token denylist or token-version check.

### Mock workflow and concurrency

**Q: How do you avoid duplicate mock questions?**  
A: Selection returns unique eligible question rows, and the database also has a unique `(session_id, question_id)` constraint.

**Q: How do you avoid duplicate submissions?**  
A: The service checks for an existing attempt, and the database enforces a unique `session_question_id`. The constraint is the final defense under concurrency.

**Q: Why lock the session row?**  
A: Submit and complete both lock the same parent session row. This serializes lifecycle mutations and prevents completion from racing with a submission.

**Q: Why require SKIPPED for unanswered questions?**  
A: Completion requires exactly one outcome for every selected question. An explicit skipped status makes the result complete and unambiguous.

**Q: Why randomize unattempted questions but order attempted ones by recency?**  
A: Randomization provides variety among unseen questions. Oldest-latest-attempt-first prioritizes questions the user has not revisited recently.

### Analytics and scale

**Q: Why count unique questions instead of attempts?**  
A: Repeated attempts should not inflate breadth of practice. The progress query groups attempts by question.

**Q: What happens when progress queries become slow?**  
A: First inspect query plans and indexes. If needed, introduce caching or precomputed aggregates with an explicit consistency strategy.

**Q: What is the biggest current scaling risk in mock selection?**  
A: Random ordering can become expensive as the eligible question pool grows. I would measure it and replace it with a sampling strategy if it becomes a demonstrated bottleneck.

**Q: Why not use Redis or a queue today?**  
A: There is no current workload that requires them. Adding infrastructure without a use case creates operational and consistency costs.

### Security and future scope

**Q: Do you execute user-submitted code?**  
A: Not inside the API. Run/Submit send the code and test cases to the external OnlineCompiler.io sandbox, which enforces time limits and isolation; the backend stores the verdict and updates progress from it. Hidden test inputs and outputs are never returned to the client.

**Q: What would you harden before production?**  
A: CSRF protection for cookie-authenticated endpoints, strict CORS, secure cookies, rate limiting, secret management, observability, backups, and PostgreSQL concurrency tests in CI.

---

# Part X — Source Code Map and Accuracy Notes

## 33. Where to find each design

| Design area | Main source files |
|---|---|
| Application construction | `src/dsa_mock_api/main.py` |
| API composition | `src/dsa_mock_api/api/v1/router.py` |
| Settings | `src/dsa_mock_api/core/config.py` |
| Password/JWT primitives | `src/dsa_mock_api/core/security.py` |
| DB dependency and session | `src/dsa_mock_api/core/dependencies.py`, `database/session.py` |
| ORM entities | `src/dsa_mock_api/database/models/` |
| Auth routes/services/tokens | `modules/auth/` |
| Topic CRUD | `modules/topics/` |
| Question CRUD | `modules/questions/` |
| Collection queries | `modules/collections/` |
| Attempts | `modules/attempts/` |
| Mock selection and lifecycle | `modules/mocks/` |
| Progress aggregation | `modules/progress/` |
| Seed roles/permissions | `src/dsa_mock_api/scripts/seed_permissions.py` |
| Seed topics | `src/dsa_mock_api/scripts/seed_topics.py` |
| Schema history | `migrations/versions/` |
| Local PostgreSQL service | `docker-compose.yml` |
| Auth-specific explanation | `docs/AUTHENTICATION.md` |

## 34. Accuracy and implementation-status notes

This document was prepared by inspecting the uploaded `dsa-mock-api(6).zip` source snapshot, including the FastAPI routers, services, repositories, SQLAlchemy models, Alembic migrations, seed scripts, Docker Compose file, and authentication documentation.

The following distinctions are intentional:

- The architecture described as **current** is grounded in the inspected source.
- The React frontend is a separate project and is not part of this backend source snapshot.
- The target deployment diagram is illustrative; it is not a deployed infrastructure declaration.
- Redis, message brokers, background workers, email delivery, and bulk question synchronization are future possibilities, not current integrations. Per-question import (Jina Reader + Groq) and code execution (OnlineCompiler.io) are current integrations.
- The `ABANDONED` session state exists in the model, but the reviewed public API does not expose an abandon endpoint.
- `AuthEvent` exists as a model, but a complete event-writing/audit pipeline was not established by the inspected request flows.
- The source snapshot contained SQLite API tests. PostgreSQL migrations and concurrency tests were exercised separately in the project workflow; the later integration test directory was not present in the uploaded snapshot.
- Security recommendations are explicitly marked as remaining production work rather than claimed as already implemented.

**Keep this document synchronized with code.** When a design decision or workflow changes, update the relevant diagram, source map, and implementation-status note in the same pull request.
