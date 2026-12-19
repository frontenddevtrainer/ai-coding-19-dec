# TalentMatch — HR Resume Shortlisting for the NHS

**Plans & designs index** · Draft · 19 Dec 2026

Given a Job Description, TalentMatch searches the Trust's existing HRM / talent
pool and licensed external sources, then produces a **ranked shortlist with
evidence-backed reasoning**. A recruiter reviews it and makes every decision.

## Contents

| # | Document | What's in it |
|---|---|---|
| 01 | [Solution architecture](01-architecture.md) | Principles, C4 diagrams, data model, run sequence, API, security, UK hosting, open decisions |
| 02 | [Compliance & sourcing policy](02-compliance-and-sourcing.md) | DPIA / DTAC / DSPT, UK GDPR Art. 22, Equality Act, **why LinkedIn and job-site scraping is replaced by licensed connectors** |
| 03 | [Matching & ranking design](03-matching-and-ranking.md) | JD → person spec, hybrid retrieval, per-criterion assessment, scoring formula, bands, reasoning, eval targets |
| 04 | [Delivery roadmap](04-delivery-roadmap.md) | Phases (Discovery → Live), MVP scope, team, risk register, sponsor decisions |
| UI | [UI design spec](ui/ui-design-spec.md) | Principles, IA, screen-by-screen spec, visual tokens, accessibility, React notes |
| UI | [Clickable prototype](ui/prototype.html) | Open in a browser: dashboard, new-vacancy flow, live run, shortlist + evidence drawer, compare, reports, admin |

## At a glance

- **Stack (proposed):** React + TypeScript · Python / FastAPI · PostgreSQL +
  pgvector · queue workers · LLM via a UK-region endpoint · Azure UK South
  (AWS London as an alternative).
- **Key design choices:**
  1. The recruiter confirms the AI-drafted person spec before any ranking.
  2. Scores are built criterion by criterion, each with a CV quote.
     "Not evidenced" is never treated as "fails".
  3. Blind mode is on by default. The system never auto-declines anyone, and
     every decision needs a reason.
  4. External sources come only through licensed connectors with recorded
     lawful bases. No scraping.
- **Biggest risk to resolve first:** the brief's expectation of scraping
  LinkedIn and job sites (see [02 §3](02-compliance-and-sourcing.md#3-external-sourcing--what-is-and-isnt-allowed)).

## Next steps

1. Sponsor answers the decisions in [04 §5](04-delivery-roadmap.md#5-decisions-needed-from-the-sponsor).
2. Book a DPIA screening with the Trust DPO.
3. Test the prototype with 5+ recruiters in Discovery and Alpha.
