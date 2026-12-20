---
name: code-review
description: Review a diff, branch, PR, or path in this repo against standards/ (U-01..U-08, PY-01..PY-18, JS-01..JS-18) and the house conventions in AGENTS.md. Use when the user asks to "review this", "check my diff", "review before I commit/PR", or names a standards rule ID.
---

# Code review (standards-governed)

This repo's review bar is the numbered rules in `standards/` plus two house
conventions in `AGENTS.md` — `REPO-HI` (comments in Hinglish) and
`REPO-STE` (docs/notes/markdown in ASD-STE100). This skill runs that review,
not a generic one.

## When to use this

- The user asks for a review of uncommitted changes, a branch, a PR, or a
  specific file/path in this repo.
- The user asks whether specific code follows a rule (e.g. "is this
  PY-05 safe?").
- Before reporting any non-trivial implementation task as finished — run
  this first, silently, as your own check, in addition to any explicit ask.

Do not use this for a generic/other-repo review — it assumes `standards/`
and `AGENTS.md` exist and govern the code.

## Procedure

1. **Determine the target.** No target named → uncommitted changes
   (`git status` / `git diff`). Otherwise a branch, commit range, PR number,
   or path, exactly as the user specified it. Do not widen the target.
2. **Delegate the actual review to the `code-reviewer` subagent**
   (`.claude/agents/code-reviewer.md`), passing it the target. That agent is
   read-only — it reports findings, it does not edit files. Running the
   review in a subagent keeps the (potentially long) diff and rule text out
   of the main conversation.
3. **Relay the findings** to the user: grouped by file, each with the rule
   ID cited, one line each in ASD-STE100 style. Keep unrelated violations in
   their own "noticed but out of scope" section — per `AGENTS.md` "Scope",
   these get listed, never fixed inline.
4. **Offer, do not assume, a fix pass.** If the user wants findings applied,
   fix them yourself in the main conversation (so the user sees the diff) —
   do not have the read-only `code-reviewer` subagent write code. Only fix
   what was flagged; do not use the opportunity to refactor further.
5. **If the gates have not been run** (`ruff format --check .`,
   `ruff check .`, `mypy .`, `pytest` — prefixed `uv run` from `backend/`;
   the `npm` equivalents for JS/TS once it exists), say so and offer to run
   them — a review is not a substitute for the gates, and the gates are not
   a substitute for a review.

## What this skill does not do

- It does not invent rules. A finding with no rule ID behind it (`U-xx`,
  `PY-xx`, `JS-xx`, `REPO-HI`, `REPO-STE`) is an opinion, not a finding —
  say so if you have one, but label it as taste, not a violation.
- It does not rewrite the standards. If a rule is clearly wrong for a given
  case, say that in the report and point at `AGENTS.md` → "Changing the
  standards" — propose an edit there, do not silently ignore the rule here.
