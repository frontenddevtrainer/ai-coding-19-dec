# 04 — Delivery Roadmap, Team & Risks

**Status:** Draft · 19 Dec 2026 · Phases follow the GDS / NHS service lifecycle

---

## 1. Phases

```mermaid
gantt
    dateFormat  YYYY-MM-DD
    axisFormat  %b %y
    section Discovery
    Discovery & IG screening        :d1, 2027-01-11, 6w
    section Alpha
    Prototype + eval harness        :a1, after d1, 8w
    DPIA / DTAC drafting            :a2, after d1, 8w
    section Private Beta (MVP)
    MVP build (HRM + inbound)       :b1, after a1, 12w
    Pilot with 1 Trust, 3 vacancies :b2, after b1, 8w
    section Public Beta
    NHS Jobs + LinkedIn RSC         :p1, after b2, 10w
    Reporting & fairness dashboards :p2, after b2, 10w
    section Live
    Job boards, multi-Trust         :l1, after p1, 12w
```

| Phase | Goal | Exit criteria |
|---|---|---|
| **Discovery** (6 wks) | Understand the pilot Trust's recruitment process, HRM/ATS, data and appetite for risk | User research with 8+ recruiters; HRM access route agreed; DPIA screening done; clinical-safety screening recorded |
| **Alpha** (8 wks) | Prove ranking quality on **synthetic** data; test UI with recruiters | Eval targets in [03 §3](03-matching-and-ranking.md#3-quality-how-we-know-it-works) met on the gold set; clickable prototype tested with 5+ users; DPIA draft |
| **Private Beta / MVP** (12 + 8 wks) | Real use on real vacancies with full human review | DPIA signed off; DTAC submitted; pen test passed; 3 pilot vacancies; time-to-shortlist cut ≥ 30% |
| **Public Beta** (10 wks) | More sources, reporting, fairness monitoring | NHS Jobs + LinkedIn RSC live under contract; adverse-impact reports reviewed by EDI lead |
| **Live** | Scale to more vacancies and Trusts | Service assessment passed; ATRS record published; support model in place |

## 2. MVP scope (Private Beta)

**In:**
- Create vacancy from JD → AI person spec → recruiter confirms
- Sources: Trust HRM / ATS talent pool + inbound applications
- Blind-mode ranking with per-criterion evidence
- Shortlist workspace: list, detail, compare, decide with reason
- Core reports: funnel, time-to-shortlist, source mix, override rate
- Audit log, Entra ID SSO, role-based access

**Out (later phases):**
- LinkedIn RSC, job-board CV search, ESR internal mobility
- Automated candidate outreach / emails
- Multi-Trust tenancy
- Interview scheduling

## 3. Team (suggested)

| Role | FTE | Notes |
|---|---|---|
| Product manager | 1 | Owns backlog, IG relationships |
| Delivery manager | 0.5 | |
| User researcher | 0.5–1 | Heavy in Discovery and Alpha |
| Interaction / content designer | 1 | NHS design system experience |
| Tech lead / architect | 1 | |
| Backend engineers (Python) | 2 | |
| Frontend engineer (React/TS) | 1–2 | |
| ML / LLM engineer | 1 | Eval harness, prompts, bias tests |
| DevOps / platform | 0.5 | |
| Trust-side | — | DPO, IG lead, EDI lead, HR recruitment lead, SIRO sign-off |

## 4. Risk register

| # | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R1 | Brief expects LinkedIn / job-site **scraping**; legal and ToS breach | High | High | Licensed connectors only ([02 §3](02-compliance-and-sourcing.md#3-external-sourcing--what-is-and-isnt-allowed)); set expectations in Discovery |
| R2 | AI ranking introduces or amplifies bias | Med | High | Blind mode, counterfactual tests, adverse-impact monitoring, human decisions |
| R3 | Recruiters rubber-stamp AI output | Med | High | Evidence-first UI, mandatory reasons, override-rate monitor, training |
| R4 | HRM/ATS has no usable API | Med | Med | Nightly export / replica fallback; confirm in Discovery |
| R5 | LLM hallucinates evidence | Med | High | Span verification against source text; downgrade + flag |
| R6 | DPIA / DTAC sign-off delays | High | Med | Start IG work in Discovery, not after build |
| R7 | LLM cost overruns | Low | Med | Retrieval filter, caching, per-run budget alerts |
| R8 | Low data quality in talent pool (old CVs, missing fields) | High | Med | Show confidence; "profile last updated" badge; consent refresh campaign |
| R9 | Prompt injection via CV content | Med | Med | Delimited data, schema validation, injection test cases in the eval suite |

## 5. Decisions needed from the sponsor

1. **Pilot Trust and its HRM / ATS** (drives the first connector, AD-1).
2. **Appetite for LinkedIn RSC** — does the Trust hold LinkedIn Recruiter seats and use a partner ATS?
3. **Hosting** — Trust Azure tenant vs supplier-hosted; who submits the DSPT?
4. **LLM provider** under UK-residency contract terms (AD-2).
5. **Blind mode** — on by default for all staff groups, or configurable per vacancy?
6. **Build vs buy check** — several NHS-framework ATS products now include AI
   matching. A short market scan in Discovery is recommended before committing
   to a full build.
