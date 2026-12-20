# 01 — Solution Architecture

**Product name:** TalentMatch (temporary name)
**Status:** Draft for review. 19 Dec 2026.
**Writing standard:** ASD-STE100 (Simplified Technical English), as AGENTS.md specifies.
**Proposed stack:**

- Frontend: React and TypeScript.
- Backend: Python 3.11+ and FastAPI.
- Database: PostgreSQL with pgvector.
- Hosting: cloud regions in the UK.

> **Note:** The technology choices in this document are proposals. The team must
> approve each choice before the build starts. AGENTS.md says "Ask before
> inventing structure", and rule `U-08` applies. For each choice, this document
> gives the reason and one alternative.

---

## 1. Problem statement

A recruiter gives a Job Description (JD) to the system. The system then does
these steps:

1. It changes the JD into a structured **person specification**. The
   specification has Essential criteria and Desirable criteria. NHS recruiters
   use this format now. The recruiter must approve the specification.
2. It searches the **existing HRM database** and the talent pool for applicable
   candidates. These candidates include:
   - past applicants
   - internal staff who want a new role
   - good candidates from earlier campaigns.
3. It searches **external sources** through licensed connectors. The sources
   are NHS Jobs, LinkedIn (through an approved partner) and licensed job
   boards.
4. It **ranks** the candidates against each criterion. Each rank has
   **reasons** that refer to evidence in the CV.
5. It shows the results in a clear **shortlist workspace** and in **reports**.

The system only recommends. A person makes each shortlist decision.

## 2. Architecture principles

| # | Principle | Meaning |
|---|---|---|
| P1 | **A person decides. The AI recommends.** | The system does not reject a candidate automatically. Refer to UK GDPR Article 22 and the ICO guidance on AI in recruitment ([02](02-compliance-and-sourcing.md)). |
| P2 | **Each score has an explanation** | Each criterion score links to the CV text that supports it. If the CV has no evidence, the result is "not evidenced". It is not a hidden penalty. |
| P3 | **Use only lawful sources** | Each source connector has a licence and a lawful basis. You cannot enable a connector that does not have a licence. |
| P4 | **Blind mode is the default** | Before the system scores a candidate, it removes the name, photo, date of birth, address and other personal data. Some of this data can show a protected characteristic. |
| P5 | **Data stays in the UK** | All data stays in UK regions. This includes the data that the LLM processes. |
| P6 | **Full audit trail** | The system records each run, prompt version, model version, score and human decision. Nobody can change or delete these records. |
| P7 | **Replaceable parts** | HRM systems, job sources and LLM providers connect through interfaces. A Trust can replace one part and keep the core unchanged. |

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

    API --> HRM[(Trust HRM / ATS<br/>for example TRAC, ESR, Oleeo)]
    API --> NHSJ[NHS Jobs<br/>approved data route]
    API --> LI[LinkedIn<br/>Recruiter System Connect through a partner]
    API --> JB[Licensed job boards<br/>CV search APIs]
    API --> LLM[LLM and embeddings<br/>UK region endpoint]
    API --> IDP[NHS identity<br/>Entra ID / NHS.net]
    API --> REG[Professional registers<br/>NMC / HCPC / GMC]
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
      WRK[Worker Pool<br/>source · parse · score]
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
      LLMG[LLM gateway<br/>prompts · redaction · logs]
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

### 4.1 Container functions

| Container | Function | Proposed technology | Reason and alternative |
|---|---|---|---|
| **React SPA** | Gives the recruiter workspace, the reports and the admin pages. | React 18, TypeScript (`JS-01`), Vite, TanStack Query, `nhsuk-frontend` CSS. | The NHS design system gives accessible patterns that users know. Alternative: Next.js, if server rendering is necessary. |
| **API Service** | Gives the REST API. Does the authorisation. Validates all input at the boundary (`U-03`, `JS-17`). | FastAPI, Pydantic v2, SQLAlchemy 2. | Typed contracts make an OpenAPI specification. We make the TypeScript client from this specification. Alternative: Django with DRF. |
| **Worker Pool** | Does the long tasks: source search, CV parse, embeddings and scores. | Python workers that read from the queue (Celery or Arq). | A shortlist run can take some minutes. It must not block HTTP requests. |
| **Scheduler** | Starts the nightly HRM sync, the retention purge and the fairness reports. | Jobs that cron starts. | — |
| **LLM gateway** | Keeps the prompts, removes personal data, selects the model, records token use and connects to the evaluation tests. | Internal Python module or service. | The Trust can change the model provider and keep the score logic unchanged (P7). |
| **PostgreSQL + pgvector** | Keeps the system records. Does the vector search for semantic matches. | Managed PostgreSQL. | We secure and back up only one database. Alternative: a separate vector store (for example Azure AI Search), but only for a large scale. |
| **Object storage** | Keeps the original CVs and the reports. | Encrypted blob storage with private endpoints. | — |
| **Queue** | Controls the jobs, the retries and the dead-letter queue. | Azure Service Bus. Redis streams for the MVP. | — |

## 5. Backend module structure (proposal)

```
backend/
  talentmatch/
    core/
    api/
    domain/
    sourcing/
      base.py
      hrm_trac.py
      nhs_jobs.py
      linkedin_rsc.py
      job_board_*.py
    parsing/
    matching/
      retrieval.py
      scoring.py
      reasoning.py
    fairness/
    audit/
    llm/
    workers/
    migrate.py
  tests/
```

| Module | Function |
|---|---|
| `core/` | Typed settings, Key Vault access, structured logs and correlation IDs. Other packages import it. |
| `migrate.py` | The entry point of the migration job. |
| `api/` | FastAPI routers. All input validation occurs here and only here (`U-03`). |
| `domain/` | Job, Criterion, Candidate and Assessment. These are pure dataclasses (`PY-06`). |
| `sourcing/` | One connector for each source. `base.py` holds the `SourceConnector` protocol. |
| `parsing/` | Changes the JD into a person specification. Changes a CV into a structured profile. Removes personal data. |
| `matching/` | `retrieval.py` does the hybrid search (keyword and vector). `scoring.py` gives a score for each criterion and calculates the weighted total. `reasoning.py` finds the evidence and writes the summaries. |
| `fairness/` | Monitors adverse impact. Applies blind mode. |
| `audit/` | Writes the audit events. Records are append-only. |
| `llm/` | The gateway, the prompt registry and the evaluation tests. |
| `workers/` | The queue consumers. |

These rules apply to all modules:

- Each package has its own exception base class (`PY-09`).
- A module does no I/O when Python imports it (`PY-15`).
- The application reads its configuration one time, at startup, into a typed settings object (`U-04`).

## 6. Core data model

```mermaid
erDiagram
    VACANCY ||--o{ CRITERION : "person spec"
    VACANCY ||--o{ SOURCING_RUN : has
    SOURCING_RUN ||--o{ RUN_SOURCE : "per connector"
    CANDIDATE ||--o{ CANDIDATE_SOURCE : "found through"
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

The system keeps identity data (name and contact details) in a separate table,
`candidate_identity`. This table has stricter access controls. In blind mode, a
reviewer sees the identity data only **after** the reviewer shortlists the
candidate.

## 7. Main flow: a shortlist run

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

    Rec->>UI: Paste or upload the JD
    UI->>API: POST /vacancies
    API->>LLM: Get the person spec (criteria, band, registration)
    LLM-->>API: Draft criteria
    API-->>UI: Draft person spec
    Rec->>UI: Edit and approve criteria, weights, sources
    UI->>API: POST /vacancies/{id}/runs
    API->>Q: Put the run in the queue
    Q->>W: Start
    par for each enabled source
      W->>S: search(person spec)
      S-->>W: Candidate profiles
    end
    W->>W: Parse, remove duplicates, remove personal data
    W->>W: Hybrid search, keep top N (for example 200)
    loop for each candidate and criterion
      W->>LLM: Assess the criterion with CV extracts
      LLM-->>W: Verdict, evidence, confidence
    end
    W->>W: Weighted total, band, rank
    W-->>API: Run complete (events)
    API-->>UI: SSE progress, then shortlist ready
    Rec->>UI: Review, compare, decide (reason is mandatory)
    UI->>API: POST /matches/{id}/decision
    API->>API: Write an audit event
```

## 8. API endpoints (first version)

| Method | Path | Function |
|---|---|---|
| `POST` | `/vacancies` | Makes a vacancy from JD text or a JD file. Returns a draft person specification. |
| `PUT` | `/vacancies/{id}/criteria` | The recruiter approves or edits the criteria and weights. |
| `POST` | `/vacancies/{id}/runs` | Starts a source search and a rank run. |
| `GET` | `/runs/{id}/events` | Sends the progress as Server-Sent Events. |
| `GET` | `/vacancies/{id}/matches?band=&source=&q=` | Returns the ranked shortlist in pages. |
| `GET` | `/matches/{id}` | Returns the full assessment: the verdict and evidence for each criterion. |
| `POST` | `/matches/{id}/decision` | Records shortlist, hold or decline. A reason is mandatory. |
| `GET` | `/vacancies/{id}/compare?ids=` | Returns the data for a side-by-side comparison. |
| `GET` | `/reports/{type}` | Returns a report: funnel, source results, fairness or time to shortlist. |
| `GET` | `/audit?vacancy=` | Returns the audit trail. Only the IG and admin roles have access. |
| `GET/PUT` | `/admin/connectors` | Enables or disables a connector. Records the licence and the DPIA reference. |

The OpenAPI specification is the contract. We make the TypeScript client from
it. Thus the frontend and the backend always agree (`JS-17`).

## 9. Security architecture

| Area | Control |
|---|---|
| **Identity** | Users sign in through the Microsoft Entra ID of the Trust (NHS.net Connect) with OIDC. The identity provider applies MFA. The system keeps no local passwords. |
| **Authorisation** | There are four roles: `recruiter`, `hiring_manager`, `hr_admin` and `ig_auditor`. A `hiring_manager` sees only their own vacancies. The API checks the role on each request. The UI check alone is not sufficient. |
| **Network** | The database, storage and LLM use private endpoints. A WAF protects the edge. As an option, the Trust can limit access to HSCN or Trust network ranges. |
| **Data** | Data in transit uses TLS 1.2 or higher. Data at rest uses AES-256 with keys that the Trust controls in Key Vault. Identity columns have field-level encryption. |
| **Secrets** | Secrets stay in Key Vault or use managed identity. Do not put secrets in code or in environment files (`U-04`). |
| **Logs** | Logs are structured and have correlation IDs. Logs do not contain CV text or personal data (`U-07`). The logs go to a SIEM (for example Sentinel). |
| **LLM** | The gateway removes personal data before it sends a prompt. The provider contract must state these terms: no training on our data, no data retention (or minimum retention), and processing in the UK only. To stop prompt injection, the gateway sends CV text as delimited data and validates the model output against a schema. |
| **Assurance** | A CHECK or CREST penetration test each year. Cyber Essentials Plus. DSPT submission. DTAC pack. Refer to [02](02-compliance-and-sourcing.md). |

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

- **Why Azure:** Most NHS Trusts already have Entra ID, HSCN connections and
  Azure agreements through NHS frameworks. The alternative is AWS London
  (eu-west-2) with Bedrock for the LLM. The connector design and the LLM
  gateway operate on both platforms.
- **Environments:** There are four environments: `dev`, `test`, `pre-prod` and
  `prod`. The `test` environment uses only synthetic data. The environments
  differ only in configuration values. Do not use `if env ==` branches in code
  (`U-04`).
- **Infrastructure as code:** Use Bicep or Terraform.
- **CI/CD:** Use GitHub Actions or Azure DevOps. The pipeline runs all the
  gates in AGENTS.md: `ruff`, `mypy`, `pytest`, and `npm run
  lint/typecheck/test`.
- **Targets (to be approved):**
  - Availability: 99.5% in working hours.
  - RPO: 15 minutes.
  - RTO: 4 hours.
  - A run of 200 candidates: less than 5 minutes.

## 11. Non-functional requirements

| Requirement | Target |
|---|---|
| Accessibility | WCAG 2.2 AA. This complies with the Public Sector Bodies Accessibility Regulations 2018. |
| Performance | The shortlist page loads in less than 2 seconds (p95). A run of 200 candidates takes less than 5 minutes. |
| Scale | 50 recruiters at the same time. 100 active vacancies for each Trust (MVP). |
| Explanation | Each criterion score above zero refers to one or more evidence extracts (100%). |
| Audit | We can repeat each decision from the stored inputs, the model version and the prompt version. |
| Retention | The system applies the retention schedule of the NHS Records Management Code of Practice. An automatic job deletes expired data. |
| Cost | The system records the LLM token cost for each vacancy. Admins can see this cost. |

## 12. Open decisions

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| AD-1 | Which HRM or ATS does the first Trust use? | TRAC, ESR, Oleeo, Stonefish, internal system | Build the connector for the system of the pilot Trust first. |
| AD-2 | Which LLM provider? | Models in Azure UK South, Claude through AWS Bedrock London, other UK-hosted models | Select on UK data residency, contract terms and evaluation results. Do not select on brand. |
| AD-3 | Which queue? | Celery with Redis, Arq, Azure Service Bus | Service Bus in production. Redis in development. |
| AD-4 | One tenant for many Trusts, or one tenant for each Trust? | Multi-tenant, single-tenant | Single-tenant for each Trust for the pilot. This makes information governance simpler. |
| AD-5 | Which LinkedIn route? | RSC through an ATS partner, Recruiter seats only (manual), no LinkedIn | Refer to [02 §3](02-compliance-and-sourcing.md#3-external-sourcing--what-is-and-isnt-allowed). |
