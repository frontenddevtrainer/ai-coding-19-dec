# AGENTS.md

Instructions for AI coding agents (Claude Code, Codex, Cursor, Copilot, Gemini
CLI, and any others) working in this repository. Human contributors follow the
same rules — this file is the agent-facing summary, not a separate standard.

## The standards are mandatory

All code you write here follows [`standards/`](standards/):

| Document | Covers |
|---|---|
| [`standards/README.md`](standards/README.md) | Cross-language rules `U-01`–`U-08`, review checklist |
| [`standards/python.md`](standards/python.md) | Python rules `PY-01`–`PY-18` |
| [`standards/javascript.md`](standards/javascript.md) | JavaScript/TypeScript rules `JS-01`–`JS-18` |
| [`standards/tooling.md`](standards/tooling.md) | Lint, type-check, test, and CI configuration |

**Read the relevant standards document before writing code in that language.**
Do not infer the house style from surrounding code — if existing code conflicts
with a rule, the rule wins and the existing code is a cleanup candidate (do not
fix it in the same PR; see "Scope" below).

## What this means in practice

**Cite rule IDs.** When you explain a choice, reference the rule: "keyword-only
per `PY-13`", "narrowed in `catch` per `JS-09`". When you review code or
flag an issue, cite the ID the violation breaks. This keeps your reasoning
checkable instead of asserted.

**Do not argue with the formatter.** Ruff and Prettier own whitespace, quote
style, import order, and line breaks. Never hand-format, hand-align, or
re-sort imports. Run the formatter instead.

**Deviations need a comment, in the code.** Any of these rules may be broken
when the situation calls for it — but the reason goes on the line, not in the
chat transcript, which nobody reads six months later.

```python
value: Any = untyped_lib.fetch()  # PY-14 deviation: vendor ships no stubs
```

**Ask before inventing structure.** This repository has no application code
yet. Do not scaffold a framework, pick an ORM, choose a state manager, or add a
dependency without being asked — `U-08` applies to you more than to anyone,
because adding a package costs you nothing and costs the team an upgrade
obligation.

## The rules you are most likely to break

Agents violate these more often than humans do. Check them explicitly before
you report a task finished.

- **`PY-02` / `JS-01` — annotate everything public.** Not "most functions".
- **`PY-05` — no mutable default arguments.** Including `= {}` in a dataclass
  field.
- **`PY-08` / `U-03` — never `except Exception: pass`,** and never a
  `try/except` that returns `None` to make a test pass.
- **`JS-07` — no floating promises.** Every promise awaited, returned, or
  explicitly `void`-ed with a `.catch`.
- **`JS-11` / `PY-14` — no `any`, no `as`, no bare `# type: ignore`** added to
  silence a checker. Fix the type, or leave the reason.
- **`U-02` — no narrating comments.** Do not annotate every line. Comments
  explain why.
- **`U-06` — tests assert behaviour.** Never write a test that asserts what the
  implementation currently does in order to make a suite pass, and never weaken
  an assertion to get green.

## Verification

Run the gates before claiming work is done. A task is not complete because the
code looks right — it is complete when these pass:

```bash
# Python
ruff format --check . && ruff check . && mypy . && pytest

# JavaScript / TypeScript
npm run format && npm run lint && npm run typecheck && npm test
```

If a gate fails and you cannot fix it, **say so explicitly and show the
output.** Do not disable the rule, add an ignore, mark the test skipped, or
loosen a config to get a green result. A reported failure is useful; a silenced
one is a trap.

If the toolchain is not installed yet, say that rather than guessing — do not
report unverified code as verified.

## Scope

- Change what was asked for. Do not reformat, rename, or "while I was in there"
  adjacent code — unrelated churn makes the diff unreviewable.
- Unrelated violations you notice: list them in your summary, do not fix them
  inline.
- Deleting code is part of the job. Dead code, stale flags, and commented-out
  blocks go rather than get left behind.
- Never commit, push, or open a PR unless asked.
- Never write secrets, tokens, or real personal data into code, tests,
  fixtures, or logs (`U-04`, `U-07`) — including as a placeholder "example"
  value that looks real.

## Changing the standards

The standards are a living document, not scripture. If a rule is wrong,
unclear, or keeps needing a lecture, propose an edit to the relevant file in
`standards/` and say why. Do not quietly ignore it — a rule nobody follows is
worse than no rule.

## All comments should be in Hinglish.

## All documentations, comments, notes, markdown should follow ASD-STE100 standards.