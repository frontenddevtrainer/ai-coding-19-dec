# Backend

Python 3.13 (pinned in `.python-version`), FastAPI, Pydantic v2. Use `uv` to manage the environment.

```bash
uv sync --locked          # install from the lockfile
uv run pytest             # tests
uv run ruff format --check . && uv run ruff check . && uv run mypy .
```

## Entry points

| Command | Function |
|---|---|
| `uvicorn talentmatch.api.app:build_app --factory` | The API. It listens on port 8000. The health check is `GET /api/health`. |
| `python -m talentmatch.workers` | The worker. It does not process jobs yet. It starts, logs and waits for a stop signal. The queue consumers come with a later story. |
| `python -m talentmatch.migrate` | The migration job. It has no migrations yet. The schema story adds them. |

All three entry points read the platform configuration first. The API also reads the sign-in configuration. They stop with an error if a value is wrong.

## Configuration

The application reads the configuration one time, at startup (`U-04`). Non-secret values come from environment variables. Secrets come from Key Vault.

The configuration has two parts. This gives each process the least access it needs.

- **Platform settings** (`load_config`): database, Key Vault, Service Bus, storage and log level. The API, the worker and the migration job read them.
- **Sign-in settings** (`load_auth_settings`): tenant, audience and the four role groups. Only the API reads them. The worker and the migration job do not need these variables.

### Platform settings

| Variable | Required | Function |
|---|---|---|
| `TALENTMATCH_KEY_VAULT_URL` | Yes | URL of the Key Vault. |
| `TALENTMATCH_DATABASE_HOST` | Yes | PostgreSQL host name. |
| `TALENTMATCH_DATABASE_PORT` | No (5432) | PostgreSQL port. |
| `TALENTMATCH_DATABASE_NAME` | Yes | Database name. |
| `TALENTMATCH_DATABASE_USER` | Yes | Database user. |
| `TALENTMATCH_SERVICE_BUS_NAMESPACE` | Yes | Service Bus namespace name. |
| `TALENTMATCH_STORAGE_ACCOUNT_NAME` | Yes | Storage account name. |
| `TALENTMATCH_LOG_LEVEL` | No (`INFO`) | `DEBUG`, `INFO`, `WARNING` or `ERROR`. |

### Sign-in settings (API only)

| Variable | Required | Function |
|---|---|---|
| `TALENTMATCH_ENTRA_TENANT_ID` | Yes | GUID of the Entra ID tenant. The API accepts tokens from this tenant only. |
| `TALENTMATCH_ENTRA_API_AUDIENCE` | Yes | Client ID (GUID) of the API app registration. v2.0 access tokens have this value in the `aud` claim. Do not use the `api://` URI here. A value that is not a GUID stops startup. |
| `TALENTMATCH_ENTRA_GROUP_RECRUITER` | Yes | Group object ID (GUID) of the recruiter role. Each role needs a different ID. |
| `TALENTMATCH_ENTRA_GROUP_HIRING_MANAGER` | Yes | Group object ID (GUID) of the hiring manager role. Each role needs a different ID. |
| `TALENTMATCH_ENTRA_GROUP_HR_ADMIN` | Yes | Group object ID (GUID) of the HR admin role. Each role needs a different ID. |
| `TALENTMATCH_ENTRA_GROUP_IG_AUDITOR` | Yes | Group object ID (GUID) of the IG auditor role. Each role needs a different ID. |

Startup checks the format of each value only. A wrong GUID that has the right format starts the API. Then each request gets 401, or the user has no roles.

### Key Vault secrets

| Key Vault secret | Function |
|---|---|
| `database-password` | Password of the database user. |

The application reads Key Vault with `DefaultAzureCredential`. In Azure, it uses the managed identity. On a developer computer, run `az login` first.

Do not put a secret in an environment variable or in a file. Do not commit a `.env` file.

## Sign-in

The API validates the Entra ID access token of each request. Only `GET /api/health` is open. All other paths need the header `Authorization: Bearer <token>`. This includes paths that do not exist.

The API checks these items: the signature (keys from the tenant JWKS endpoint), `exp`, `nbf`, the issuer, the audience and the scope. The `scp` claim must have the value `access_as_user`. A token without it is rejected. An app-only token has no `scp` claim. The token must have the claims `exp`, `nbf`, `iss`, `aud` and `oid`. The API accepts v2.0 tokens signed with RS256 only. The clock tolerance is 30 seconds.

- A rejected request gets status 401, the header `WWW-Authenticate: Bearer` and the body `{"detail": "Not authenticated."}`. The body is the same for every cause. This includes a missing scope.
- If the API cannot get or read the signing keys, the status is 503 and the body is `{"detail": "Service unavailable."}`. The body is the same for every cause. A token with an unknown `kid` is a bad token. It gets 401.
- The API reads the signing keys with a timeout of 3 seconds. It keeps the key set for 5 minutes. The health route is `async`, so a slow key endpoint does not block it.
- The middleware closes each WebSocket connection. A future WebSocket route needs its own token check.
- The log has the event `auth_rejected` and a fixed `reason` code. The code never logs a token or a claim.
- `GET /api/me` returns `object_id`, `display_name` and `roles`. `display_name` is `null` if the token has no `name` claim. `roles` is a list of role names. It can be empty.
- A route reads the user with the dependency `CurrentUser` from `talentmatch.api.auth`.
- Tests use a local RSA key and a fake key source. They do not use the network. `create_app` needs a `TokenVerifier`.

## Roles

The API reads the roles of a user from the `groups` claim of the access token. Each configured group ID gives one role. A user can have more than one role. Unknown group IDs have no effect.

| Role | Vacancies | Audit trail |
|---|---|---|
| `recruiter` | All | No |
| `hiring_manager` | Own only | No |
| `hr_admin` | All | Yes |
| `ig_auditor` | None | Yes |

- A user with no role is signed in but has no access. A route with a role check answers 403 and the body `{"detail": "Forbidden."}`. The body is the same for every cause.
- A vacancy that the user cannot see gets 404 and the body `{"detail": "Not found."}`. This is the same answer as for a vacancy that does not exist. A user without any vacancy right (for example `ig_auditor`) also gets 404.
- A user with more than one role gets the widest access of the roles.
- The API owns each check. The UI only shows the roles.
- Use `require_roles(*roles)` from `talentmatch.api.authz` to protect a route. Use `AuditReader` for the audit trail routes.
- For a vacancy, call `authorize_vacancy_view(user, owner_object_id=...)`. To filter a list, use `vacancy_visibility(user)` from `talentmatch.auth.roles`.
- The log has the event `access_denied` and a fixed `reason` code. It never logs a token or a group ID.
- Known limit: group overage. If the token has too many groups, Entra ID removes the `groups` list. The API does not call Microsoft Graph. The user has no roles. The log has the event `roles_unavailable` with the reason `group_overage`.

## Logs

The code writes one JSON object for each event to stdout (`U-07`). Container Apps sends stdout to Log Analytics.

```python
log_event(logger, logging.INFO, "run_started", run_id=run_id, candidate_count=200)
```

- The event name is a fixed word, for example `run_started`. Put the data in the keyword fields.
- Never put a CV, a name or contact details in a log. The formatter replaces known personal field names with `[redacted]`. This is a second safety net. It does not replace care.
- The formatter writes the exception type and the stack. It does not write the exception message, because the message can contain data.

## Correlation IDs

Each HTTP request gets a correlation ID. The middleware reads the `X-Correlation-ID` header, or makes a new ID if the header is missing or not safe. The response carries the same header. Each log event inside the request has the ID.

- At the start of a queue job, use `correlation_scope(id_from_the_message)`.
- For an outgoing call or a queue message, add `propagation_headers()`.
