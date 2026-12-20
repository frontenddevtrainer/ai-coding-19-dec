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

All three entry points read the configuration first. They stop with an error if it is wrong.

## Configuration

The application reads the configuration one time, at startup (`U-04`). Non-secret values come from environment variables. Secrets come from Key Vault.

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

| Key Vault secret | Function |
|---|---|
| `database-password` | Password of the database user. |

The application reads Key Vault with `DefaultAzureCredential`. In Azure, it uses the managed identity. On a developer computer, run `az login` first.

Do not put a secret in an environment variable or in a file. Do not commit a `.env` file.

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
