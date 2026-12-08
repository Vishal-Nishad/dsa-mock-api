# DSA Mock   Platform — Backend &   Guide

> A single technical guide to the non-authentication modules, application architecture, database design, business workflows, API behavior, testing strategy, and   questions for the FastAPI backend.
>
> **Authentication and authorization are intentionally not explained here.** Their implementation is documented separately in [`AUTHENTICATION.md`](./AUTHENTICATION.md).

---

## 1. Project overview

The DSA Mock   Platform helps a user prepare for coding  s by organizing problems into topics and curated collections, recording attempts, generating personalized mock sessions, evaluating session outcomes, and tracking progress.

The backend is built with:

- **FastAPI** — HTTP API and dependency injection.
- **Pydantic v2** — request validation and response serialization.
- **SQLAlchemy 2.x** — ORM and database queries.
- **Alembic** — version-controlled database migrations.
- **PostgreSQL** — production relational database.
- **SQLite** — lightweight database used by the existing automated API/unit test suite.
- **Pytest** — automated tests.

The API is mounted under `/api/v1`.

### Main capabilities

1. Maintain DSA topics.
2. Maintain questions and their difficulty, topic, and collection membership.
3. Browse `ALL`, `BLIND_75`, and `TOP_150` collections.
4. Record a user's question attempts.
5. Generate mock sessions using a defined question-selection policy.
6. Submit one outcome for each question in a mock session.
7. Complete a session and calculate its result.
8. Show user-specific progress at overall, collection, and topic levels.

### Scope of this document

This guide covers:

- Topics
- Questions
- Collections
- Attempts
- Mock sessions and mock lifecycle
- Progress analytics
- Shared architecture, database relationships, transactions, constraints, testing, and   questions

It does **not** explain authentication, token handling, password hashing, roles, permission seeding, or authorization design. Refer to `docs/AUTHENTICATION.md` for those topics.

---

## 2. High-level architecture

The project follows a modular, layered structure. Each business module separates HTTP handling, validation, business rules, and database access.

```text
Client
  |
  v
FastAPI Router
  |
  v
Pydantic Request Schema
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

### Responsibility of each layer

| Layer | Responsibility | Example |
|---|---|---|
| Router | Defines HTTP method, path, dependencies, status code, and response model | `modules/questions/router.py` |
| Schema | Validates incoming data and shapes outgoing data | `modules/questions/schemas.py` |
| Service | Implements business rules and transaction boundaries | `modules/questions/service.py` |
| Repository | Encapsulates SQLAlchemy queries and persistence operations | `modules/questions/repository.py` |
| Model | Defines database tables, columns, relationships, and constraints | `database/models/question.py` |

### Why separate these layers?

- **Maintainability:** HTTP concerns do not get mixed with SQL queries.
- **Testability:** Business logic can be tested independently of routing.
- **Reusability:** A service can be called by more than one route or workflow.
- **Clarity:** Each file has a focused responsibility.
- **Change isolation:** A database query can change without rewriting the API contract.

### Example request flow

For `POST /api/v1/questions/`:

1. FastAPI matches the route.
2. Pydantic validates the JSON body against `QuestionCreate`.
3. The router obtains a database session through `get_db`.
4. The service checks that the selected topic exists and is active.
5. The service checks the LeetCode ID uniqueness rule.
6. The repository creates and flushes the SQLAlchemy object.
7. The service commits the transaction.
8. The repository reloads the question with its topic relationship.
9. FastAPI serializes the result using `QuestionResponse`.

---

## 3. Domain model and database relationships

The core domain tables are:

- `topics`
- `questions`
- `attempts`
- `mock_sessions`
- `session_questions`

The authentication tables are part of the application database but are outside the scope of this guide.

### Entity relationship overview

```text
Topic
  |
  | 1-to-many
  v
Question
  |  \
  |   \ 1-to-many
  |    v
  |  Attempt
  |
  | 1-to-many
  v
SessionQuestion
  ^
  | many-to-1
MockSession
  |
  | 1-to-many
  v
SessionQuestion
  |
  | 0-or-1 session-linked Attempt
  v
Attempt
```

A `Question` belongs to one `Topic`. A topic can contain many questions.

A `MockSession` contains many `SessionQuestion` rows. Each `SessionQuestion` is a snapshot/reference to one question at a specific position in that session.

An `Attempt` records the outcome for a question. A normal practice attempt may have `session_question_id = NULL`. A mock-session submission references the corresponding `SessionQuestion`.

### Important database constraints

| Table | Constraint | Purpose |
|---|---|---|
| `topics` | Unique topic name | Prevent duplicate topic names |
| `questions` | Unique nullable `leetcode_id` | Prevent duplicate LeetCode problem IDs |
| `questions` | Foreign key to `topics.id` | Every question must reference a topic |
| `attempts` | Foreign key to user and question | Keep attempt ownership and question references valid |
| `attempts` | Unique nullable `session_question_id` | Prevent more than one attempt/submission for a mock question |
| `mock_sessions` | Foreign key to user | Associate a session with its owner |
| `session_questions` | Unique `(session_id, position)` | Prevent duplicate positions within one session |
| `session_questions` | Unique `(session_id, question_id)` | Prevent the same question appearing twice in one session |

The unique constraint on `attempts.session_question_id` is particularly important. SQL databases allow multiple `NULL` values in a normal unique constraint, so users can create multiple standalone attempts while a particular mock question can have only one linked submission.

### Why use foreign keys?

Foreign keys enforce referential integrity at the database level. They prevent rows from referencing records that do not exist and define what happens when referenced records are deleted.

### Why use indexes?

Indexes help the database find rows without scanning the entire table. The project includes indexes for commonly filtered or joined fields, such as question topic/difficulty and attempt ownership, question, session-question, and attempt time.

An index improves reads but adds storage and write overhead. Indexes should be based on actual query patterns rather than added to every column.

---

## 4. Shared enums and state values

The application uses string enums to constrain important domain values.

### Difficulty

- `EASY`
- `MEDIUM`
- `HARD`

### Attempt status

- `SOLVED`
- `PARTIALLY_SOLVED`
- `NOT_SOLVED`
- `SKIPPED`

These values describe the user's outcome for a question. They are not the same as the lifecycle status of a mock session.

### Mock session status

- `IN_PROGRESS`
- `COMPLETED`
- `ABANDONED`

### Collection type

- `ALL`
- `BLIND_75`
- `TOP_150`

Using enums avoids inconsistent free-form values such as `"Solved"`, `"solved"`, and `"DONE"`.

---

## 5. Topic module

### Purpose

A topic groups related DSA questions. Examples include Arrays, Strings, Trees, Graphs, Dynamic Programming, and Backtracking.

Topics make it possible to:

- Filter the question bank.
- Let users choose the topics for a mock  .
- Calculate topic-wise progress.
- Organize questions without duplicating topic names on every question.

### Data model

The `topics` table contains:

| Field | Purpose |
|---|---|
| `id` | Primary key |
| `name` | Unique topic name |
| `description` | Optional explanation |
| `is_active` | Controls whether the topic is available |
| `created_at` | Creation timestamp |
| `updated_at` | Last update timestamp |

A topic has a one-to-many relationship with `Question`.

### Operations

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/topics/` | Create a topic |
| GET | `/api/v1/topics/` | List active topics |
| GET | `/api/v1/topics/{topic_id}` | Get one active topic |
| PATCH | `/api/v1/topics/{topic_id}` | Update topic fields |
| DELETE | `/api/v1/topics/{topic_id}` | Soft-delete a topic |

The list endpoint supports `offset` and `limit`. The default limit is 50 and the maximum is 100.

### Business logic

**Create**
1. Validate and trim the topic name.
2. Check whether a topic with that name already exists.
3. Create the row.
4. Flush to send the insert within the current transaction.
5. Commit and refresh the object.
6. Return the created topic.

A duplicate topic name results in HTTP `409 Conflict`. The database unique constraint is still required because two concurrent requests can pass the initial application-level check.

**Read**
- Only active topics are returned by the list operation.
- A lookup for a missing or inactive topic returns `404 Not Found`.

**Update**
- Only fields supplied by the client are changed.
- An empty PATCH body is rejected.
- A supplied name is normalized and checked for uniqueness.
- The service commits the update and returns the refreshed object.

**Delete**
- The operation is a soft delete: it sets `is_active = false`.
- The row is not physically removed.
- Existing questions and historical attempts retain their relationships.

### Why soft delete?

A topic may already be referenced by questions and historical activity. Physically deleting it could break references or remove useful history. Soft deletion makes the topic unavailable for new active workflows while preserving existing records.

###   questions

**Q1. Why is Topic a separate table instead of storing the topic name in every Question row?**

A separate table avoids repeating topic names across questions. It provides referential integrity, makes renaming a topic straightforward, and supports topic-level filtering and analytics.

**Q2. Why is the topic name unique?**

A topic represents one canonical category. Duplicate names would make filtering, administration, and progress reporting ambiguous. The database unique constraint guarantees this even under concurrent requests.

**Q3. Why does the service check for a duplicate name if the database already has a unique constraint?**

The application check gives a clear domain-level response before attempting the insert. The database constraint is the final concurrency-safe guarantee. Both are useful; the application check alone is not sufficient.

**Q4. Why use soft deletion?**

Questions and historical attempts may still reference the topic. Soft deletion preserves those relationships and historical data while excluding the topic from active workflows.

**Q5. What is the difference between `flush()` and `commit()`?**

`flush()` sends pending SQL statements to the database inside the current transaction. It can populate generated primary keys and surface many constraint errors, but it does not make the transaction permanent. `commit()` commits the transaction.

---

## 6. Question module

### Purpose

The Question module manages the central DSA problem bank. A question contains its statement, difficulty, topic, optional external problem link, and membership flags for curated collections.

### Data model

The `questions` table contains:

| Field | Purpose |
|---|---|
| `id` | Primary key |
| `title` | Question title |
| `description` | Problem statement |
| `leetcode_id` | Optional unique LeetCode problem ID |
| `difficulty` | `EASY`, `MEDIUM`, or `HARD` |
| `topic_id` | Foreign key to `topics.id` |
| `problem_url` | Optional external problem URL |
| `is_blind_75` | Whether the question belongs to Blind 75 |
| `is_top_150` | Whether the question belongs to Top 150 |
| `is_active` | Whether the question is available in active workflows |
| `created_at`, `updated_at` | Timestamps |

A question belongs to exactly one topic. It can belong to both curated collections, one of them, or neither.

### Operations

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/questions/` | Create a question |
| GET | `/api/v1/questions/` | List active questions |
| GET | `/api/v1/questions/{question_id}` | Get one active question |
| PATCH | `/api/v1/questions/{question_id}` | Update a question |
| DELETE | `/api/v1/questions/{question_id}` | Soft-delete a question |

The list endpoint supports:

- `offset`
- `limit` (default 50, maximum 100)
- `topic_id`
- `difficulty`
- `collection`

### Business logic

**Create**
1. Validate required text and enum values with Pydantic.
2. Trim the title and description and reject blank values.
3. Verify that the referenced topic exists and is active.
4. Check that a supplied `leetcode_id` is not already used.
5. Insert, commit, and reload the question with its topic.

**Read**
- Only active questions associated with active topics are returned in normal question listings.
- The response includes a compact nested topic object.
- Pagination and optional filters are applied in the repository query.

**Update**
- PATCH uses `exclude_unset=True`, so omitted fields remain unchanged.
- A supplied topic must be active.
- A supplied LeetCode ID must remain unique, excluding the current question from the duplicate check.
- Database integrity errors are rolled back and translated into a conflict response.

**Delete**
- Soft deletion sets `is_active = false`.
- The question row and historical attempts remain in the database.
- Inactive questions are excluded from active question browsing, collection results, mock selection, and progress totals.

### Why use a LeetCode ID and a separate internal ID?

The internal primary key is the stable identifier used by this application and its foreign keys. The LeetCode ID is an optional external identifier useful for mapping the local question to the corresponding LeetCode problem. The two identifiers serve different purposes.

### Why index `(topic_id, difficulty)`?

The question list supports filtering by topic and difficulty. A composite index can help these queries. The actual benefit depends on data distribution and query plans, but the index reflects a known access pattern.

###   questions

**Q1. Why does Question reference Topic through a foreign key?**

It ensures every question is assigned to an existing topic and prevents inconsistent topic references.

**Q2. Why are `is_blind_75` and `is_top_150` boolean fields?**

The current design models the two curated collections as membership flags on a question. This keeps collection membership simple and avoids a separate collection-mapping table for the current fixed set of collections.

**Q3. Can one question belong to both Blind 75 and Top 150?**

Yes. The two flags are independent booleans, so both can be true.

**Q4. Why is `leetcode_id` nullable but unique?**

Some questions may not have a LeetCode mapping. When an ID is supplied, it must not be duplicated. The internal `id` remains the application's primary key.

**Q5. Why does the update service exclude the current question from the uniqueness check?**

When updating a question without changing its LeetCode ID, the existing row naturally matches that ID. Excluding the current row prevents the question from conflicting with itself while still detecting duplicates belonging to other questions.

**Q6. Why use `PATCH` for updates?**

PATCH represents a partial update. The client can send only the fields it wants to change instead of resubmitting the entire resource.

**Q7. Why soft-delete questions?**

Attempts and mock sessions may refer to a question. Soft deletion preserves history and referential integrity while preventing the question from being selected in new active workflows.

---

## 7. Collections module

### Purpose

Collections provide named views over the question bank. They allow users to practice a curated set of questions without maintaining duplicate question records.

The supported collections are:

| Collection | Meaning |
|---|---|
| `ALL` | All active questions under active topics |
| `BLIND_75` | Active questions where `is_blind_75 = true` |
| `TOP_150` | Active questions where `is_top_150 = true` |

### Important design decision: collections are not database entities

There is no separate `collections` table or `collection_questions` mapping table in the current design.

Instead:
- `BLIND_75` is derived from `questions.is_blind_75`.
- `TOP_150` is derived from `questions.is_top_150`.
- `ALL` is the dynamic set of all eligible active questions.

This is appropriate for a small, fixed set of curated collections. If users need to create arbitrary collections or collections need metadata and many-to-many membership, a normalized collection table and mapping table may become a better design.

### Operations

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/collections/` | List supported collections and question counts |
| GET | `/api/v1/collections/{collection_name}` | Get collection information |
| GET | `/api/v1/collections/{collection_name}/questions` | List collection questions |
| GET | `/api/v1/collections/{collection_name}/stats` | Get difficulty and topic statistics |

Collection question listing supports `offset`, `limit`, `topic_id`, and `difficulty`.

### Business logic

- Collection names are parsed case-insensitively by trimming and converting the supplied value to uppercase.
- Unsupported names return `404 Not Found` and list the supported collection values.
- Every collection query includes only active questions whose topics are active.
- Blind 75 and Top 150 add their corresponding boolean membership filter.
- `ALL` does not add a collection-membership filter.
- Statistics are computed from database queries: total count, difficulty counts, and topic breakdown.

### Why calculate collection counts dynamically?

The collection membership flags and active states can change when an administrator edits questions. Calculating counts from the current question table avoids maintaining duplicate counters that could become stale.

###   questions

**Q1. Why did you not create a Collection table?**

The current requirement has only three predefined collections. Two of them can be represented by boolean flags, and `ALL` is simply the active question set. A separate collection model would add tables and joins without providing a current business benefit.

**Q2. What is the limitation of this approach?**

It is not flexible for user-created collections, arbitrary collection metadata, or a large and frequently changing number of collections. A many-to-many design would be more suitable for those requirements.

**Q3. Why does `ALL` not mean every row in the database?**

Inactive questions and questions belonging to inactive topics should not be available in current practice workflows. Therefore, `ALL` means all eligible active questions, not all historical rows.

**Q4. Why do collection statistics use database aggregation?**

The database can count and group rows efficiently. Fetching every question into Python just to count difficulty and topic totals would use more memory and transfer unnecessary data.

**Q5. Why validate a collection name in the service layer?**

The service owns the collection-domain rule and translates unsupported values into a consistent HTTP error. The repository then receives a valid enum rather than arbitrary strings.

---

## 8. Attempts module

### Purpose

An Attempt represents one recorded outcome for a question. It stores what happened when a user tried to solve a question, including status, time taken, notes, and optionally the mock-session question it belongs to.

Attempts power:
- User practice history.
- Least-recently-attempted question selection.
- Mock-session submissions.
- Progress calculations.

### Data model

The `attempts` table contains:

| Field | Purpose |
|---|---|
| `id` | Primary key |
| `user_id` | Owner of the attempt |
| `question_id` | Question that was attempted |
| `session_question_id` | Optional link to a question inside a mock session |
| `status` | Attempt outcome |
| `time_taken_seconds` | Optional non-negative duration |
| `notes` | Optional notes |
| `attempted_at` | Timestamp of the attempt |

### Operations

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/attempts/` | Record a standalone or session-linked attempt |
| GET | `/api/v1/attempts/` | List the current user's attempts |
| GET | `/api/v1/attempts/{attempt_id}` | Get one attempt belonging to the current user |

The list endpoint supports pagination and optional `question_id` and `status` filters.

### Business logic

**Create**
1. Verify that the question exists and is active and its topic is active.
2. If `session_question_id` is supplied, load that session question.
3. Lock the parent mock-session row with `SELECT ... FOR UPDATE`.
4. Verify that the session belongs to the current user.
5. Verify that the selected session question references the same `question_id`.
6. Verify that the parent session is still `IN_PROGRESS`.
7. Insert and commit the attempt.
8. If the unique session-question constraint is violated, return `409 Conflict`.

The parent-session lock serializes session-linked submissions with mock completion in PostgreSQL. This prevents a submission and completion operation from independently proceeding based on conflicting session states.

**Read**
- Attempt queries always filter by the current user's `user_id`.
- The detail endpoint returns `404` if the attempt does not exist or does not belong to that user.
- Results are ordered newest first.

### Standalone attempts vs. mock-linked attempts

| Standalone practice | Mock submission |
|---|---|
| `session_question_id` is `NULL` | `session_question_id` references a session question |
| Can record repeated attempts for the same question | One submission is allowed for each session question |
| Does not belong to a mock lifecycle | Must belong to an in-progress session |
| Useful for ordinary practice history | Used for mock completion and scoring |

### Why store attempts instead of a single `is_solved` flag on Question?

A question is shared by all users, but each user's history is different. A single `is_solved` field on Question would incorrectly make one user's result global. Attempts store user-specific history and allow repeated practice.

### Why use a unique constraint on `session_question_id`?

A mock question should have one final recorded outcome in the current lifecycle. Application checks provide a friendly error, but concurrent requests can race. The database unique constraint is the final guarantee that two submissions cannot both be stored for the same session question.

###   questions

**Q1. Why is Attempt a separate table?**

Attempt is user-specific activity, not an attribute of a Question. It records history over time and supports multiple users and repeated standalone practice.

**Q2. Why can `session_question_id` be nullable?**

Not every attempt comes from a mock  . Users can practice a question independently. A nullable foreign key supports both standalone attempts and mock-linked submissions in one table.

**Q3. How do you prevent duplicate mock submissions?**

The service checks whether an attempt already exists for the session question. The database also has a unique constraint on `session_question_id`. The database constraint handles race conditions where two requests pass the application check at nearly the same time.

**Q4. What is a race condition in this workflow?**

Two requests may both read that no attempt exists and then both try to insert one. Without a database constraint or suitable locking, both could succeed. The unique constraint ensures only one insert succeeds.

**Q5. Why use `SELECT FOR UPDATE` on the parent mock session?**

It obtains a row-level lock on the session. Session-linked attempt creation and session completion both lock that same parent row, serializing those operations in PostgreSQL and preventing conflicting lifecycle transitions.

**Q6. Does SQLite provide the same row-lock behavior?**

No. SQLite does not provide PostgreSQL's equivalent `SELECT FOR UPDATE` row-lock semantics. That is why PostgreSQL integration tests are important for concurrency behavior.

**Q7. Why filter attempts by `user_id` in the repository?**

It scopes every read to the owner and prevents one user from retrieving another user's attempt by guessing an ID. This is a data-isolation rule and should be enforced in the query itself.

---

## 9. Mock sessions module

### Purpose

The Mocks module creates and manages   sessions. It chooses a fixed set of questions, stores their order, records outcomes, and calculates a result when the session is completed.

A mock session is not just a query that returns random questions. It is a persistent record of a particular   attempt.

### Data model

#### `mock_sessions`

| Field | Purpose |
|---|---|
| `id` | Session primary key |
| `user_id` | Session owner |
| `collection` | Source collection |
| `total_questions` | Number of questions selected |
| `selected_topic_ids` | Snapshot of the topic filter used at creation |
| `status` | `IN_PROGRESS`, `COMPLETED`, or `ABANDONED` |
| `started_at` | Session start time |
| `completed_at` | Completion time, if completed |
| `created_at` | Row creation time |

#### `session_questions`

| Field | Purpose |
|---|---|
| `id` | Session-question primary key |
| `session_id` | Parent mock session |
| `question_id` | Selected question |
| `position` | Stable order within the session |
| `created_at` | Creation timestamp |

`session_questions` is an association/entity table between a mock session and its selected questions. It contains extra information—especially `position`—so a plain many-to-many relationship is not sufficient.

### Why save selected questions?

The selected questions must remain stable after session creation. If the system generated the question list again on every GET request, the questions could change between page refreshes and the user's answers might no longer match the displayed questions.

The session therefore stores the selected question IDs and their positions.

### Why snapshot `selected_topic_ids`?

The session records which topic filter was used when it was created. If the available topics or questions change later, the stored session still describes the original selection criteria.

### Question-selection policy

The project uses an `UnattemptedFirstSelectionPolicy`, exposed through a `MockSelectionEngine`.

The policy is:

1. Find eligible active questions in the selected collection and topics.
2. Select never-attempted questions first, in random order.
3. If there are not enough never-attempted questions, fill the remaining slots with previously attempted questions.
4. Previously attempted questions are ordered by their latest attempt timestamp, oldest first.
5. Return the selected questions in the order in which they will be assigned positions.

Example:

- User requests 5 questions.
- 3 eligible questions have never been attempted.
- The system selects those 3 randomly.
- It needs 2 more questions.
- It selects the 2 previously attempted questions whose most recent attempts are oldest.

This balances new coverage with revision of older questions.

### What does “least recently attempted” mean?

The repository groups attempts by `question_id` and calculates `MAX(attempted_at)` for each question. It then sorts those latest timestamps in ascending order.

It does **not** sort by the first-ever attempt. It sorts by the most recent attempt for each question, so a question practiced yesterday is considered more recently attempted than one last practiced several weeks ago.

### Mock creation workflow

`POST /api/v1/mocks/`

Request shape:

```json
{
  "collection": "BLIND_75",
  "question_count": 5,
  "topic_ids": [1, 2, 3]
}
```

`topic_ids` is optional. If omitted, all eligible topics represented in the selected collection are used.

The service performs these steps:

1. Retrieve topic IDs that have active eligible questions in the selected collection.
2. If the client supplied topic IDs, verify that every requested topic is eligible.
3. If topic IDs were omitted, use all eligible topic IDs.
4. Count eligible questions for the selected collection and topics.
5. Reject the request if fewer eligible questions exist than requested.
6. Run the selection policy.
7. Verify that the selection returned exactly the requested number of questions.
8. Create the `mock_sessions` row.
9. Create ordered `session_questions` rows with positions starting at 1.
10. Commit the transaction.
11. Reload and return the session with its ordered questions.

The request validates `question_count` between 1 and 150 and rejects duplicate topic IDs.

### Why reject insufficient questions before creating the session?

A session should represent a complete, usable  . Creating a partial session would leave inconsistent state and force the frontend to handle a session that does not meet the requested configuration.

The service also verifies the selected count after selection. If the eligible pool changes between counting and selection, it rejects the operation instead of persisting a partial session.

### Mock endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/mocks/` | Create a mock session |
| GET | `/api/v1/mocks/` | List the current user's sessions |
| GET | `/api/v1/mocks/{session_id}` | Get one session and its ordered questions |
| POST | `/api/v1/mocks/{session_id}/questions/{session_question_id}/submit` | Submit an outcome for one session question |
| POST | `/api/v1/mocks/{session_id}/complete` | Complete the session and return the result |
| GET | `/api/v1/mocks/{session_id}/result` | Retrieve a completed session's result |

### Mock lifecycle

```text
             Create mock
                  |
                  v
             IN_PROGRESS
                  |
          Submit outcomes
          for every question
                  |
                  v
              Complete
                  |
                  v
              COMPLETED
```

`ABANDONED` is another defined session state. In the current implementation, an abandoned session cannot be completed.

### Submit an answer

The submit endpoint accepts:

```json
{
  "status": "SOLVED",
  "time_taken_seconds": 420,
  "notes": "Solved using a hash map."
}
```

The service:

1. Locks the parent session row.
2. Verifies the session belongs to the current user.
3. Verifies the session is `IN_PROGRESS`.
4. Verifies the `session_question_id` belongs to the requested session.
5. Checks whether an attempt already exists for that session question.
6. Creates an Attempt linked to the session question.
7. Commits the transaction.

A duplicate submission returns `409 Conflict`. A submission to a completed or abandoned session is rejected.

### Complete a mock

Completion is allowed only when the number of submitted session questions equals `total_questions`.

If a user did not solve a question, they must still submit an outcome such as `SKIPPED`. This makes every question's final outcome explicit.

The completion operation:

1. Locks the parent session row.
2. Verifies ownership.
3. Returns the existing result if the session is already completed (idempotent behavior).
4. Rejects an abandoned session.
5. Counts submitted questions.
6. Rejects completion if any question has no outcome.
7. Changes the session status to `COMPLETED`.
8. Sets `completed_at`.
9. Commits and returns the calculated result.

### Idempotency

Completing an already completed session returns its existing result rather than completing it again or changing the result. This makes retries safer when a client does not know whether the first completion request succeeded.

Submission itself is not repeatable: a second submission for the same session question returns a conflict.

### Result calculation

The result includes:

- Total questions
- Submitted questions
- Remaining questions
- Solved count
- Partially solved count
- Not solved count
- Skipped count
- Score percentage
- Total recorded time
- Start and completion timestamps
- Per-question result and attempt details

The score formula is:

```text
score_percentage = (solved_count / total_questions) * 100
```

The score is based only on `SOLVED` outcomes. `PARTIALLY_SOLVED`, `NOT_SOLVED`, and `SKIPPED` do not contribute to the solved count.

###   questions

**Q1. Why do you need both MockSession and SessionQuestion?**

A mock session is the parent   record. SessionQuestion records each selected question and its position. The association row is necessary because it stores session-specific data such as ordering and provides a stable ID for submissions.

**Q2. Why persist the selected questions instead of selecting them on every request?**

The   must remain stable. Persisting selected questions prevents the question list from changing on refresh and preserves the relationship between a displayed question and its submitted outcome.

**Q3. Explain the question-selection algorithm.**

It first randomly selects eligible questions the user has never attempted. If that does not fill the requested count, it selects previously attempted questions ordered by each question's latest attempt timestamp, oldest first.

**Q4. Why randomize only the unattempted questions?**

Randomization gives users varied exposure to unseen questions. Previously attempted questions use least-recently-attempted ordering to prioritize revision of questions that have not been practiced recently.

**Q5. How do you calculate the latest attempt for a question?**

The repository groups attempts by question and uses `MAX(attempted_at)`. That gives one latest-attempt timestamp per question for the current user.

**Q6. What happens if a user requests more questions than are available?**

The service returns `422 Unprocessable Entity` and does not persist a partial mock session.

**Q7. What happens if the eligible question pool changes between counting and selecting?**

The service checks that the selection returns exactly the requested number. If not, it raises a conflict and rolls back rather than saving a partial session.

**Q8. Why is `position` stored in SessionQuestion?**

It preserves the exact order of questions in the  . The relationship is explicitly ordered by `SessionQuestion.position`.

**Q9. Why does the mock creation operation use one transaction?**

The parent session and all its session-question rows form one logical unit. If any step fails, the transaction is rolled back so the database does not retain a session with missing question rows.

**Q10. Why lock the parent session during submission and completion?**

Both operations change or depend on the same session lifecycle. Locking the parent row in PostgreSQL serializes these operations and avoids a submission racing with completion.

**Q11. How do you prevent two requests from submitting the same question simultaneously?**

The service checks for an existing attempt, but that check alone is vulnerable to a race. The unique database constraint on `attempts.session_question_id` ensures only one insert can succeed.

**Q12. Why must every question have an outcome before completion?**

It gives the result a consistent denominator and makes the user's outcome explicit for every selected question. An unanswered question should be submitted as `SKIPPED` rather than silently omitted.

**Q13. What is idempotency in the completion endpoint?**

Repeating completion for an already completed session returns the existing result. The operation does not create another result or alter the completed state.

**Q14. Why is the result unavailable before completion?**

The result represents the final outcome of the  . Before completion, the session is still mutable and may have unanswered questions, so the API returns a conflict instead of presenting a final score.

---

## 10. Progress module

### Purpose

The Progress module converts the user's attempt and mock-session history into useful performance metrics.

It supports:
- Overall question progress.
- Collection-wise progress.
- Topic-wise progress.
- Mock-session counts.
- Total attempts.
- Recent attempt history.

The module is read-only; it calculates metrics from existing questions, topics, attempts, and mock sessions.

### Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/progress/overview` | Overall question progress, mock counts, total attempts, recent attempts |
| GET | `/api/v1/progress/collections` | Progress for ALL, Blind 75, and Top 150 |
| GET | `/api/v1/progress/topics` | Progress grouped by topic; supports a collection filter |

`overview` accepts `recent_limit` from 1 to 50, default 10.

`topics` accepts a `collection` query parameter and defaults to `ALL`.

### Metrics

For each eligible question set, the module calculates:

| Metric | Meaning |
|---|---|
| `total_questions` | Number of active eligible questions |
| `attempted_questions` | Number of distinct questions the user has attempted |
| `solved_questions` | Number of distinct questions with at least one `SOLVED` attempt |
| `unattempted_questions` | Total minus distinct attempted questions |
| `attempted_not_solved_questions` | Distinct attempted questions minus distinct solved questions |
| `completion_percentage` | Solved questions divided by total questions, multiplied by 100 |

### Important: progress counts unique questions, not attempt rows

A user may attempt the same question multiple times. Those attempts should increase the total attempt count, but they should not make the question count as multiple attempted questions.

The repository builds an aggregate subquery grouped by `Attempt.question_id` for the current user. It calculates:

- Attempt count for the question.
- Whether the user has ever solved the question.
- Latest attempt timestamp.

The outer query joins this one-row-per-question aggregate to active questions. This avoids inflating question progress when a user has repeated attempts.

### What does “solved” mean?

A question counts as solved if the user has at least one attempt with status `SOLVED`. A later unsuccessful attempt does not erase the fact that the user solved it previously.

### Completion percentage

```text
completion_percentage = (solved_questions / total_questions) * 100
```

If there are no eligible questions, the percentage is `0.0` to avoid division by zero.

### Mock-session metrics

The overview also returns counts of the current user's sessions:

- Total sessions
- Completed sessions
- In-progress sessions
- Abandoned sessions

It separately returns the total number of attempt rows and a limited list of recent attempts.

### Why filter active questions and active topics?

Progress is intended to describe the currently available practice set. Inactive questions and questions under inactive topics are excluded from the denominator and related topic/collection metrics.

###   questions

**Q1. Why does progress count distinct questions instead of counting Attempt rows?**

Attempt rows represent activity events. If the user tries one question five times, there are five attempts but only one distinct question attempted. Counting rows would inflate coverage.

**Q2. How do you determine whether a question has ever been solved?**

The aggregate subquery groups attempts by question and calculates a conditional maximum: it returns 1 if at least one attempt has status `SOLVED`, otherwise 0.

**Q3. Why use a subquery for attempt statistics?**

It produces one aggregate row per question before joining to the Question table. This avoids multiplying question rows when a question has multiple attempts and makes the outer aggregation accurate.

**Q4. Why use an outer join between questions and attempt statistics?**

Questions with no attempt must still appear in the total denominator. An outer join keeps those questions and allows the query to count them as unattempted.

**Q5. Why use `COALESCE` in aggregate queries?**

SQL aggregate expressions such as `SUM` can return `NULL` when there are no matching values. `COALESCE(..., 0)` converts that result into zero so the API returns numeric metrics consistently.

**Q6. Why does a later unsuccessful attempt not remove a question from solved progress?**

The metric is “solved at least once,” not “latest attempt is solved.” The aggregate checks whether any attempt for that question has status `SOLVED`.

**Q7. How is collection progress different from overall progress?**

The same metrics are calculated against different eligible question sets. `ALL` uses every active eligible question, while Blind 75 and Top 150 add their respective membership filters.

**Q8. Why calculate progress in SQL instead of loading all attempts into Python?**

The database can group, join, and aggregate the data close to where it is stored. This reduces data transfer and application memory usage, and lets the database optimizer execute the query.

**Q9. What does `attempted_not_solved_questions` represent?**

It is the number of distinct questions the user has attempted but has never solved. It is calculated as attempted distinct questions minus solved distinct questions.

**Q10. Why is the percentage based on solved questions rather than attempted questions?**

The metric is named completion percentage and is intended to measure solved coverage of the eligible question set. Attempted-but-unsolved questions should not count as completed.

---

## 11. API endpoint reference

All endpoints below are mounted under `/api/v1`. Authentication/authorization behavior is intentionally omitted from this document; see `AUTHENTICATION.md`.

### Health and root

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Returns a simple API-running message |
| GET | `/api/v1/health` | Health endpoint |

### Topics

| Method | Path |
|---|---|
| POST | `/api/v1/topics/` |
| GET | `/api/v1/topics/` |
| GET | `/api/v1/topics/{topic_id}` |
| PATCH | `/api/v1/topics/{topic_id}` |
| DELETE | `/api/v1/topics/{topic_id}` |

### Questions

| Method | Path |
|---|---|
| POST | `/api/v1/questions/` |
| GET | `/api/v1/questions/` |
| GET | `/api/v1/questions/{question_id}` |
| PATCH | `/api/v1/questions/{question_id}` |
| DELETE | `/api/v1/questions/{question_id}` |

### Collections

| Method | Path |
|---|---|
| GET | `/api/v1/collections/` |
| GET | `/api/v1/collections/{collection_name}` |
| GET | `/api/v1/collections/{collection_name}/questions` |
| GET | `/api/v1/collections/{collection_name}/stats` |

### Attempts

| Method | Path |
|---|---|
| POST | `/api/v1/attempts/` |
| GET | `/api/v1/attempts/` |
| GET | `/api/v1/attempts/{attempt_id}` |

### Mocks

| Method | Path |
|---|---|
| POST | `/api/v1/mocks/` |
| GET | `/api/v1/mocks/` |
| GET | `/api/v1/mocks/{session_id}` |
| POST | `/api/v1/mocks/{session_id}/questions/{session_question_id}/submit` |
| POST | `/api/v1/mocks/{session_id}/complete` |
| GET | `/api/v1/mocks/{session_id}/result` |

### Progress

| Method | Path |
|---|---|
| GET | `/api/v1/progress/overview` |
| GET | `/api/v1/progress/collections` |
| GET | `/api/v1/progress/topics` |

---

## 12. Validation, errors, and transaction handling

### Pydantic validation

Pydantic schemas validate request data before service logic runs. Examples include:

- Required strings cannot be blank after trimming.
- Enum values must be supported.
- IDs and counts must be positive where required.
- `question_count` must be between 1 and 150.
- `time_taken_seconds` cannot be negative.
- Pagination values have explicit minimums and maximums.
- Duplicate topic IDs in a mock request are rejected.
- PATCH requests must contain at least one field.

This keeps invalid data out of the service and database layers.

### Common HTTP errors

| Status | Meaning in this API |
|---|---|
| `201 Created` | A resource or attempt was created |
| `200 OK` | A read or update succeeded |
| `204 No Content` | A soft-delete operation succeeded |
| `404 Not Found` | The requested resource is missing, inactive where applicable, or outside the user's scope |
| `409 Conflict` | Duplicate data, invalid lifecycle transition, or a conflicting state |
| `422 Unprocessable Entity` | Request validation failed or the requested mock configuration cannot be fulfilled |

### Transaction pattern

Write operations generally follow this pattern:

```python
try:
    # Add or update ORM objects
    db.flush()
    db.commit()
    db.refresh(entity)
except IntegrityError:
    db.rollback()
    # Translate a known database conflict
except Exception:
    db.rollback()
    raise
```

The exact implementation varies by module, but the important principles are:

- Do not commit halfway through a logical multi-row operation.
- Roll back after a failed transaction before reusing the session.
- Let database constraints protect invariants.
- Translate known integrity conflicts into meaningful API responses.
- Do not swallow unexpected exceptions.

### `flush`, `commit`, `refresh`, and `rollback`

| Method | Meaning |
|---|---|
| `flush()` | Sends pending ORM changes to the database inside the current transaction |
| `commit()` | Makes the transaction permanent |
| `refresh()` | Reloads an ORM object from the database |
| `rollback()` | Aborts the current transaction and restores the session to a usable transactional state |

---

## 13. Testing strategy

The project uses Pytest for API and database behavior.

### SQLite test suite

The existing API test suite uses SQLite for fast, isolated tests. It covers topics, questions, collections, attempts, mock creation, mock lifecycle, progress, and API behavior.

### PostgreSQL integration suite

A separate PostgreSQL integration suite checks behavior that should be validated against the production database engine, particularly:

- Required schema constraints.
- Concurrent service-level submissions.
- Database unique-constraint behavior under racing inserts.

SQLite is useful for fast tests, but it does not reproduce all PostgreSQL behavior. In particular, SQLite does not provide the same row-level `SELECT FOR UPDATE` locking behavior. Concurrency and database-specific guarantees therefore need PostgreSQL integration coverage.

### Commands

Run the default suite:

```powershell
uv run pytest -v
```

Run only the PostgreSQL integration suite:

```powershell
uv run pytest -c pytest-postgres.ini -v
```

Run a focused module test file:

```powershell
uv run pytest tests/api/test_mocks.py -v
```

### Latest reported test status

The latest test output shared for this project reported:

- **76 application/API tests passed**
- **3 PostgreSQL integration tests passed**
- **79 tests passed when running the default suite**
- **3 deprecation warnings**

This is a record of the test output shared during development, not a guarantee that future code changes remain passing. Re-run the commands after changes.

### What should be tested when extending the project?

- Happy path.
- Missing or inactive related records.
- Invalid request values.
- Duplicate requests.
- Ownership/data isolation.
- Transaction rollback.
- Concurrent writes where applicable.
- Database constraints on PostgreSQL.
- Regression behavior for existing endpoints.

---

## 14. Design trade-offs and possible future improvements

These are design considerations, not claims that the features are already implemented.

### Collections

The boolean-flag design is simple for three fixed collections. If collections become user-defined or require metadata, consider:

```text
collections
  id
  name
  description

collection_questions
  collection_id
  question_id
```

This provides a many-to-many relationship and avoids adding a boolean column for every new curated collection.

### Attempt history

The current design stores attempt events and uses them for progress and selection. If the product later needs explicit question-level mastery, that can be introduced as a derived or separately maintained concept. Avoid replacing attempt history with a single solved flag.

### Mock selection at scale

The current selection query uses database random ordering for unattempted questions. This is straightforward and fair for a moderate question bank, but `ORDER BY random()` can become expensive on very large candidate sets. At larger scale, benchmark query plans and consider alternative sampling strategies.

### Mock timing

The API stores session start/completion timestamps and per-question `time_taken_seconds`. A client-side timer can provide the   experience, but client time should not be treated as tamper-proof. If strict timing enforcement becomes a requirement, add server-side deadline rules and validate them on submission.

### Abandoned sessions

The status enum includes `ABANDONED`, and completion rejects abandoned sessions. If users need an explicit abandon workflow, add a dedicated endpoint and define whether in-progress attempts are retained, whether the session can ever be resumed, and how abandoned sessions affect analytics.

### Observability

For production, consider structured logs, request IDs, error monitoring, metrics, database monitoring, and tracing. Never log passwords, tokens, or other secrets.

---

## 15. Project-level   questions

### Architecture and design

**Q1. Explain the architecture of your FastAPI project.**

The project uses a modular layered architecture. Routers define HTTP contracts, Pydantic schemas validate requests and responses, services implement business rules and transaction boundaries, repositories contain SQLAlchemy queries, and models define the relational schema. This separates concerns and makes the application easier to test and maintain.

**Q2. Why use FastAPI?**

FastAPI provides typed request handling, dependency injection, automatic OpenAPI documentation, asynchronous support when needed, and integration with Pydantic validation. The current application uses synchronous SQLAlchemy sessions and synchronous route handlers.

**Q3. Why use SQLAlchemy instead of writing raw SQL everywhere?**

SQLAlchemy provides ORM mapping, relationship handling, composable query construction, transaction/session management, and database portability. Raw SQL can still be appropriate for specialized or performance-critical queries.

**Q4. Why use Pydantic schemas separately from SQLAlchemy models?**

Database models describe persistence. Pydantic schemas describe the external API contract. Keeping them separate prevents database implementation details from leaking into requests and responses and allows validation rules that do not belong in the database model.

**Q5. Why use repository and service layers?**

The repository owns data access; the service owns business rules. This makes SQL queries easier to change and business logic easier to test without coupling it to HTTP routing.

**Q6. Why use dependency injection for the database session?**

FastAPI dependencies provide a consistent way to create and close a session per request. It also makes test overrides possible.

**Q7. Why use Alembic?**

Alembic versions schema changes as migrations. It allows development, test, and production databases to move through a controlled schema history instead of relying on ad hoc manual table changes.

### Database and SQL

**Q8. What is referential integrity?**

It is the consistency of relationships between tables. Foreign keys ensure a child row references a valid parent row, subject to the configured delete behavior.

**Q9. What is the difference between a primary key and a unique constraint?**

A primary key uniquely identifies each row and cannot be null. A unique constraint enforces uniqueness for one or more columns but is not necessarily the table's primary identifier.

**Q10. What is a composite index?**

An index over multiple columns. The project has a composite index on question topic and difficulty to support common filtering patterns. Column order matters because database engines can use the leading columns of a composite index most effectively.

**Q11. What is an outer join and where is it used here?**

An outer join retains rows from the left-side table even when there is no matching row on the right. Progress uses an outer join from eligible questions to the user's attempt aggregate so never-attempted questions remain in the total.

**Q12. What is an aggregate query?**

A query that summarizes rows using functions such as `COUNT`, `SUM`, `MAX`, and `GROUP BY`. Progress uses aggregation to calculate distinct question-level attempt metrics.

**Q13. What is the N+1 query problem?**

It occurs when an application loads a list of parent records and then executes an additional query for each record's related data. SQLAlchemy eager-loading options such as `selectinload` are used in relevant repository queries to avoid unnecessary per-row relationship queries.

**Q14. What is transaction atomicity?**

Atomicity means a transaction succeeds completely or is rolled back. Mock creation relies on this so the session and all selected session-question rows are persisted together.

**Q15. What is optimistic vs. pessimistic concurrency control?**

Optimistic control assumes conflicts are uncommon and detects them during update/commit, often through version checks or constraints. Pessimistic control locks rows before modifying or relying on them. The mock lifecycle uses a PostgreSQL row lock on the parent session to serialize conflicting lifecycle operations.

### Business logic and correctness

**Q16. How do you ensure the mock question order does not change?**

The selected question IDs and their positions are persisted in `session_questions`. The relationship is ordered by position when loaded.

**Q17. How do you avoid repeating questions before a user has covered the eligible pool?**

The selection policy prioritizes never-attempted eligible questions. Previously attempted questions are used only to fill remaining slots.

**Q18. How do you decide which previously attempted question to repeat first?**

For each question, the repository finds the maximum attempt timestamp. It orders those latest timestamps ascending, selecting the questions whose most recent attempt is oldest.

**Q19. How do you prevent progress from being inflated by repeated attempts?**

The attempt aggregate is grouped by question ID, producing one row per question before it is joined to the question bank.

**Q20. Why is the database the final authority for uniqueness?**

Application checks can race under concurrent requests. A unique constraint is enforced atomically by the database and prevents duplicate records even when requests execute simultaneously.

**Q21. What does idempotent mean, and where is it used?**

An idempotent operation can be repeated without changing the final outcome after the first successful execution. Completing an already completed mock returns its existing result.

**Q22. Why is an unanswered mock question not silently ignored?**

The session requires one explicit outcome per selected question. The user can submit `SKIPPED` to indicate that a question was not solved or attempted.

### Testing and production readiness

**Q23. Why test with both SQLite and PostgreSQL?**

SQLite is convenient for fast tests, but it does not reproduce every PostgreSQL feature or concurrency behavior. PostgreSQL integration tests validate database-specific constraints and locking behavior.

**Q24. Why is a passing unit/API test suite not enough for concurrency?**

A normal sequential test cannot reliably expose race conditions. Concurrency tests need overlapping operations and must verify the database invariant under competing writes.

**Q25. What would you monitor in production?**

API latency and error rates, database connection pool usage, slow queries, transaction failures, CPU/memory, and application logs. Add request correlation IDs and tracing to diagnose cross-layer failures.

**Q26. How would you improve performance if question browsing became slow?**

Measure first. Inspect query plans, ensure filters and joins have suitable indexes, paginate results, avoid N+1 queries, select only needed columns where appropriate, and cache only data whose freshness requirements allow it.

**Q27. How would you handle a database migration that fails in production?**

Stop the deployment from progressing, inspect the migration and database state, preserve backups, and determine whether the migration partially applied. Use a tested forward fix or a controlled rollback plan; do not blindly edit migration history or manually drop production data.

**Q28. How would you scale the API horizontally?**

Keep application instances stateless, store durable state in PostgreSQL, centralize shared cache/session-like state if introduced, run multiple API workers/instances behind a load balancer, and size database connections across all instances. Background work should be moved to a task queue if long-running operations are introduced.

---

## 16. How to explain the project in an  

A concise project explanation:

> I built a DSA Mock   Platform using FastAPI, Pydantic, SQLAlchemy, Alembic, and PostgreSQL. The platform organizes coding problems by topic and curated collections, records user attempts, generates mock  s, stores a stable question order, captures one outcome per question, calculates mock results, and provides progress analytics.
>
> The backend is organized into router, schema, service, repository, and model layers. One important part is the mock question-selection policy: it prioritizes randomly selected unattempted questions and fills any remaining slots with questions whose latest attempts are oldest. I persist the selected questions and their positions so the   remains stable.
>
> I also handled data integrity and concurrency. For example, a unique constraint prevents duplicate submissions for a session question, and PostgreSQL row locking serializes submission and completion operations. Progress analytics aggregate attempts by question so repeated attempts do not inflate the number of questions attempted or solved. I use SQLite for the fast API test suite and PostgreSQL integration tests for database-specific constraints and concurrency behavior.

### Strong points to emphasize

- Layered FastAPI architecture.
- Clear separation between question bank, attempt history, and mock-session state.
- Selection policy based on user history.
- Stable session-question snapshots and ordering.
- Transactional mock creation.
- Unique constraints for duplicate-submission protection.
- PostgreSQL row locking for lifecycle concurrency.
- Aggregate SQL for accurate progress metrics.
- Soft deletion to preserve historical relationships.
- Separate SQLite and PostgreSQL test coverage.

---

## 17. Quick revision sheet

| Concept | Remember |
|---|---|
| Topic | Category for questions; soft-deleted |
| Question | Problem-bank record; topic FK; collection flags |
| Collection | Fixed logical view, not a separate table |
| Attempt | User's outcome/history for a question |
| MockSession | Parent   record and lifecycle state |
| SessionQuestion | Selected question plus stable position in a session |
| Selection policy | Random unattempted first, then oldest latest attempt |
| Duplicate mock submission | Service check + unique DB constraint |
| Submission/completion race | Lock parent session row in PostgreSQL |
| Mock completion | Every selected question must have an outcome |
| Mock score | Solved count / total questions × 100 |
| Progress | One aggregate row per question, not one per attempt |
| Soft delete | Preserve historical relationships |
| `flush()` | Send SQL within current transaction |
| `commit()` | Persist transaction |
| `rollback()` | Abort transaction |
| SQLite tests | Fast API regression suite |
| PostgreSQL tests | Database constraints and concurrency behavior |

---

## 18. Source code map

```text
src/dsa_mock_api/
├── main.py
├── api/
│   └── v1/
│       ├── router.py
│       └── health.py
├── common/
│   └── enums.py
├── core/
│   ├── config.py
│   ├── dependencies.py
│   └── security.py
├── database/
│   ├── base.py
│   ├── session.py
│   └── models/
│       ├── topic.py
│       ├── question.py
│       ├── attempt.py
│       ├── mock_session.py
│       └── auth.py
└── modules/
    ├── topics/
    │   ├── router.py
    │   ├── schemas.py
    │   ├── service.py
    │   └── repository.py
    ├── questions/
    │   ├── router.py
    │   ├── schemas.py
    │   ├── service.py
    │   └── repository.py
    ├── collections/
    │   ├── router.py
    │   ├── schemas.py
    │   ├── service.py
    │   └── repository.py
    ├── attempts/
    │   ├── router.py
    │   ├── schemas.py
    │   ├── service.py
    │   └── repository.py
    ├── mocks/
    │   ├── router.py
    │   ├── schemas.py
    │   ├── service.py
    │   ├── repository.py
    │   └── selection.py
    └── progress/
        ├── router.py
        ├── schemas.py
        ├── service.py
        └── repository.py
```

The exact file layout can evolve, but the module responsibilities described above are the intended boundaries.

---

## 19. Final note

This document describes the implementation represented by the project source reviewed during its preparation. When changing business rules, update the relevant tests and this guide together. In particular, keep the question-selection policy, attempt uniqueness rule, mock lifecycle, score formula, and progress definitions consistent across code, tests, API documentation, and frontend behavior.
