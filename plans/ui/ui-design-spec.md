# UI Design Specification

**Status:** Draft · 19 Dec 2026
**Prototype:** open [prototype.html](prototype.html) in a browser. It is a
clickable, self-contained mock with fictional data only.

---

## 1. Design principles

| Principle | In practice |
|---|---|
| **Evidence before numbers** | Every score sits next to the criteria it came from, one click from the CV quote behind it. |
| **The recruiter is in charge** | AI output is labelled "Recommendation". The decision buttons belong to the user, and a reason is always asked for. |
| **Familiar NHS patterns** | NHS.UK design system: colours, typography, tags, summary lists, warning callouts, focus styles. Recruiters who use NHS Jobs feel at home. |
| **One vacancy, one workspace** | Everything about a vacancy (spec, sources, shortlist, report) sits behind tabs on one page. No hunting. |
| **Plain English** | "Not evidenced in CV", not "0.0 score". "Check NMC register", not "knockout unmet". |
| **Accessible by default** | WCAG 2.2 AA, keyboard-first, colour never the only signal (bands also have text and icons). |

## 2. Users & key jobs

| User | Top jobs to be done |
|---|---|
| **Recruiter (primary)** | Turn a JD into a shortlist fast; trust and defend the ranking; move candidates forward |
| **Hiring manager** | See a short, clear list for *their* vacancy; compare finalists; give feedback |
| **HR / Recruitment lead** | See pipeline health, time-to-shortlist, source effectiveness across vacancies |
| **IG / EDI lead** | Check fairness reports, audit trail, connector policy |

## 3. Information architecture

```
TalentMatch
├── Dashboard ............ my vacancies, KPIs, items needing action
├── Vacancies
│   └── {Vacancy}
│       ├── Person spec .. JD → criteria (edit, weight, knockouts)
│       ├── Sources ...... which connectors, run progress
│       ├── Shortlist .... ranked list + candidate detail drawer
│       ├── Compare ...... 2–4 candidates side by side
│       └── Activity ..... decisions & audit for this vacancy
├── Reports .............. funnel, sources, time, fairness, override rate
└── Admin ................ connectors & policy, users/roles, retention
```

## 4. Screens (as in the prototype)

### 4.1 Dashboard
- KPI cards: active vacancies, candidates screened this month, median
  time-to-shortlist, decisions awaiting review.
- "Needs your attention" list: runs finished, low-confidence matches, criteria
  waiting for confirmation.
- Vacancies table: title, band, status tag, sources, shortlisted / found,
  last activity.
- Primary action: **Create vacancy from JD**.

### 4.2 New vacancy — 3-step flow (NHS "question page" pattern)
1. **Add the JD**: paste text or upload (.docx / .pdf), plus band and staff group.
2. **Check the person spec**: the AI-drafted Essential / Desirable criteria as
   editable rows, each with a weight slider (Low / Med / High) and a knockout
   toggle. A banner says: *"Check these carefully. The shortlist is only as good
   as these criteria."*
3. **Choose sources & run**: a checkbox per connector, with a status tag
   (Available / Needs licence / Disabled by policy), blind mode (on by default,
   with an explanation), and how many candidates to assess.

### 4.3 Sourcing run (progress)
- One progress row per source: found → parsed → de-duplicated.
- A pipeline stepper: Sourcing → Parsing → Matching → Assessing → Ready.
- Recruiters can leave the page; they get a notification when the run is ready.

### 4.4 Shortlist (main workspace)
- **Summary strip**: total assessed, count per band (clickable filters).
- **Filters**: band, source, "all essentials evidenced", flags, search.
- **Ranked table**: rank, candidate ref (blind) or name, match band tag +
  score bar, essential criteria as ✓ / ½ / – chips, source badges, one-line
  reason, flags, decision status.
- **Candidate drawer** (opens on row click, keeps list context):
  - Header: ref, score, band, confidence, sources.
  - "Why this ranking": a two-line summary.
  - **Criteria breakdown**: each criterion with verdict tag, rationale and an
    expandable CV quote.
  - Gaps to verify + suggested interview questions.
  - Decision bar: **Shortlist · Hold · Decline**. Every decision opens a reason
    picker. Declining is never one click.
- Multi-select → **Compare**.

### 4.5 Compare
- Columns = candidates (2–4), rows = criteria. Each cell shows a verdict tag plus
  a short quote. Totals and bands at the bottom, decision buttons per column.

### 4.6 Reports
- **Funnel**: sourced → assessed → shortlisted → interviewed → offered.
- **Source effectiveness**: candidates found vs shortlisted, per source.
- **Score distribution** histogram per vacancy.
- **Time to shortlist** trend.
- **Human oversight**: AI-recommendation agreement / override rate.
- **Fairness monitor** (EDI role only): selection-rate ratios per stage from
  volunteered equal-opportunities data. Small groups are suppressed. Red/amber
  flags use the four-fifths rule.
- Export to PDF / CSV, with an audit event recorded.

### 4.7 Admin — connectors & policy
- A card per connector: status, licence ref, DPIA ref, lawful basis, last sync.
  "Enable" is disabled until the policy fields are complete.

## 5. Visual language

| Token | Value | Use |
|---|---|---|
| `--nhs-blue` | `#005EB8` | Primary actions, links, header |
| `--nhs-dark-blue` | `#003087` | Header band, headings accent |
| `--nhs-green` | `#007F3B` | Strong match, "met" |
| `--nhs-warm-yellow` | `#FFB81C` | Possible match, "partial", warnings |
| `--nhs-red` | `#D5281B` | Errors, fairness alerts only (never for candidates) |
| `--nhs-grey-1` | `#4C6272` | Secondary text, weak match |
| `--nhs-pale-grey` | `#F0F4F5` | Page background |
| `--focus` | `#FFEB3B` + `#212B32` underline | NHS focus style |
| Font | Frutiger W01 (NHS licence) → Arial fallback | |

**Red is never used for a candidate.** A weak match is grey, not red. Red reads
as "rejected" and pushes reviewers toward a decision the AI should not make.

Use the Trust's own logo in the header, under NHS identity guidelines. The
prototype shows a placeholder.

## 6. Accessibility checklist

- Keyboard: full flow works with Tab / Enter / Esc; the drawer traps focus and
  returns it on close.
- Score bars have a text equivalent ("Score 86 out of 100, Strong match").
- Tags combine colour + text + icon.
- Tables use proper `<th scope>`; sortable columns announce their sort state.
- Live region for run progress (`aria-live="polite"`).
- Contrast ≥ 4.5:1 for text; tested with NVDA, VoiceOver and 200% zoom.
- Respects `prefers-reduced-motion`.

## 7. Frontend implementation notes (React)

- Component library: wrap `nhsuk-frontend` CSS in typed React components
  (`Tag`, `SummaryList`, `WarningCallout`, `Table`, `Drawer`). Named exports
  (`JS-02`).
- State as discriminated unions, e.g. `RunState = {status:'running',progress}
  | {status:'ready'} | {status:'failed',error}` (`JS-12`).
- Server state via TanStack Query; SSE subscription for run progress, with
  teardown on unmount (`JS-14`).
- Dates are UTC instants, formatted in `en-GB` at render time (`JS-16`).
- All API responses validated with generated types and a runtime schema
  (`JS-17`).
