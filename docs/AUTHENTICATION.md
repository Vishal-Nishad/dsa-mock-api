# Authentication and Authorization

## DSA Mock Interview Platform

This document explains the authentication and authorization architecture of the DSA Mock Interview Platform.

It covers:

- User registration and login
- Password hashing and verification
- JWT-based authentication
- Access-token lifecycle
- Refresh-token lifecycle and rotation
- Refresh-token reuse detection
- Logout and token revocation
- Role-Based Access Control (RBAC)
- Permission management
- Protected API endpoints
- Database tables and relationships
- API request flows
- Automated testing
- Local development setup
- Production deployment and security recommendations
- Troubleshooting

The objective is to make the authentication system easy to understand, maintain, test, and deploy securely.

---

# 1. Introduction

Authentication and authorization are two fundamental security mechanisms used in backend applications.

Although they are closely related, they solve different problems.

### 1.1 Authentication

Authentication answers:

**Who are you?**

It verifies the identity of a user.

For example:

A user enters their email address and password to log in to the DSA Mock Interview Platform.

The backend:

1. Finds the user using their email address.
2. Retrieves the stored password hash.
3. Verifies the submitted password against the stored hash.
4. Checks whether the account is active.
5. Generates an access token.
6. Issues a refresh token.

After successful authentication, the user can access protected APIs.

### 1.2 Authorization

Authorization answers:

**What are you allowed to do?**

After identifying the user, the backend checks whether that user has permission to perform a particular operation.

For example:

- A normal user can view DSA questions.
- A normal user cannot create or delete questions.
- An administrator can create, update, and delete questions.

The backend checks the user's permissions before allowing an operation.

### 1.3 Authentication vs Authorization

| Authentication | Authorization |
|---|---|
| Verifies user identity | Verifies user permissions |
| Happens before authorization | Happens after authentication |
| Uses credentials and tokens | Uses roles and permissions |
| Answers who the user is | Answers what the user can do |
| Example: Login | Example: Create a question |

**Important:** A user being authenticated does not mean they are authorized to access every API.

---

# 2. Authentication Architecture

The application uses token-based authentication.

The authentication mechanism consists of:

1. Email and password authentication.
2. Password hashing using Argon2.
3. JWT access tokens.
4. Opaque refresh tokens.
5. Refresh-token storage using SHA-256 hashes.
6. Refresh-token rotation.
7. Refresh-token reuse detection.
8. Logout and token-family revocation.

### 2.1 Technology Stack

| Technology | Responsibility |
|---|---|
| FastAPI | Authentication API endpoints |
| SQLAlchemy | Database operations |
| PostgreSQL | Persistent user and token storage |
| pwdlib | Password hashing and verification |
| Argon2 | Password hashing algorithm |
| PyJWT | JWT access-token creation and validation |
| Python secrets | Cryptographically secure refresh-token generation |
| SHA-256 | Hashing refresh tokens before database storage |
| Pytest | Authentication and authorization testing |

### 2.2 High-level authentication flow

```text
                 CLIENT
                   |
                   |
             Register / Login
                   |
                   v
              FASTAPI API
                   |
                   v
           Authentication Service
                   |
          +--------+--------+
          |                 |
          v                 v
     Validate User     Verify Password
          |                 |
          +--------+--------+
                   |
                   v
           Generate Tokens
                   |
          +--------+--------+
          |                 |
          v                 v
     Access Token      Refresh Token
       (JWT)          (Opaque Token)
          |                 |
          |                 v
          |           SHA-256 Hash
          |                 |
          |                 v
          |             PostgreSQL
          |
          v
    Protected APIs
          |
          v
   Current User Validation
          |
          v
      Authorization
          |
          v
    Permission Check
          |
          v
       API Response
```

---

# 3. Database Design for Authentication

The authentication and authorization system uses the following tables:

1. auth_user
2. auth_group
3. auth_membership
4. auth_permission
5. auth_event
6. auth_refresh_token

These tables separate user identity, role assignments, permissions, security events, and refresh-token lifecycle management.

## 3.1 auth_user

This table stores registered users.

Important fields:

| Column | Purpose |
|---|---|
| id | Primary key |
| email | Unique user email |
| password_hash | Hashed password |
| first_name | User first name |
| last_name | User last name |
| is_active | Whether the account is active |
| created_at | Account creation timestamp |
| updated_at | Last update timestamp |

Important design decisions:

- Email addresses must be unique.
- Passwords must never be stored in plaintext.
- The password hash is never returned in API responses.
- Inactive users cannot authenticate.
- Public registration always creates a normal USER account.

## 3.2 auth_group

This table stores available roles.

Currently, the application uses two roles:

| Role | Description |
|---|---|
| USER | Normal application user |
| ADMIN | Administrator |

Example:

```text
auth_group

id    role
----------------
1     USER
2     ADMIN
```

Roles represent groups of permissions.

A role does not directly implement authorization. It is associated with permissions through the membership and permission tables.

## 3.3 auth_membership

This table connects users with roles.

It implements a many-to-many relationship between users and groups.

Why is a separate table useful?

A user may have more than one role.

For example:

```text
User 1 -> USER
User 1 -> ADMIN
User 2 -> USER
User 3 -> USER
```

Instead of adding multiple role columns to the user table, the application maintains role assignments separately.

Important fields:

| Column | Purpose |
|---|---|
| id | Primary key |
| user_id | Reference to auth_user |
| group_id | Reference to auth_group |
| created_at | Assignment timestamp |

A unique constraint on `(user_id, group_id)` prevents assigning the same role multiple times to the same user.

## 3.4 auth_permission

This table stores permissions associated with roles.

Each permission consists of:

- group_id
- resource
- action

For example:

```text
group_id = 1
resource = questions
action = read
```

This means that the group associated with ID 1 can read questions.

Another example:

```text
group_id = 2
resource = questions
action = delete
```

This means that the administrator group can delete questions.

The application uses resource-action permissions rather than hardcoding role checks throughout the API.

This makes the authorization system easier to extend.

## 3.5 auth_event

This table is intended for security-related event records.

Examples:

- Registration
- Login
- Logout
- Failed login
- Account deactivation

Important fields include:

| Column | Purpose |
|---|---|
| id | Primary key |
| user_id | Associated user, nullable |
| event | Event name |
| origin | Event source |
| ip_address | Client IP address |
| created_at | Event timestamp |

Security events are useful for:

- Investigating suspicious activity.
- Auditing authentication operations.
- Understanding account activity.
- Monitoring repeated login failures.

The table should be populated consistently by the authentication service before treating it as a reliable audit trail.

## 3.6 auth_refresh_token

This table maintains refresh-token lifecycle information.

Important fields:

| Column | Purpose |
|---|---|
| id | Primary key |
| user_id | Token owner |
| token_hash | SHA-256 hash of the refresh token |
| family_id | Identifies a refresh-token family |
| expires_at | Token expiration timestamp |
| revoked_at | Revocation timestamp |
| replaced_by_id | Reference to replacement token |
| created_at | Token creation timestamp |

### Why store a hash instead of the actual refresh token?

Refresh tokens are long-lived credentials.

If someone obtains database access, storing raw refresh tokens would allow them to impersonate users.

Instead, the application:

1. Generates a random refresh token.
2. Calculates its SHA-256 hash.
3. Stores only the hash in PostgreSQL.
4. Sends the original token to the client through an HttpOnly cookie.

When a refresh request arrives, the backend hashes the supplied token and looks for the corresponding database record.

The backend never needs to retrieve the original token from the database.

---

# 4. User Registration

Registration allows a new user to create an account.

### Endpoint

```http
POST /api/v1/auth/register
```

### Example request

```json
{
  "email": "user@example.com",
  "password": "StrongPassword123",
  "first_name": "Test",
  "last_name": "User"
}
```

### Registration flow

```text
Client
  |
  v
POST /auth/register
  |
  v
Validate Request
  |
  v
Normalize Email
  |
  v
Check Existing User
  |
  +---- User Exists ----> Return 409 Conflict
  |
  v
Find USER Group
  |
  v
Hash Password using Argon2
  |
  v
Create User
  |
  v
Assign USER Role
  |
  v
Commit Database Transaction
  |
  v
Return User Response
```

### Important implementation details

**1. Email normalization**

Emails should be normalized before storing them.

For example:

```python
email = data.email.strip().lower()
```

This prevents different casing from creating logically duplicate accounts.

**2. Password hashing**

The application uses Argon2 through pwdlib.

Conceptually:

```python
password_hash = hash_password(data.password)
```

The database stores the resulting hash, not the original password.

**3. Assigning a default role**

Every publicly registered account receives the USER role.

The client must never be allowed to submit an ADMIN role during registration.

**4. Database transaction**

Creating the user and assigning the USER membership should be treated as one transaction.

If either operation fails, the transaction should roll back.

This prevents a partially created account.

### Expected responses

| Scenario | HTTP status |
|---|---:|
| Registration successful | 201 |
| Email already exists | 409 |
| Invalid request data | 422 |
| Unexpected server error | 500 |

The API must never return the password or password hash.

---

# 5. Password Hashing with Argon2

Passwords should never be stored as plain text.

Consider this unsafe implementation:

```python
user.password = request.password
```

If the database is compromised, attackers immediately obtain users' passwords.

Instead, the application uses password hashing.

### What is Argon2?

Argon2 is a password-hashing algorithm designed to make password guessing expensive.

It is memory-hard, meaning it uses memory as part of its computation.

This makes large-scale password cracking more expensive.

The application uses pwdlib's recommended password-hashing configuration.

Conceptually:

```python
password_hash = hash_password(password)
```

During login:

```python
is_valid = verify_password(
    submitted_password,
    stored_password_hash
)
```

### Why not decrypt the password?

Password hashing is intentionally one-way.

The backend does not decrypt a stored password.

Instead, it verifies whether the submitted password matches the stored hash.

### Additional password security

Production recommendations:

- Enforce an appropriate minimum password length.
- Set a reasonable maximum password length.
- Never log passwords.
- Never return password hashes.
- Use HTTPS for all authentication requests.
- Consider compromised-password checks.
- Implement login rate limiting.
- Do not expose whether a particular email address exists through overly specific login errors.

---

# 6. User Login

Login verifies the user's credentials and issues tokens.

### Endpoint

```http
POST /api/v1/auth/login
```

### Request

```json
{
  "email": "user@example.com",
  "password": "StrongPassword123"
}
```

### Login flow

```text
Client
  |
  v
POST /auth/login
  |
  v
Validate Request
  |
  v
Normalize Email
  |
  v
Find User
  |
  +---- User Not Found ----> 401 Unauthorized
  |
  v
Verify Password Hash
  |
  +---- Invalid Password --> 401 Unauthorized
  |
  v
Check is_active
  |
  +---- Inactive ----------> 401 Unauthorized
  |
  v
Generate Access Token
  |
  v
Generate Refresh Token
  |
  v
Store Refresh Token Hash
  |
  v
Set HttpOnly Cookie
  |
  v
Return Access Token
```

### Important implementation details

1. The backend looks up the user using the normalized email.
2. The submitted password is verified against the stored Argon2 hash.
3. The account's active status is checked.
4. A short-lived JWT access token is generated.
5. A cryptographically random refresh token is generated.
6. Only the refresh-token hash is stored in PostgreSQL.
7. The raw refresh token is sent through an HttpOnly cookie.
8. The access token is returned in the JSON response.

### Login response

```json
{
  "access_token": "<access-token>",
  "token_type": "bearer"
}
```

The refresh token is not included in this JSON response.

It is stored in the browser cookie.

### Why use a generic login error?

Consider two possible responses:

```text
Email does not exist.
```

and:

```text
Incorrect password.
```

These responses can help attackers discover registered email addresses.

A safer approach is to use a generic response:

```json
{
  "detail": "Invalid email or password"
}
```

The application should also avoid creating significantly different response times for existing and nonexistent accounts.

---

# 7. JWT Access Tokens

JWT stands for JSON Web Token.

It is a compact, signed token that allows the backend to identify an authenticated user.

After successful login, the backend generates an access token.

The client sends this token with requests to protected APIs.

### 7.1 Why use JWT?

Without token-based authentication, an application might need to maintain a server-side session for every logged-in user.

JWT provides a signed representation of authentication claims.

The backend can verify the token signature and expiration before accepting a request.

### 7.2 JWT structure

A JWT has three parts:

```text
HEADER.PAYLOAD.SIGNATURE
```

**Header**

Contains token metadata, including the signing algorithm.

**Payload**

Contains claims such as:

- sub: User ID
- type: Token type
- iat: Issued-at timestamp
- exp: Expiration timestamp

**Signature**

Protects the token against unauthorized modification.

### 7.3 Example payload

Conceptually, the access-token payload looks like:

```json
{
  "sub": "123",
  "type": "access",
  "iat": 1795860000,
  "exp": 1795860900
}
```

The user ID is stored as a string in the `sub` claim.

The token should contain only the information required for authentication.

Do not store passwords, password hashes, or sensitive personal data inside JWT payloads.

JWT payloads are encoded, not encrypted.

Anyone who obtains a JWT can generally decode its payload.

### 7.4 JWT signing

The application uses HS256.

HS256 uses a shared secret key to sign and verify JWTs.

Conceptually:

```python
jwt.encode(
    payload,
    settings.JWT_SECRET_KEY,
    algorithm=settings.JWT_ALGORITHM,
)
```

When validating a token, the backend verifies its signature and expiration.

Never accept an algorithm supplied by an untrusted token without enforcing the configured algorithm.

### 7.5 Access-token expiration

The configured access-token lifetime is 15 minutes.

Short-lived access tokens reduce the period during which a stolen token can be used.

Once an access token expires, the client needs to obtain another access token through the refresh endpoint.

### 7.6 Where should the access token be sent?

Protected API requests use the Authorization header:

```http
Authorization: Bearer <access-token>
```

Example:

```http
GET /api/v1/auth/me
Authorization: Bearer eyJ...
```

The backend extracts the bearer token and validates it.

---

# 8. Access Token vs Refresh Token

The application uses two different types of tokens.

| Feature | Access Token | Refresh Token |
|---|---|---|
| Format | JWT | Opaque random string |
| Purpose | Access protected APIs | Obtain a new access token |
| Lifetime | 15 minutes | 6 hours from sign-in (rotation keeps the end time) |
| Storage | Client-side application token handling | HttpOnly cookie |
| Database storage | Not required for ordinary validation | SHA-256 hash stored |
| Rotation | New token issued during refresh | Rotated on every successful refresh |
| Revocation | Normally expires naturally | Explicitly revocable |

### Why use two tokens?

Imagine a user logs in and receives one token that is valid for 30 days.

If that token is stolen, the attacker may be able to use it for 30 days.

Instead, the application separates the responsibilities:

- Access token: Short-lived token for API access.
- Refresh token: Longer-lived credential used only to obtain a new access token.

This reduces the exposure period of the access token.

### Important distinction

The refresh token should not be accepted as a bearer token by ordinary protected APIs.

It is only used by the refresh endpoint.

---

# 9. Refresh Token Generation

Refresh tokens are opaque random strings.

Unlike JWTs, they do not contain user information or claims.

The backend generates them using a cryptographically secure random generator.

Conceptually:

```python
raw_token = secrets.token_urlsafe(48)
```

The backend calculates the token hash:

```python
token_hash = hashlib.sha256(
    raw_token.encode("utf-8")
).hexdigest()
```

Only the hash is stored in the database.

The original token is sent to the client through a cookie.

### Why use an opaque token?

The backend does not need to expose user IDs, expiration claims, or other metadata inside the refresh token.

Its validity is determined by the database record.

This makes explicit revocation and token rotation straightforward.

---

# 10. Refresh Token Lifecycle

A refresh token is not permanent.

The application maintains its lifecycle using the auth_refresh_token table.

A token can be:

- Active
- Expired
- Revoked
- Replaced by another token

### 10.1 Token family

Every refresh-token chain has a family ID.

For example:

```text
Login
  |
  v
Refresh Token A
  |
  v
Refresh Token B
  |
  v
Refresh Token C
  |
  v
Refresh Token D
```

All these tokens belong to the same token family.

The family ID helps the backend identify every token created through the same login session.

### 10.2 Why is a token family required?

Suppose someone steals refresh token A.

The legitimate user refreshes it and receives token B.

Now token A has been revoked.

Later, the attacker attempts to use token A.

The backend detects that token A has already been revoked.

This indicates possible refresh-token theft or reuse.

The backend revokes all remaining active tokens in that family, including token B.

This is called refresh-token reuse detection.

---

# 11. Refresh Token Rotation

### Endpoint

```http
POST /api/v1/auth/refresh
```

The client sends the refresh token through its cookie.

The backend validates the token and replaces it with a new refresh token.

### Refresh flow

```text
Client
  |
  v
POST /auth/refresh
  |
  v
Read Refresh Cookie
  |
  v
Hash Refresh Token
  |
  v
Find Token Record
  |
  +---- Not Found ---------> 401
  |
  v
Check Revoked Status
  |
  +---- Already Revoked ---> Reuse Detection
  |                            |
  |                            v
  |                     Revoke Token Family
  |                            |
  |                            v
  |                           401
  |
  v
Check Expiration
  |
  +---- Expired -----------> 401
  |
  v
Check User Status
  |
  +---- Inactive ----------> 401
  |
  v
Revoke Old Token
  |
  v
Generate Replacement Token
  |
  v
Store New Token Hash
  |
  v
Commit Transaction
  |
  v
Set New Refresh Cookie
  |
  v
Return New Access Token
```

### Step-by-step explanation

1. The client calls the refresh endpoint.
2. The backend reads the refresh token from the HttpOnly cookie.
3. The backend calculates its SHA-256 hash.
4. The corresponding database record is retrieved.
5. The backend verifies that the token exists and has not expired.
6. The backend verifies that it has not already been revoked.
7. The associated user must still be active.
8. The existing token is revoked.
9. A new refresh token is generated using the same family ID.
10. The replacement token hash is saved.
11. The old record references its replacement using `replaced_by_id`.
12. The transaction is committed.
13. The new refresh token is sent through the cookie.
14. A new access token is returned in the JSON response.

### Why revoke the old token?

Without rotation, the same refresh token could be reused repeatedly until expiration.

Rotation ensures that every successful refresh invalidates the previously used token.

### Why use a database transaction?

Revoking the old token and creating its replacement must be atomic.

Suppose the old token is revoked, but creating the replacement fails.

The user could lose their active session.

A transaction ensures that both changes succeed together or both are rolled back.

For production PostgreSQL, token operations should use proper row locking and transaction handling to prevent concurrent refresh requests from creating inconsistent results.

---

# 12. Refresh Token Reuse Detection

Refresh-token reuse detection is an important security feature.

Consider this situation:

1. A user logs in.
2. The user receives refresh token A.
3. The user refreshes successfully and receives token B.
4. Token A is now revoked.
5. An attacker obtains the old token A.
6. The attacker tries to refresh using token A.

The backend detects that token A has already been revoked.

It then revokes the entire token family.

```text
Token Family: 123

Token A ------ REVOKED
   |
   v
Token B ------ REVOKED
   |
   v
Token C ------ REVOKED
```

The legitimate user must authenticate again.

### Why revoke the entire family?

Because the backend cannot reliably determine whether the original token owner or an attacker is presenting the old token.

Revoking the entire family prevents a potentially compromised session from continuing.

### Important production consideration

Concurrent refresh requests can cause false reuse detection.

For example:

- A frontend sends two refresh requests simultaneously.
- Both requests attempt to use token A.
- One request succeeds and replaces A with B.
- The second request sees A as revoked.

The second request may be interpreted as token theft.

To reduce this problem:

- Ensure the frontend uses a single-flight refresh mechanism.
- Allow only one refresh operation at a time per browser session.
- Use database row locking in PostgreSQL.
- Keep the rotation and revocation operations transactional.
- Test concurrent refresh requests before production deployment.

---

# 13. Logout

### Endpoint

```http
POST /api/v1/auth/logout
```

Logout invalidates the refresh-token family and clears the refresh cookie.

### Logout flow

```text
Client
  |
  v
POST /auth/logout
  |
  v
Read Refresh Cookie
  |
  v
Hash Refresh Token
  |
  v
Find Token Record
  |
  v
Find Token Family
  |
  v
Revoke Active Tokens in Family
  |
  v
Commit Transaction
  |
  v
Clear Refresh Cookie
  |
  v
Return Success Response
```

### Why revoke the token family instead of only one token?

A user may have multiple refresh tokens in the same token chain.

Revoking the family ensures that previously issued tokens cannot be reused.

### Does logout invalidate the access token immediately?

Not necessarily.

The current architecture uses short-lived JWT access tokens that are validated without checking a server-side revocation list.

Therefore:

- The refresh-token family is revoked.
- The browser cookie is cleared.
- Existing access tokens can remain valid until their expiration.

With a 15-minute access-token lifetime, this exposure is limited.

If immediate access-token revocation becomes a requirement, introduce a token-version mechanism, a server-side denylist, or another revocation strategy.

---

# 14. Role-Based Access Control (RBAC)

RBAC stands for Role-Based Access Control.

It is an authorization model in which users receive permissions through roles.

Instead of assigning every permission individually to every user, the application assigns users to groups and associates permissions with those groups.

### 14.1 RBAC relationship

```text
              USER
                |
                |
           auth_user
                |
                |
          auth_membership
                |
                |
            auth_group
                |
                |
          auth_permission
                |
                |
       RESOURCE + ACTION
```

### 14.2 Roles in this application

The application currently has two roles.

**USER**

A normal registered user.

**ADMIN**

An administrator responsible for managing application resources.

### 14.3 Permission format

Permissions use two components:

```text
resource:action
```

Examples:

```text
questions:read
questions:create
questions:update
questions:delete
topics:read
topics:create
```

This structure is easy to understand and extend.

For example, when an attempts endpoint is added, the application can define:

```text
attempts:create
attempts:read
```

### 14.4 Recommended permission matrix

The permission matrix below represents the intended application policy. Keep it synchronized with the actual entries in `seed_permissions.py`.

| Resource | Action | USER | ADMIN |
|---|---|---:|---:|
| questions | read | Yes | Yes |
| questions | create | No | Yes |
| questions | update | No | Yes |
| questions | delete | No | Yes |
| topics | read | Yes | Yes |
| topics | create | No | Yes |
| topics | update | No | Yes |
| topics | delete | No | Yes |
| users | read | No | Yes |
| mocks | create | Yes | Yes |
| mocks | read | Yes | Yes |
| attempts | create | Yes | Yes |
| attempts | read | Yes | Yes |
| progress | read | Yes | Yes |

Additional permissions can be introduced as new modules are implemented.

For example:

```text
collections:read
collections:update
```

### 14.5 Why use permissions instead of checking roles directly?

A role-based implementation might look like:

```python
if user.role == "ADMIN":
    allow_request()
```

This works for small applications, but it becomes difficult to maintain as the number of resources and operations grows.

With permissions, the API checks:

```text
Does this user have questions:create?
```

It does not need to know which role granted the permission.

This is more flexible.

For example, a future MODERATOR role could receive:

```text
questions:read
questions:update
```

without receiving:

```text
questions:delete
```

The authorization code would not need to be rewritten.

---

# 15. How require_permission() Works

The application uses a reusable FastAPI dependency called:

```python
require_permission(resource, action)
```

It protects endpoints based on resource-action permissions.

### Example

```python
@router.post("/")
def create_question(
    current_user: Annotated[
        AuthUser,
        Depends(require_permission("questions", "create"))
    ],
):
    return {"message": "Question creation authorized"}
```

### Internal flow

```text
Incoming API Request
        |
        v
Authorization Header
        |
        v
HTTPBearer
        |
        v
Extract Access Token
        |
        v
Decode and Validate JWT
        |
        v
Get User ID from sub
        |
        v
Fetch User from Database
        |
        v
Check User is Active
        |
        v
require_permission()
        |
        v
Query auth_membership
        |
        v
Join auth_group/auth_permission
        |
        v
Check Resource + Action
        |
        +---- Permission Found ----> Allow Request
        |
        +---- Permission Missing --> 403 Forbidden
```

### What happens internally?

Suppose the endpoint requires:

```python
require_permission("questions", "create")
```

The permission checker:

1. Gets the authenticated user.
2. Gets the user's assigned groups.
3. Finds permissions associated with those groups.
4. Searches for the required resource and action.
5. Returns the user if permission exists.
6. Raises HTTP 403 if permission does not exist.

### Why use FastAPI dependencies?

FastAPI dependencies provide reusable request-processing logic.

Without a dependency, every endpoint would need to repeat authentication and authorization code.

For example, this is undesirable:

```python
@router.post("/")
def create_question():
    # Validate token
    # Find user
    # Check active status
    # Check role
    # Check permission
    # Create question
    pass
```

Instead, the endpoint declares its security requirement:

```python
Depends(require_permission("questions", "create"))
```

This keeps endpoint logic clean and separates security concerns from business logic.

---

# 16. HTTP Status Codes

The application uses standard HTTP status codes.

| Status | Meaning | Example |
|---|---|---|
| 200 | OK | Successful login or read |
| 201 | Created | Successful registration |
| 401 | Unauthorized | Invalid or missing access token |
| 403 | Forbidden | User lacks permission |
| 409 | Conflict | Duplicate registration |
| 422 | Validation Error | Invalid request body |
| 500 | Internal Server Error | Unexpected server failure |

### Important difference between 401 and 403

**401 Unauthorized**

The request does not have valid authentication credentials.

Examples:

- No access token.
- Invalid JWT.
- Expired access token.
- Inactive user.

**403 Forbidden**

The user is authenticated, but does not have permission to perform the requested action.

Example:

A normal USER attempts to create a question.

The access token is valid, but the user does not have `questions:create`.

The backend returns:

```json
{
  "detail": "Not enough permissions"
}
```

---

# 17. API Endpoints

The authentication router is mounted under:

```text
/api/v1/auth
```

The current authentication endpoints are:

| Method | Endpoint | Purpose | Authentication |
|---|---|---|---|
| POST | /api/v1/auth/register | Register a user | No |
| POST | /api/v1/auth/login | Authenticate a user | No |
| GET | /api/v1/auth/me | Get current user | Yes |
| POST | /api/v1/auth/refresh | Rotate refresh token | Refresh cookie |
| POST | /api/v1/auth/logout | Revoke refresh-token family | Refresh cookie |

### 17.1 Register

```http
POST /api/v1/auth/register
```

Creates a new account and assigns the default USER role.

### 17.2 Login

```http
POST /api/v1/auth/login
```

Validates credentials and issues an access token and refresh cookie.

### 17.3 Current user

```http
GET /api/v1/auth/me
```

Returns information about the authenticated user.

Example:

```json
{
  "id": 1,
  "email": "user@example.com",
  "first_name": "Test",
  "last_name": "User",
  "is_active": true,
  "created_at": "2026-01-01T10:00:00Z",
  "roles": ["USER"],
  "permissions": ["attempts:create", "attempts:read", "questions:read", "..."]
}
```

The response must not contain `password_hash`.

`roles` and `permissions` (`"resource:action"`) let the frontend show admin features
only to admins. They are a display hint: every endpoint still checks its permission.

### 17.4 Refresh

```http
POST /api/v1/auth/refresh
```

Uses the refresh cookie to issue a new access token and rotate the refresh token.

### 17.5 Logout

```http
POST /api/v1/auth/logout
```

Revokes the associated refresh-token family and clears the cookie.

---

# 18. Local Development Setup

This section explains how another developer can configure and run the authentication system locally.

## 18.1 Prerequisites

Install:

- Python 3.12 or compatible supported version.
- uv.
- PostgreSQL.
- Git.

The project uses uv for Python dependency and virtual-environment management.

## 18.2 Clone the repository

```powershell
git clone <YOUR_BACKEND_REPOSITORY_URL>
cd tech-arena-api
```

## 18.3 Install dependencies

```powershell
uv sync --dev
```

This installs dependencies from the project's lock file, including development dependencies.

If the project does not yet define a development dependency group, use the installation command documented in `pyproject.toml`.

## 18.4 Create environment configuration

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Update `.env` with your local PostgreSQL credentials and application settings.

Example:

```env
DATABASE_URL=postgresql+psycopg://tech_arena_app:<LOCAL_PASSWORD>@localhost:5433/tech_arena

JWT_SECRET_KEY=<GENERATED_SECRET>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_HOURS=6

REFRESH_TOKEN_COOKIE_SECURE=false
```

The database URL must match the actual local PostgreSQL host, port, database, username, and password.

Never commit `.env`.

## 18.5 Generate a JWT secret

Use Python's secure random generator:

```powershell
uv run python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into:

```env
JWT_SECRET_KEY=<GENERATED_SECRET>
```

Do not use the example secret in production.

Do not share JWT secrets in screenshots, logs, source code, or public repositories.

## 18.6 Create the database

Create a PostgreSQL database and application user according to your local setup.

The application user should have the privileges required by the application.

For local development, make sure the database URL points to the correct PostgreSQL port.

## 18.7 Apply database migrations

Run:

```powershell
uv run alembic upgrade head
```

This applies all database migrations.

The authentication tables are created through Alembic, not by manually executing SQL in pgAdmin.

## 18.8 Seed roles and permissions

Run:

```powershell
uv run python -m dsa_mock_api.scripts.seed_permissions
```

The seed script creates the required roles and permission entries.

It should be safe to run more than once without creating duplicate permission records.

Make sure the permission matrix in this document matches the actual seed configuration.

## 18.9 Start the API

```powershell
uv run uvicorn dsa_mock_api.main:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## 18.10 Run the tests

```powershell
uv run pytest -v
```

The authentication and authorization test suite currently verifies 14 cases.

A successful run should show:

```text
14 passed
```

---

# 19. Automated Authentication and Authorization Testing

Automated tests help verify that security behavior does not break when the application changes.

The application uses Pytest and FastAPI TestClient.

The tests use an isolated in-memory SQLite database.

This prevents test data from affecting the developer's local PostgreSQL database.

## 19.1 Registration tests

Verify:

- New user registration succeeds.
- Duplicate email registration fails.
- Password hash is not exposed in the response.

## 19.2 Login tests

Verify:

- Valid credentials produce an access token.
- Invalid passwords are rejected.

## 19.3 Current-user tests

Verify:

- Requests without a token are rejected.
- Valid access tokens return the correct user.

## 19.4 Authorization tests

Verify:

- USER can read questions.
- USER cannot create questions.
- ADMIN can create questions.
- ADMIN can delete questions.

## 19.5 Refresh-token tests

Verify:

- A successful refresh rotates the token.
- Logout revokes the refresh-token family.
- Reuse of an old refresh token revokes the family.

## 19.6 Test coverage summary

| Test | Expected result |
|---|---|
| Register user | 201 |
| Duplicate registration | 409 |
| Login success | 200 |
| Invalid password | 401 |
| Missing access token | 401 |
| Valid `/auth/me` | 200 |
| USER creates question | 403 |
| USER reads questions | 200 |
| ADMIN creates question | 200 |
| ADMIN deletes question | 200 |
| Refresh token rotation | 200 |
| Logout revocation | 200 |
| Refresh-token reuse | 401 |
| Health check | 200 |

These tests establish a useful baseline. They do not replace integration tests against PostgreSQL or security testing under production-like conditions.

### Important testing limitation

SQLite is useful for fast isolated tests, but its locking and timezone behavior differ from PostgreSQL.

In particular, SQLite does not provide the same row-locking behavior as PostgreSQL's `SELECT ... FOR UPDATE`.

Before production, add integration tests against PostgreSQL for:

- Concurrent refresh requests.
- Token rotation transactions.
- Token-family revocation.
- Migration correctness.
- Database constraints.

---

# 20. Production Security Configuration

Local development and production should use different configurations.

A configuration that works on localhost is not automatically secure for deployment.

## 20.1 Environment variables

Production secrets and configuration must be supplied through the deployment environment or a secrets manager.

Do not store production secrets in Git.

Examples:

```env
DATABASE_URL=<PRODUCTION_DATABASE_URL>

JWT_SECRET_KEY=<STRONG_UNIQUE_SECRET>
JWT_ALGORITHM=HS256

ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_HOURS=6

REFRESH_TOKEN_COOKIE_SECURE=true
```

The values above are configuration examples. Use the exact environment-variable names supported by the application's settings class.

## 20.2 JWT secret management

The JWT secret is one of the most important application secrets.

If an attacker obtains it, they may be able to create forged JWTs.

Production recommendations:

- Generate a cryptographically random secret.
- Use a unique secret for every environment.
- Never commit it.
- Never print it in application logs.
- Restrict access to it.
- Rotate it when compromise is suspected.
- Consider a managed secrets service.

Rotating an HS256 secret invalidates tokens signed using the old secret unless the application explicitly supports a controlled key-transition strategy.

## 20.3 HTTPS

Production authentication must run over HTTPS.

HTTPS protects credentials and tokens while they travel between the browser and backend.

Without HTTPS, attackers on an untrusted network may be able to intercept authentication traffic.

Use:

- TLS certificates.
- HTTPS at the reverse proxy or load balancer.
- HTTP-to-HTTPS redirection.
- Secure cookies.
- Correct proxy configuration.

Never send login credentials or refresh tokens over plain HTTP in production.

## 20.4 Refresh-token cookie configuration

The refresh token is stored in an HttpOnly cookie.

Recommended production configuration:

```python
response.set_cookie(
    key="refresh_token",
    value=refresh_token,
    httponly=True,
    secure=True,
    samesite="lax",
    path="/api/v1/auth",
    max_age=7 * 24 * 60 * 60,
)
```

### HttpOnly

Prevents JavaScript from directly reading the cookie.

This reduces the risk of refresh-token theft through JavaScript-based attacks.

### Secure

Ensures the browser sends the cookie only over HTTPS.

This must be enabled in production.

### SameSite

Controls when browsers attach cookies to cross-site requests.

`Lax` is a reasonable starting point when frontend and backend deployment arrangements support it.

If cross-site cookies are required, `SameSite=None` must be combined with `Secure=True`.

### Path

Restricts the cookie to the authentication endpoint path.

### Max-Age

Defines the cookie's lifetime.

The server must still validate the database token expiration independently.

## 20.5 CORS configuration

CORS controls which browser origins may access the API.

Suppose the frontend is hosted at:

```text
https://dsa-mock-web.example.com
```

The backend should allow that exact origin.

Do not use an unrestricted wildcard for a credentialed frontend.

Example:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://dsa-mock-web.example.com"
    ],
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-CSRF-Token",
    ],
)
```

Adjust this to your actual frontend origin and API requirements.

During local development, the frontend development origin can be added separately.

### Important

CORS is not authentication and is not a complete CSRF defense.

It controls browser cross-origin access; it does not prevent all forms of unauthorized requests.

## 20.6 CSRF protection

The refresh token is stored in a cookie.

Browsers automatically attach eligible cookies to requests.

This creates a Cross-Site Request Forgery (CSRF) consideration.

For production, protect cookie-authenticated state-changing endpoints, particularly:

- Refresh
- Logout

Use an appropriate CSRF strategy, such as:

- A CSRF token sent in a custom request header.
- Origin/Referer validation as an additional check.
- Suitable SameSite cookie configuration.
- Strict CORS configuration.

Do not rely on CORS alone to protect cookie-authenticated operations.

The frontend must be designed to send the required CSRF token or header.

## 20.7 Password security

Production recommendations:

- Use Argon2 with an appropriately configured cost.
- Enforce reasonable password length limits.
- Rate-limit login attempts.
- Avoid revealing whether an email exists.
- Do not log passwords.
- Use generic authentication failure messages.
- Monitor repeated failed login attempts.
- Consider account recovery and password-reset workflows.

## 20.8 Login rate limiting

Attackers may attempt thousands of password combinations.

Introduce rate limiting for:

```text
POST /api/v1/auth/login
POST /api/v1/auth/register
POST /api/v1/auth/refresh
```

Rate limits should consider:

- IP address.
- Account identifier.
- Repeated failures.
- Overall request volume.

Be careful with permanent account lockouts because attackers could use them to deny service to legitimate users.

A reverse proxy or distributed rate-limit store may be used when the application runs across multiple instances.

## 20.9 Database security

Production PostgreSQL must not be exposed unnecessarily.

Recommendations:

- Use a dedicated application database user.
- Grant only required database privileges.
- Restrict network access.
- Use encrypted database connections where supported.
- Keep database credentials outside source code.
- Enable backups.
- Monitor database health.
- Test restore procedures.

The application should not connect as the PostgreSQL superuser.

## 20.10 Logging and monitoring

Authentication events are security-sensitive.

Monitor:

- Successful logins.
- Failed login attempts.
- User registration.
- Logout.
- Refresh-token reuse detection.
- Account deactivation.
- Unexpected authorization failures.

Never log:

- Passwords.
- Raw access tokens.
- Raw refresh tokens.
- JWT signing secrets.
- Database passwords.

For example, log:

```text
User login failed.
Reason: Invalid credentials.
Timestamp: ...
Request ID: ...
```

Avoid logging the actual password or token.

---

# 21. Production Deployment Architecture

A simple production architecture for this project is:

```text
             USER BROWSER
                  |
                  |
                 HTTPS
                  |
                  v
           FRONTEND APPLICATION
                  |
                  |
                 HTTPS
                  |
                  v
          REVERSE PROXY / LOAD BALANCER
                  |
                  v
              FASTAPI API
                  |
          +-------+--------+
          |                |
          v                v
     AUTHENTICATION     BUSINESS LOGIC
          |                |
          v                v
       POSTGRESQL <---------+
          |
          v
       BACKUPS
```

The frontend and backend can be deployed separately.

The backend should be responsible for all security decisions.

The frontend must never be treated as the authority for user permissions.

## 21.1 Production environment

Use separate environments:

| Environment | Purpose |
|---|---|
| Local | Developer machine |
| Testing | Automated tests and CI |
| Staging | Production-like validation |
| Production | Actual users |

Each environment should have separate:

- Database credentials.
- JWT secrets.
- Frontend origins.
- Environment configuration.
- Deployment permissions.

Never use the production database for ordinary automated tests.

## 21.2 Deployment order

A safer deployment sequence is:

1. Back up the database.
2. Review the database migration.
3. Deploy backward-compatible database changes.
4. Deploy the backend application.
5. Run health checks.
6. Test registration and login.
7. Test token refresh.
8. Test protected API access.
9. Test logout.
10. Monitor application logs and error rates.

Avoid deploying breaking database changes and application code in an unsafe order.

For a breaking schema change, use an expand-and-contract migration strategy:

1. Add the new schema in a backward-compatible way.
2. Deploy code that supports both old and new structures.
3. Migrate existing data if necessary.
4. Remove the old schema only after dependent code is no longer using it.

## 21.3 Database migrations

Use Alembic for schema changes.

Local:

```powershell
uv run alembic upgrade head
```

Before production:

```powershell
uv run alembic current
uv run alembic heads
```

Review the migration files before applying them.

Always have a recovery plan.

A database backup is not useful unless it can be restored successfully.

## 21.4 Application startup

Use a production ASGI server configuration suitable for the hosting environment.

Do not use:

```powershell
uv run uvicorn dsa_mock_api.main:app --reload
```

as a production startup command.

The `--reload` option is for development.

Production should use a managed process, health checks, controlled worker count, and graceful shutdown.

The exact number of workers depends on available CPU and memory.

## 21.5 Health checks

The application already has a health endpoint.

Keep health checks lightweight.

A basic liveness check determines whether the application process is running.

A separate readiness check can verify whether required dependencies, such as PostgreSQL, are available.

Do not expose database credentials or internal infrastructure details through health endpoints.

---

# 22. Frontend Integration

The frontend will be maintained in a separate repository.

The frontend communicates with the FastAPI backend using HTTP APIs.

### Login flow

1. The user submits email and password.
2. The frontend calls the login endpoint.
3. The backend returns an access token.
4. The browser receives the refresh-token cookie.
5. The frontend keeps the access token in memory.
6. The frontend sends the access token in the Authorization header when calling protected APIs.

### Protected API request

```http
GET /api/v1/auth/me
Authorization: Bearer <access-token>
```

### When the access token expires

1. A protected request receives HTTP 401.
2. The frontend checks whether the failure is due to an expired access token.
3. It calls the refresh endpoint using the browser's refresh cookie.
4. The browser sends the eligible cookie automatically.
5. The backend rotates the refresh token.
6. The backend returns a new access token.
7. The frontend retries the original request once.

### When refresh fails

If refresh fails because the token is invalid, expired, revoked, or reused:

1. The frontend clears its in-memory access token.
2. The user is redirected to the login page.
3. The user authenticates again.

### Important frontend considerations

- Use an HTTP client configured to send credentials for cookie-based refresh requests.
- Do not store refresh tokens in localStorage.
- Prefer keeping access tokens in memory.
- Prevent multiple simultaneous refresh requests.
- Retry a failed protected request only once.
- Avoid infinite refresh loops.
- Implement the CSRF mechanism required by the backend.
- Use the correct frontend origin in production CORS configuration.

If frontend and backend are deployed on different sites, cookie and browser privacy policies must be tested in the actual deployment environment.

---

# 23. Common Problems and Troubleshooting

## 23.1 401 Unauthorized

Possible reasons:

- Access token is missing.
- Access token is invalid.
- Access token has expired.
- User account is inactive.
- JWT secret differs between token generation and validation.

What to check:

- Authorization header.
- JWT secret configuration.
- JWT expiration.
- User active status.

## 23.2 403 Forbidden

Possible reasons:

- User is authenticated but does not have the required permission.
- User has not been assigned the expected group.
- The permission record is missing.
- The resource or action string does not match.

What to check:

```sql
SELECT * FROM auth_group;
SELECT * FROM auth_membership;
SELECT * FROM auth_permission;
```

Check that the user has the required group and that the group has the required permission.

## 23.3 Refresh token not received

Possible reasons:

- Browser did not accept the cookie.
- Incorrect cookie path.
- Incorrect Secure setting for the environment.
- SameSite configuration does not match deployment.
- Frontend request did not include credentials.
- CORS credentials are not configured.

Check browser developer tools and the `Set-Cookie` response header.

Do not print the raw cookie value into logs.

## 23.4 Refresh token invalid

Possible reasons:

- Token expired.
- Token was revoked.
- Token was already rotated.
- Token does not exist in the database.
- Token family was revoked.

The user should log in again.

## 23.5 Database migration failure

Check:

```powershell
uv run alembic current
uv run alembic heads
```

Inspect the migration and database state before retrying.

Do not blindly delete migration files or manually change the Alembic version table.

## 23.6 Tests pass on SQLite but production fails

Possible reasons:

- PostgreSQL-specific locking behavior.
- Differences in timezone handling.
- Different database constraints.
- Transaction isolation differences.
- Migration inconsistencies.

Run integration tests against PostgreSQL before deploying.

---

# 24. Important Security Design Decisions

The following table summarizes why the application uses these mechanisms.

| Design decision | Reason |
|---|---|
| Argon2 password hashing | Protects stored passwords |
| JWT access token | Stateless authentication for protected APIs |
| Short access-token lifetime | Limits exposure of stolen access tokens |
| Opaque refresh token | Separates long-lived session credentials from JWTs |
| SHA-256 refresh-token hash | Prevents raw refresh-token storage |
| HttpOnly cookie | Reduces JavaScript access to refresh tokens |
| Refresh-token rotation | Prevents continued use of old refresh tokens |
| Token-family revocation | Handles refresh-token reuse |
| Separate role and permission tables | Flexible RBAC |
| FastAPI dependencies | Reusable authentication and authorization |
| Database transactions | Prevents partially applied token changes |
| Alembic | Version-controlled database schema changes |
| Pytest | Automated security behavior verification |

---

# 25. Production Readiness Checklist

The following is a checklist for moving authentication from local development to production.

## Configuration

- [ ] Production environment variables are configured.
- [ ] Production JWT secret is generated securely.
- [ ] Production database credentials are separate from local credentials.
- [ ] `.env` is excluded from Git.
- [ ] Secrets are managed through deployment secrets or a secret manager.
- [ ] Debug mode and development reload are disabled.

## Authentication

- [ ] Passwords are hashed using Argon2.
- [ ] Password hashes are never returned.
- [ ] Login uses generic authentication errors.
- [ ] Inactive accounts cannot log in.
- [ ] Access tokens have short expiration.
- [ ] JWT signature and expiration are validated.
- [ ] JWT signing algorithm is explicitly restricted.

## Refresh tokens

- [ ] Refresh tokens are generated securely.
- [ ] Only refresh-token hashes are stored.
- [ ] Refresh tokens are stored in HttpOnly cookies.
- [ ] Secure cookies are enabled in production.
- [ ] Refresh-token rotation is implemented.
- [ ] Old refresh tokens are revoked.
- [ ] Token reuse detection is tested.
- [ ] Token-family revocation is tested.
- [ ] Concurrent refresh requests are handled safely.
- [ ] Cookie clearing uses matching cookie attributes.

## Authorization

- [ ] Public registration assigns only USER.
- [ ] ADMIN assignment is controlled.
- [ ] Every protected endpoint has appropriate authorization.
- [ ] Permissions are checked on the backend.
- [ ] Missing permissions return 403.
- [ ] Invalid authentication returns 401.
- [ ] Object ownership is checked separately from general permissions.

## Browser security

- [ ] HTTPS is enabled.
- [ ] CORS allows only trusted origins.
- [ ] Credentialed requests are configured correctly.
- [ ] CSRF protection is implemented for cookie-authenticated operations.
- [ ] Frontend token refresh is single-flight.
- [ ] Refresh tokens are not stored in localStorage.

## Database and operations

- [ ] PostgreSQL application user has restricted privileges.
- [ ] Database network access is restricted.
- [ ] Alembic migrations are reviewed.
- [ ] Database backups are configured.
- [ ] Restore procedures are tested.
- [ ] Security events are logged without secrets.
- [ ] Application health checks are configured.
- [ ] Production integration tests are passing.

---

# 26. Interview Questions and Answers

This section explains the authentication architecture in simple language that can be used during backend interviews.

### Q1. What is the difference between authentication and authorization?

Authentication verifies who the user is.

Authorization determines what the authenticated user is allowed to do.

For example, login is authentication, while checking whether a user can delete a question is authorization.

### Q2. Why did you use JWT?

I used JWT for access-token authentication.

After login, the backend issues a signed access token. The client sends it in the Authorization header for protected requests.

The backend validates the signature and expiration to identify the authenticated user.

### Q3. What happens when a user logs in?

The backend finds the user using their email, verifies the submitted password against the stored Argon2 hash, checks whether the account is active, and issues an access token and refresh token.

The refresh token is stored as a hash in PostgreSQL and delivered through an HttpOnly cookie.

### Q4. Why do you hash passwords?

Passwords must never be stored in plaintext.

Argon2 is a password-hashing algorithm designed to make password guessing computationally and memory expensive.

During login, we verify the submitted password against the stored hash.

### Q5. Why did you use Argon2 instead of normal SHA-256 for passwords?

SHA-256 is a general-purpose cryptographic hash and is very fast.

Password hashing needs to make guessing expensive.

Argon2 is designed for password hashing and is memory-hard, making large-scale password cracking more expensive.

We use SHA-256 for refresh-token lookup, not for password storage.

### Q6. What is the difference between an access token and a refresh token?

An access token is a short-lived credential used to access protected APIs.

A refresh token is a longer-lived credential used to obtain a new access token.

In this project, access tokens are JWTs, while refresh tokens are opaque random strings stored as hashes in the database.

### Q7. Why did you implement refresh-token rotation?

Without rotation, a stolen refresh token could be reused until it expires.

With rotation, every successful refresh invalidates the old token and issues a replacement.

This limits the usefulness of previously stolen tokens.

### Q8. What happens if an old refresh token is reused?

The backend detects that the token was already revoked.

It treats this as potential token compromise and revokes all active tokens belonging to that token family.

The user must log in again.

### Q9. Why store refresh-token hashes in the database?

If an attacker obtains the database, they should not immediately receive usable refresh tokens.

We store only SHA-256 hashes and compare the hash of the presented token against the stored value.

### Q10. Why use HttpOnly cookies?

HttpOnly cookies cannot be directly accessed through JavaScript.

This reduces the risk of refresh-token theft through JavaScript-based attacks.

They still require HTTPS, suitable SameSite settings, and CSRF protection.

### Q11. What is RBAC?

RBAC stands for Role-Based Access Control.

Users receive permissions through assigned roles.

For example, a USER can read questions, while an ADMIN can create, update, and delete questions.

### Q12. Why did you create a separate permission table?

I wanted authorization to be based on resource-action permissions rather than hardcoded role checks.

For example, `questions:create` represents permission to create questions.

This makes it easier to add roles and permissions without rewriting every endpoint.

### Q13. Why use a membership table?

The membership table implements a many-to-many relationship between users and roles.

A user can have multiple roles, and a role can belong to multiple users.

It also keeps the user table independent from role configuration.

### Q14. How does require_permission() work?

It is a reusable FastAPI dependency.

It gets the authenticated user, finds the user's groups, checks their permissions for a particular resource and action, and allows or rejects the request.

### Q15. What is the difference between HTTP 401 and HTTP 403?

401 means the request does not have valid authentication credentials.

403 means the user is authenticated but does not have permission to perform the requested operation.

### Q16. Does JWT provide encryption?

No. A typical signed JWT provides integrity and authenticity, not confidentiality.

Its payload can be decoded.

Sensitive information should not be placed inside it.

### Q17. Does logout immediately invalidate a JWT access token?

Not in the current implementation.

Logout revokes the refresh-token family.

An already-issued access token remains valid until it expires because the backend does not currently maintain an access-token revocation list.

### Q18. How do you test authentication and authorization?

I use Pytest and FastAPI TestClient.

The tests cover registration, duplicate registration, login, invalid credentials, current-user retrieval, USER and ADMIN permissions, refresh-token rotation, logout, and refresh-token reuse detection.

### Q19. How do you protect admin APIs?

I use the same authentication dependency and a permission-specific authorization dependency.

For example:

```python
Depends(require_permission("questions", "delete"))
```

This ensures that the backend checks the required permission before executing the endpoint.

### Q20. What would you improve before deploying authentication to production?

I would add rate limiting, CSRF protection for cookie-authenticated endpoints, PostgreSQL integration tests, concurrent refresh testing, secure secret management, HTTPS, strict CORS configuration, security-event monitoring, and tested database recovery procedures.

---

# 27. Future Improvements

The current authentication system provides the core functionality required by the application.

The following features can be added as the application evolves:

1. Password reset using time-limited tokens.
2. Email verification.
3. Account recovery.
4. Login rate limiting.
5. Security-event auditing.
6. Session management and device tracking.
7. Admin account-management APIs.
8. Immediate access-token revocation if required.
9. Multi-factor authentication.
10. Automated detection of suspicious login activity.

These features should be implemented based on actual application requirements rather than introducing unnecessary complexity early.

---

# 28. Final Summary

The DSA Mock Interview Platform uses a token-based authentication system with Role-Based Access Control.

The authentication system verifies user identity through email and password.

Passwords are hashed using Argon2.

After successful login, the backend issues:

- A short-lived JWT access token.
- A longer-lived opaque refresh token.

The refresh token is stored as a SHA-256 hash in PostgreSQL and delivered through an HttpOnly cookie.

The application supports refresh-token rotation, token-family revocation, and reuse detection.

For authorization, the application uses a permission-based RBAC design.

Users are assigned roles through `auth_membership`, and roles receive resource-action permissions through `auth_permission`.

FastAPI dependencies provide reusable authentication and authorization checks.

The implementation is covered by automated Pytest tests for registration, login, current-user retrieval, role-based access, refresh-token rotation, logout, and token reuse detection.

**Current test result: 14 passed.**

The next production-hardening steps are PostgreSQL integration testing, concurrent refresh protection, CSRF protection, rate limiting, secure deployment configuration, and operational monitoring.

The objective is to keep authentication secure, authorization centralized, and the overall implementation simple enough to maintain as the application grows.