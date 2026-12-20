---
name: testing
description: Write, fix, or run tests for this repo per PY-18 (pytest)/JS tooling.md (vitest), and run the AGENTS.md verification gates. Use when the user asks to "add tests", "run the tests", "make sure this passes", or before reporting any implementation task as finished.
---

# Testing and verification gates

This repo's test bar is `standards/README.md` `U-06` (behaviour, not
implementation) and `standards/python.md` `PY-18` (pytest style) for Python,
with the JS/TS equivalent in `standards/javascript.md` and
`standards/tooling.md` once that code exists. "Done" means the gates in
`AGENTS.md` passed — not that the code looks right.

## When to use this

- The user asks to add or fix tests for specific behaviour.
- The user asks to run the test suite, or asks "does this pass?".
- Any time you are about to report a non-trivial code change as finished —
  run the gates first, even if the user did not explicitly ask.

## Procedure

1. **Identify what changed** and what behaviour needs covering — the new
   code path, the bug just fixed, or the gap named.
2. **Delegate test writing to the `test-engineer` subagent**
   (`.claude/agents/test-engineer.md`) when the work is substantial enough
   that you do not want its file reads and trial runs filling the main
   conversation. For a small, single-file addition, write the test directly
   yourself using the same rules the subagent follows (below) — delegation
   is for scale, not a requirement for every test.
3. **Run the gates** from `backend/` with `uv run` (this repo pins its
   Python toolchain with `uv`):
   ```bash
   cd backend
   uv run ruff format --check .
   uv run ruff check .
   uv run mypy .
   uv run pytest
   ```
   For JS/TS, once present: `npm run format && npm run lint && npm run
   typecheck && npm test`.
4. **Report honestly.** A failing gate you cannot fix in scope is reported
   with its output, not hidden. Never add `# noqa`, `# type: ignore`
   (without a justified error code per `PY-14`), `skip`/`xfail`, or loosen
   `pyproject.toml`/CI config to force a pass. If the toolchain is not
   installed, say that — do not claim untested code is verified.

## House test rules (cite these, do not restate them as prose)

- `U-06` — assert behaviour; name the test for the case, not the function.
  Every bug fix ships with the regression test that would have caught it.
- `PY-18` — plain `assert`, fixtures for setup, `@pytest.mark.parametrize`
  for tables of cases, no `unittest` classes. No loops, branching, or
  `try`/`except` inside a test body. Mock only the boundary you own
  (`requests`, the clock, the queue) — never the function under test.
- `REPO-HI` — any comment inside a test, if one is genuinely needed, is
  written in Hinglish.
- `REPO-STE` — the report you give the user about test results follows
  ASD-STE100: short sentences, one fact each, plain approved words.

## Scope

Add or fix only the tests the task calls for. Do not refactor the code under
test to make it "more testable" unless that is the task. Delete a test that
no longer tests anything real rather than leaving it skipped or commented
out.
