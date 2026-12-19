# Python Standards

**Baseline: Python 3.11+** · Formatter and linter: Ruff · Type checker: mypy (strict on new packages)

Rules `PY-01` → `PY-18`. Cross-language rules live in [README.md](README.md);
config files to copy are in [tooling.md](tooling.md).

---

### PY-01 — Ruff owns formatting and import order

`ruff format` and `ruff check --fix` run in pre-commit and in CI. Line length is
88. Do not hand-align, hand-wrap, or re-sort imports — the tool's output is the
house style, including when you disagree with a particular break.

Disable a lint rule inline only with the code and a reason:
`# noqa: E501 — URL cannot be split`.

### PY-02 — Public functions are fully annotated

Every parameter and the return value of anything importable gets a type. Local
helpers inside a function body may go bare. An annotated signature is the only
documentation that is checked.

```python
# Avoid
def charge(customer, amount, currency="usd", retry=False):
    ...

# Prefer
def charge(
    customer: CustomerId,
    amount: Decimal,
    *,
    currency: str = "usd",
    retry: bool = False,
) -> ChargeResult:
    ...
```

### PY-03 — Use modern type syntax

`X | None` over `Optional[X]`, `list[str]` over `List[str]`, `dict[str, int]`
over `Dict[...]`. Reach for `typing.Protocol` instead of inheritance when you
only need a shape, and `TypedDict` for dicts that cross a boundary.

Add `from __future__ import annotations` to modules with forward references or
heavy import-time typing cost.

### PY-04 — Absolute imports, no wildcards

Import modules and symbols by absolute path from the package root. `from x
import *` is never allowed: it defeats static analysis and makes shadowing
invisible. Relative imports are acceptable only within a tightly-coupled
subpackage, and never beyond one level (`from .models import User`).

### PY-05 — Never use a mutable default argument

The default is evaluated once, at definition time, and then shared by every
call. This is the single most common Python bug in review.

```python
# Avoid
def add_tag(tags: list[str] = []) -> list[str]:
    tags.append("new")
    return tags

# Prefer
def add_tag(tags: list[str] | None = None) -> list[str]:
    tags = [] if tags is None else tags
    return [*tags, "new"]
```

### PY-06 — Structured data gets a class, not a dict

Anything with a known shape that travels between functions is a `dataclass`
(internal) or a Pydantic model (anything crossing a process boundary). Dicts are
for genuinely dynamic keys, not for saving the five lines a class costs.

```python
# Avoid
def render(user: dict) -> str:
    return f"{user['name']} <{user['email']}>"  # KeyError, someday

# Prefer
@dataclass(frozen=True, slots=True)
class User:
    name: str
    email: str

def render(user: User) -> str:
    return f"{user.name} <{user.email}>"
```

Default to `frozen=True` and `slots=True`; mutate by `dataclasses.replace`.

### PY-07 — f-strings everywhere except logging

f-strings for all interpolation. Logging is the exception: pass the format and
the arguments separately so the string is only built if the record is emitted,
and so log aggregators can group by template.

```python
# Avoid
logger.info(f"charged {amount} to {customer_id}")

# Prefer
logger.info("charged %s to %s", amount, customer_id)
```

### PY-08 — Catch the narrowest exception, and chain the cause

No bare `except:` (it swallows `KeyboardInterrupt` and `SystemExit`) and no
`except Exception` unless you are a top-level boundary that logs and re-raises.
When re-raising as a different type, use `raise ... from err` so the original
traceback survives.

```python
# Avoid
try:
    return json.loads(body)
except Exception:
    return None

# Prefer
try:
    return json.loads(body)
except json.JSONDecodeError as err:
    raise InvalidPayload(f"body is not valid JSON: {err}") from err
```

### PY-09 — Every package defines its own exception base

One base class per package (`class BillingError(Exception)`), with specific
subclasses beneath it. Callers can then catch everything from your package
without catching everything in the world, and you can add error types without
breaking their `except` clauses.

### PY-10 — Resources are acquired with `with`

Files, sockets, locks, database sessions, and temporary directories are managed
by context managers — never opened and closed by hand, and never left to the
garbage collector. Write your own with `contextlib.contextmanager` when a
resource has a paired setup and teardown.

```python
# Avoid
f = open(path)
data = f.read()
f.close()          # skipped on any exception above

# Prefer
with open(path, encoding="utf-8") as f:
    data = f.read()
```

Always pass `encoding=` explicitly; the platform default is not portable.

### PY-11 — `pathlib` for paths, never string concatenation

`Path` handles separators, suffixes, and parents correctly on every platform and
reads better than nested `os.path` calls.

```python
# Avoid
out = os.path.join(os.path.dirname(src), os.path.basename(src) + ".bak")

# Prefer
out = Path(src).with_suffix(".bak")
```

### PY-12 — Comprehensions stay flat; generators handle scale

One `for` and at most one `if` per comprehension. Beyond that, write the loop —
a nested comprehension is write-only code. Use a generator expression or
`yield` for anything that does not have to be in memory at once.

```python
# Avoid
rows = [c for r in grid for c in r if c.active and c.score > threshold]

# Prefer
def active_cells(grid: Iterable[Row]) -> Iterator[Cell]:
    for row in grid:
        for cell in row:
            if cell.active and cell.score > threshold:
                yield cell
```

### PY-13 — Boolean and optional parameters are keyword-only

Put `*` before any flag. `charge(customer, amount, True, False)` is unreadable
at the call site and silently wrong when the arguments are swapped;
`charge(customer, amount, retry=True, dry_run=False)` cannot be.

### PY-14 — `Any` and `type: ignore` need a justification

`Any` disables checking for everything it touches. Prefer `object` (forces a
narrow), a `Protocol`, or a `TypeVar`. When you genuinely need an escape hatch,
leave the reason:

```python
value: Any = untyped_lib.fetch()  # third-party lib ships no stubs
count = legacy.total()  # type: ignore[no-any-return]  # upstream returns Any
```

Bare `# type: ignore` without a bracketed code is rejected by CI.

### PY-15 — No work at import time

A module import must not read files, open connections, hit the network, or spawn
threads. Importing should be free and side-effect-free — otherwise tests,
tooling, and `--help` all pay for it. Entry points go behind the main guard.

```python
def main() -> int:
    ...

if __name__ == "__main__":
    raise SystemExit(main())
```

### PY-16 — Underscore means private; `__all__` means public

A leading underscore is a contract: callers outside the module must not touch
it, and you may change it freely. Declare `__all__` in any module that is part
of a package's public surface, and re-export deliberately in `__init__.py`
rather than letting imports leak.

### PY-17 — Docstrings on the public surface only

Every public module, class, and function gets a Google-style docstring stating
what it does, what it raises, and anything surprising about its arguments. Skip
the docstring that only repeats the signature — `"""Returns the name."""` on
`def name() -> str` is noise. Private helpers need a docstring only when the
logic is non-obvious.

```python
def charge(customer: CustomerId, amount: Decimal) -> ChargeResult:
    """Charge a customer's default payment method.

    Args:
        customer: Must have a verified payment method on file.
        amount: Positive, in the account's settlement currency.

    Raises:
        PaymentDeclined: The processor rejected the charge; not retryable.
        BillingUnavailable: Transient upstream failure; safe to retry.
    """
```

### PY-18 — pytest: fixtures, parametrize, no logic

Plain `assert`, function-style tests, fixtures for setup — no `unittest`
classes in new code. Table-driven cases use `@pytest.mark.parametrize` rather
than a loop inside one test, so each case reports separately.

```python
@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1.00", Decimal("1.00")), ("0", Decimal("0")), ("-3.5", Decimal("-3.5"))],
)
def test_parses_valid_amounts(raw: str, expected: Decimal) -> None:
    assert parse_amount(raw) == expected
```

No branching, no loops, and no try/except in a test body — a test with control
flow can pass without asserting anything. Mock at the boundary you own
(`requests`, the clock, the queue), never the function under test.
