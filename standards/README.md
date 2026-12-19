# Engineering Coding Standards

**Version 1.0 — 19 Dec 2026**
Baseline: Python 3.11+ · ES2022+ / TypeScript 5+

The rules we hold each other to in code review. Each one is numbered so you can
cite it in a comment instead of re-arguing it — `PY-07` says more in a thread
than a paragraph of preference does.

| Document | Covers | Rules |
|---|---|---|
| This file | Cross-language rules, review checklist | `U-01` → `U-08` |
| [python.md](python.md) | Python | `PY-01` → `PY-18` |
| [javascript.md](javascript.md) | JavaScript / TypeScript | `JS-01` → `JS-18` |
| [tooling.md](tooling.md) | Config files to copy into a new repo | — |

---

## How to use this

**Formatters settle formatting.** Nothing here governs whitespace, quote style,
or line breaks — Ruff and Prettier own those, and their output is correct by
definition. Arguing with the formatter in review is out of bounds.

**These rules are defaults, not laws.** Any of them can be broken with a comment
in the code saying why. A deviation that is explained is fine; a deviation that
is silent gets a review comment.

**Cite, don't lecture.** Link a rule ID and move on. If a rule keeps needing a
lecture, the rule is wrong — open a PR against this document.

---

## Universal rules

Rules that survive the move between languages. When the Python and JavaScript
guidance disagree, these decide.

### U-01 — Name things for what they are, not what they hold

A name should survive a refactor of its own implementation. `user_list` breaks
when it becomes a set; `users` does not. Encode meaning, not type — the type
system or the reader's eyes handle the rest.

Booleans read as assertions (`is_active`, `hasAccess`). Functions that *do*
something are verbs; functions that *answer* something are questions.

### U-02 — Comments explain why; code explains what

If a comment restates the line below it, delete one of them. Reserve comments
for the non-obvious: a workaround and the bug it dodges, a constant someone
actually measured, an ordering that looks arbitrary but isn't.

```python
# Avoid
# increment the retry counter
retries += 1

# Prefer
# Upstream 503s come in bursts; 3 tries clears ~99% of them (INC-4412).
retries += 1
```

### U-03 — Fail loudly, and at the boundary

Validate input where it enters the system — the request handler, the CLI parser,
the queue consumer — and let everything inside trust its arguments. Swallowing
an error to keep running produces a system that is broken *and silent*, which is
worse than one that is broken and noisy.

Never catch an exception you cannot actually handle. Catching to log and re-raise
is handling; catching to `pass` is hiding.

### U-04 — No secrets, and no environment branching, in code

Credentials come from the environment or a secret store, never from a literal, a
default argument, or a committed `.env`. Configuration is read **once at
startup** into a typed object, not re-read from `os.environ` / `process.env`
scattered through the call stack.

Never write `if env == "production"` in application logic. Behavioural
differences belong in configuration values, not in branches that make staging a
different program than production.

### U-05 — Functions do one thing at one level of abstraction

A function that both decides and performs is two functions. Mixing altitudes —
business rules next to byte-level string slicing — is the most common reason a
function becomes untestable. Keep the body readable as a short paragraph; if you
need to scroll, split it.

### U-06 — Tests assert behaviour, not implementation

Test the contract a caller depends on. Tests that assert on private attributes,
or on how many times a mock was called, break on every refactor and protect
nothing.

Every bug fix lands with the test that would have caught it. Name tests for the
case, not the function: `test_expired_token_is_rejected`, not `test_validate_2`.

### U-07 — Log structured events, never user data

Logs are parsed by machines first. Emit key–value fields rather than
interpolated prose, keep one event per meaningful state change, and never log
tokens, passwords, full request bodies, or personal data. Attach a correlation
ID at the boundary and carry it through.

### U-08 — Dependencies are liabilities; pin them

Before adding a package, check whether twenty lines of our own code would do.
Every dependency is an upgrade obligation, an audit surface, and a build-time
cost.

Applications commit a lockfile and build from it. Libraries declare ranges and
never treat a lockfile as their source of truth. Both pin the language runtime
explicitly.

---

## Review checklist

Before you approve:

- [ ] **Behaviour is covered by a test** that fails without the change.
- [ ] **Errors have a path.** Every new failure mode is either handled or
      deliberately allowed to propagate — none are swallowed.
- [ ] **Boundaries validate.** New input from a user, a queue, or another
      service is checked where it arrives.
- [ ] **No secrets, no PII** in code, logs, fixtures, or test snapshots.
- [ ] **Names survive.** Nothing is called `data`, `info`, `temp`, `handle`, or
      `process` without a qualifier.
- [ ] **Types are honest.** No new `Any`, no new `as` cast, no new `# type:
      ignore` without a reason on the same line.
- [ ] **Concurrency is intentional.** Every promise is awaited or explicitly
      fire-and-forget; every lock and transaction has a defined scope.
- [ ] **Deletions happened.** Dead code, stale flags, and commented-out blocks
      are gone rather than left for later.
- [ ] **The diff is the change.** Unrelated reformatting is split into its own PR.
