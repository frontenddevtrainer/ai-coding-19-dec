# 01 — Solution Architecture

**Product working name:** TalentMatch (placeholder)
**Status:** Draft for review · 19 Dec 2026
**Proposed stack:** React + TypeScript (frontend) · Python 3.11+ / FastAPI (backend) · PostgreSQL + pgvector · UK-hosted cloud

> Technology choices below are **proposals for the team to ratify** (per AGENTS.md
> "Ask before inventing structure" and `U-08`). Each is marked with the reason
> it was picked and a credible alternative.

---

## 1. Problem statement

A recruiting manager gives the system a Job Description (JD). The system:

1. Turns the JD into a structured **person specification** (Essential / Desirable
   criteria, the format NHS recruiters already use), which the recruiter confirms.
2. Searches the **existing HRM / talent pool** for matching people (past applicants,
   internal staff open to moves, silver-medallists from earlier campaigns).
3. Searches **external sources** through licensed connectors (NHS Jobs applicants,
   LinkedIn via an approved partner integration, licensed job-board CV search).
4. **Ranks** candidates against each criterion, with **evidence-backed reasoning**.
5. Gives the recruiter an intuitive **shortlist workspace** and **reports**. A
   person makes every shortlisting decision; the system only recommends.

## 2. Architectural principles

| # | Principle | What it means here |
|---|---|---|
| P1 | **Human decides, AI recommends** | No candidate is rejected automatically. UK GDPR Art. 22 and ICO AI-in-recruitment guidance (see [02](02-compliance-and-sourcing.md)). |
| P2 | **Every score is explainable** | Each criterion score links to the CV text that supports it. A score without evidence counts as "not evidenced", never as a hidden penalty. |
| P3 | **Lawful sources only** | Each sourcing connector carries a licence and a lawful basis. An unlicensed connector cannot be turned on. |
| P4 | **Blind by default** | Names, photos, dates of birth, addresses and other protected-characteristic proxies are redacted before scoring. |
| P5 | **UK data residency** | All data, including LLM inference, stays in UK regions. |
| P6 | **Auditable end to end** | Every run, prompt version, model version, score and human override is recorded in an append-only log. |
| P7 | **Pluggable** | HRM systems, job sources and LLM providers sit behind interfaces, so a Trust can swap them without rewriting the core. |

## 3. System context (C4 level 1)

```mermaid
flowchart LR
    R([Recruiter / Hiring Manager])
    A([HR Admin / IG Lead])
    C([Candidate])

    subgraph TM[TalentMatch]
      direction TB
      UI[Web App]
      API[Platform API]
    end

    R -->|JD, reviews, decisions| UI
    A -->|connectors, policy, audit| UI
    C -.->|privacy notice, data requests| UI

    API --> HRM[(Trust HRM / ATS<br/>e.g. TRAC, ESR, Oleeo)]
    API --> NHSJ[NHS Jobs<br/>applicant data via approved route]
    API --> LI[LinkedIn<br/>Recruiter System Connect via partner]
    API --> JB[Licensed job boards<br/>CV-search APIs]
    API --> LLM[LLM + embeddings<br/>UK-region endpoint]
    API --> IDP[NHS identity<br/>Entra ID / NHS.net]
    API --> REG[Professional registers<br/>NMC / HCPC / GMC lookup]
```

## 4. Containers (C4 level 2)

```mermaid
flowchart TB
    subgraph Client
      SPA[React SPA<br/>TypeScript · NHS.UK frontend styles]
    end

    subgraph Edge
      WAF[App Gateway + WAF]
    end

    subgraph Platform[Container platform · UK South]
      BFF[API Service<br/>FastAPI · Pydantic]
      WRK[Worker Pool<br/>sourcing · parsing · scoring]
      SCH[Scheduler<br/>HRM sync · retention purge]
    end

    subgraph Data
      PG[(PostgreSQL<br/>+ pgvector)]
      BLOB[(Object storage<br/>CVs · exports · encrypted)]
      Q[[Message queue]]
      CACHE[(Redis<br/>sessions · rate limits)]
    end

    subgraph Integrations[Connector layer]
      HRMC[HRM connector]
      SRC[Source connectors<br/>NHS Jobs · LinkedIn RSC · boards]
      LLMG[LLM gateway<br/>prompt registry · redaction · logging]
    end

    SPA --> WAF --> BFF
    BFF --> PG
    BFF --> CACHE
    BFF --> Q
    Q --> WRK
    WRK --> PG
    WRK --> BLOB
    WRK --> HRMC
    WRK --> SRC
    WRK --> LLMG
    SCH --> Q
```

### Container responsibilities

| Container | Responsibility | Proposed tech | Why / alternative |
|---|---|---|---|
| **React SPA** | Recruiter workspace, reports, admin | React 18, TypeScript (`JS-01`), Vite, TanStack Query, `nhsuk-frontend` CSS | The NHS design system gives accessible, familiar patterns for free. *Alt:* Next.js if server rendering is needed. |
| **API Service** | REST API, authorisation, input validation at the boundary (`U-03`, `JS-17`) | FastAPI, Pydantic v2, SQLAlchemy 2 | Typed contracts produce an OpenAPI spec, from which the TS client is generated. *Alt:* Django + DRF. |
| **Worker Pool** | Long-running jobs: sourcing, CV parsing, embedding, scoring | Python workers on the queue (Celery or Arq) | Shortlisting runs take minutes, so they must never block HTTP requests. |
| **Scheduler** | Nightly HRM sync, retention purge, fairness report snapshots | Cron-triggered jobs | |
| **LLM gateway** | One place for prompts, PII redaction, model routing, token logging, eval hooks | Internal Python module/service | Lets the Trust change model provider without touching scoring logic (P7). |
| **PostgreSQL + pgvector** | System of record plus vector search for semantic matching | Managed PostgreSQL | One database to secure and back up. *Alt:* a separate vector store such as Azure AI Search, but only if scale demands it. |
| **Object storage** | Original CVs, generated reports | Encrypted blob storage, private endpoints | |
| **Queue** | Job orchestration, retries, dead-letter queue | Azure Service Bus (or Redis streams for the MVP) | |

## 5. Backend module layout (proposed)

```
backend/
  talentmatch/
    api/            # FastAPI routers — validation sirf yahin (U-03)
    domain/         # Job, Criterion, Candidate, Assessment — pure dataclasses (PY-06)
    sourcing/
      base.py       # SourceConnector protocol
      hrm_trac.py
      nhs_jobs.py
      linkedin_rsc.py
      job_board_*.py
    parsing/        # JD → person spec; CV → structured profile; redaction
    matching/
      retrieval.py  # hybrid search (keyword + vector)
      scoring.py    # per-criterion assessment, weighted rollup
      reasoning.py  # evidence citation, summaries
    fairness/       # adverse-impact monitoring, blind-mode enforcement
    audit/          # append-only event log
    llm/            # gateway, prompt registry, eval harness
    workers/
  tests/
```

Each package defines its own exception base (`PY-09`) and uses no import-time
I/O (`PY-15`). Configuration is read once into a typed settings object
(`U-04`).

## 6. Core data model

```mermaid
erDiagram
    VACANCY ||--o{ CRITERION : "person spec"
    VACANCY ||--o{ SOURCING_RUN : has
    SOURCING_RUN ||--o{ RUN_SOURCE : "per connector"
    CANDIDATE ||--o{ CANDIDATE_SOURCE : "found via"
    CANDIDATE ||--o{ DOCUMENT : "CVs"
    VACANCY ||--o{ MATCH : ranks
    CANDIDATE ||--o{ MATCH : "ranked in"
    MATCH ||--o{ CRITERION_ASSESSMENT : "per criterion"
    CRITERION ||--o{ CRITERION_ASSESSMENT : assessed
    MATCH ||--o{ REVIEW_DECISION : "human decisions"
    AUDIT_EVENT }o--|| VACANCY : about

    VACANCY { uuid id  string title  string afc_band  string staff_group  enum status  text jd_text  bool blind_mode }
    CRITERION { uuid id  enum kind "essential|desirable"  enum category  text statement  float weight  bool is_knockout }
    CANDIDATE { uuid id  string display_ref  jsonb profile_redacted  vector embedding  date retention_until }
    CANDIDATE_SOURCE { enum source  string external_ref  enum lawful_basis  timestamp fetched_at }
    MATCH { float score  enum band "strong|good|possible|weak"  float confidence  int rank  text summary  string model_version  string prompt_version }
    CRITERION_ASSESSMENT { enum verdict "met|partial|not_evidenced"  float confidence  text rationale  jsonb evidence_spans }
    REVIEW_DECISION { enum decision "shortlist|hold|decline"  text reason  uuid reviewer_id  timestamp at }
    AUDIT_EVENT { string event_type  uuid actor  jsonb payload  timestamp at }
```

Identity (name, contact details) is kept in a separate, more tightly controlled
`candidate_identity` table. Reviewers see it only **after** they make a
shortlist decision while blind mode is on.

## 7. Key flow — a shortlisting run

```mermaid
sequenceDiagram
    autonumber
    actor Rec as Recruiter
    participant UI as React SPA
    participant API as API Service
    participant Q as Queue
    participant W as Workers
    participant LLM as LLM Gateway
    participant S as Connectors

    Rec->>UI: Paste / upload JD
    UI->>API: POST /vacancies
    API->>LLM: Extract person spec (essential/desirable, band, registration)
    LLM-->>API: Draft criteria
    API-->>UI: Draft person spec
    Rec->>UI: Edit & confirm criteria, weights, sources
    UI->>API: POST /vacancies/{id}/runs
    API->>Q: enqueue run
    Q->>W: start
    par per enabled source
      W->>S: search(person spec)
      S-->>W: candidate profiles
    end
    W->>W: Parse → de-duplicate → redact PII
    W->>W: Hybrid retrieval → top N (e.g. 200)
    loop each candidate × criterion
      W->>LLM: Assess criterion with CV excerpts
      LLM-->>W: verdict + evidence spans + confidence
    end
    W->>W: Weighted rollup → band → rank
    W-->>API: run complete (events)
    API-->>UI: SSE progress → shortlist ready
    Rec->>UI: Review, compare, decide (reason required)
    UI->>API: POST /matches/{id}/decision
    API->>API: Append audit event
```

## 8. API surface (first cut)

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/vacancies` | Create from JD text or file; returns a draft person spec |
| `PUT` | `/vacancies/{id}/criteria` | Recruiter confirms or edits criteria and weights |
| `POST` | `/vacancies/{id}/runs` | Start a sourcing and ranking run |
| `GET` | `/runs/{id}/events` | Server-Sent Events progress stream |
| `GET` | `/vacancies/{id}/matches?band=&source=&q=` | Ranked shortlist, paginated |
| `GET` | `/matches/{id}` | Full assessment: per-criterion verdicts and evidence |
| `POST` | `/matches/{id}/decision` | Shortlist / hold / decline; a reason is mandatory |
| `GET` | `/vacancies/{id}/compare?ids=` | Side-by-side comparison |
| `GET` | `/reports/{type}` | Funnel, source effectiveness, fairness, time-to-shortlist |
| `GET` | `/audit?vacancy=` | Audit trail (IG / admin roles only) |
| `GET/PUT` | `/admin/connectors` | Enable or disable connectors, with the licence and DPIA reference recorded |

The OpenAPI spec is the contract, and the TS client is generated from it, so the
two sides cannot drift (`JS-17`).

## 9. Security architecture

| Area | Control |
|---|---|
| **Identity** | SSO via the Trust's Microsoft Entra ID (NHS.net Connect) using OIDC. MFA is enforced by the IdP. No local passwords. |
| **Authorisation** | Roles: `recruiter`, `hiring_manager` (own vacancies only), `hr_admin`, `ig_auditor`. Checks happen in the API on every request, never only in the UI. |
| **Network** | Private endpoints for the DB, storage and LLM. WAF at the edge. Option to restrict access to HSCN / Trust network ranges. |
| **Data** | TLS 1.2+ in transit. AES-256 at rest with customer-managed keys in Key Vault. Field-level encryption for identity columns. |
| **Secrets** | Key Vault / managed identity only, never in code or env files (`U-04`). |
| **Logging** | Structured logs with correlation IDs and **no CV content or personal data** (`U-07`). Logs go to a SIEM (e.g. Sentinel). |
| **LLM** | Redaction runs before prompts are sent. The provider contract must cover no training on inputs, no retention or minimal retention, and UK processing. Prompt-injection defences: CV text is passed as delimited data and model output is schema-validated. |
| **Assurance** | Annual CHECK/CREST pen test, Cyber Essentials Plus, DSPT submission, DTAC pack (see [02](02-compliance-and-sourcing.md)). |

## 10. Deployment (UK hosting)

```mermaid
flowchart TB
    subgraph Azure UK South [primary]
      AG[App Gateway + WAF]
      ACA[Container Apps / AKS<br/>web · api · workers]
      PGF[(PostgreSQL Flexible<br/>zone-redundant)]
      SB[[Service Bus]]
      KV[Key Vault]
      ST[(Storage · private)]
      AOAI[LLM endpoint · UK region]
      MON[Log Analytics · Sentinel]
    end
    subgraph Azure UK West [DR]
      PGR[(Geo-replica)]
      STR[(GRS storage)]
    end
    Users((Trust users)) --> AG --> ACA
    ACA --> PGF & SB & KV & ST & AOAI
    ACA --> MON
    PGF -.-> PGR
    ST -.-> STR
```

- **Why Azure:** most NHS Trusts already have Entra ID, HSCN connectivity and
  Azure agreements under NHS framework terms. *Alternative:* AWS London
  (eu-west-2) with Bedrock for the LLM. The connector and LLM-gateway design
  works on either.
- **Environments:** `dev` → `test` (synthetic data only) → `pre-prod` → `prod`.
  Behaviour differs only through config values, never `if env ==` branches
  (`U-04`).
- **IaC:** Bicep or Terraform. CI/CD through GitHub Actions or Azure DevOps,
  running the gates from AGENTS.md (`ruff`, `mypy`, `pytest`, `npm run lint/typecheck/test`).
- **Targets (to confirm):** 99.5% availability in working hours, RPO 15 min,
  RTO 4 h, shortlist run for 200 candidates < 5 min.

## 11. Non-functional requirements

| NFR | Target |
|---|---|
| Accessibility | WCAG 2.2 AA (Public Sector Bodies Accessibility Regulations 2018) |
| Performance | Shortlist page < 2 s p95; run of 200 candidates < 5 min |
| Scalability | 50 concurrent recruiters, 100 active vacancies per Trust (MVP) |
| Explainability | 100% of non-zero criterion scores cite at least one evidence span |
| Auditability | Every decision is reproducible from stored inputs plus model and prompt versions |
| Retention | Applies the NHS Records Management Code of Practice schedule; automatic purge job |
| Cost visibility | LLM token spend tracked per vacancy and shown to admins |

## 12. Open architectural decisions

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| AD-1 | Which HRM / ATS does the first Trust use? | TRAC, ESR, Oleeo, Stonefish, in-house | Connector built first for the pilot Trust's system |
| AD-2 | LLM provider | Azure-hosted models (UK South), Claude via AWS Bedrock London, other UK-hosted | Choose on UK residency, contract terms and eval results, not brand |
| AD-3 | Queue | Celery + Redis, Arq, Azure Service Bus | Service Bus in prod, Redis in dev |
| AD-4 | Multi-tenant (several Trusts) or single-tenant | | Single-tenant per Trust for the pilot (simpler IG) |
| AD-5 | LinkedIn route | RSC via ATS partner, Recruiter seats only (manual), none | See [02 §3](02-compliance-and-sourcing.md#3-external-sourcing--what-is-and-isnt-allowed) |
