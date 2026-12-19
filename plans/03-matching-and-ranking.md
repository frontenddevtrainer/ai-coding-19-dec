# 03 — Matching, Ranking & Reasoning Design

**Status:** Draft · 19 Dec 2026

How a JD becomes a ranked shortlist that a recruiter can trust and explain to a
candidate or a tribunal.

---

## 1. Pipeline overview

```mermaid
flowchart LR
    JD[JD text / file] --> PS[1. Person-spec extraction]
    PS --> RC{Recruiter confirms<br/>criteria & weights}
    RC --> SRC[2. Source & ingest]
    SRC --> NORM[3. Parse · de-dup · redact]
    NORM --> RET[4. Hybrid retrieval<br/>top N]
    RET --> ASSESS[5. Per-criterion assessment]
    ASSESS --> ROLL[6. Weighted rollup · band · rank]
    ROLL --> REASON[7. Summary & interview prompts]
    REASON --> HUMAN{8. Human review}
```

## 2. Step by step

### Step 1 — Person-spec extraction

The LLM converts the JD into the structure NHS recruiters already use:

```json
{
  "title": "Band 6 Staff Nurse — Acute Medicine",
  "afc_band": "6",
  "staff_group": "Nursing & Midwifery",
  "criteria": [
    {"kind": "essential", "category": "registration",  "statement": "Current NMC registration (Adult)", "is_knockout": true},
    {"kind": "essential", "category": "experience",    "statement": "Post-registration experience in acute medical setting", "min_years": 1},
    {"kind": "essential", "category": "skills",        "statement": "IV drug administration competency"},
    {"kind": "desirable", "category": "qualification", "statement": "Mentorship / practice assessor qualification"},
    {"kind": "desirable", "category": "experience",    "statement": "Experience leading a shift"}
  ]
}
```

Categories: `registration`, `qualification`, `experience`, `skills`,
`knowledge`, `values` (NHS Constitution values), `other`.

**The recruiter must confirm the criteria.** This is the most important control
in the system. The AI drafts, and the recruiter owns what "good" means.

### Step 2–3 — Source, parse, de-duplicate, redact

- CVs are parsed into structured sections (roles, dates, qualifications,
  registrations, skills, free text).
- **De-duplication** across sources uses an email or phone hash, then fuzzy
  matching on name plus role history. A merged candidate keeps every source
  badge.
- **Redaction** (blind mode) happens here, before anything is embedded or sent
  to the LLM. See [02 §5](02-compliance-and-sourcing.md#5-fairness--bias-controls).

### Step 4 — Hybrid retrieval (cheap, broad)

Narrows thousands of profiles down to the best N (default 200) for the
expensive LLM step.

```
retrieval_score = 0.5 × vector_similarity(profile, person_spec)
                + 0.3 × keyword_score(BM25 over skills/quals)
                + 0.2 × structured_match(band, staff group, registration type)
```

Knockout criteria such as "NMC registration" **do not filter at this stage**.
A candidate may hold the registration without mentioning it clearly. They are
handled in Step 5 and flagged, not dropped.

### Step 5 — Per-criterion assessment (precise, explainable)

For each candidate and each criterion, the LLM returns schema-validated output:

```json
{
  "criterion_id": "c-02",
  "verdict": "met",
  "confidence": 0.86,
  "rationale": "4 years as Staff Nurse on an Acute Medical Unit, including 18 months as shift lead.",
  "evidence_spans": [
    {"doc_id": "cv-1", "start": 812, "end": 934, "quote": "Staff Nurse, Acute Medical Unit (2021–present)…"}
  ]
}
```

Rules:
- `verdict ∈ {met, partial, not_evidenced}`. There is **no "fails" verdict**.
  Absence of evidence is not evidence of absence.
- A `met` or `partial` verdict **must** include at least one evidence span. The
  span is checked to really exist in the source text. A hallucinated quote
  downgrades the verdict to `not_evidenced` and sets a flag.
- Criteria are assessed independently, which reduces halo effects and keeps
  reasons specific.

### Step 6 — Weighted rollup, band and rank

```
verdict_value:  met = 1.0, partial = 0.5, not_evidenced = 0

essential_score = Σ(w_i × v_i) / Σ w_i      over essential criteria
desirable_score = Σ(w_j × v_j) / Σ w_j      over desirable criteria

overall = 100 × (0.75 × essential_score + 0.25 × desirable_score)
```

| Band | Rule | Shown as |
|---|---|---|
| **Strong match** | overall ≥ 80 **and** all knockouts met | Green |
| **Good match** | overall ≥ 65 | Blue |
| **Possible match** | overall ≥ 45, or any knockout `not_evidenced` | Amber, "check X" |
| **Weak match** | overall < 45 | Grey |

- The 75/25 split and band thresholds are **configurable per vacancy** and
  shown on screen. The recruiter can see exactly how the number was made.
- **Ties** are broken by essential_score, then by mean confidence. Rank order
  is never decided by source, recency or internal/external status, unless the
  vacancy is marked "internal candidates first" by policy, and that rule is
  then shown to the reviewer.
- **Confidence** is shown separately from the score. A high score with low
  confidence gets a "read carefully" flag.

### Step 7 — Reasoning output for the recruiter

Each match gets:

1. A **two-line summary**: why this person ranks where they do.
2. **Strengths**: the criteria met, with quotes.
3. **Gaps / to verify**: criteria that are `partial` or `not_evidenced`, written
   as things to check, e.g. "NMC PIN not stated. Verify on the register."
4. **Suggested interview questions** aimed at the gaps.
5. **Flags**: low confidence, hallucinated evidence removed, possible
   duplicate, registration to verify.

### Step 8 — Human review

See [02 §4](02-compliance-and-sourcing.md#4-art-22--keeping-a-human-in-the-loop-meaningfully).
Decisions and reasons feed the reports and the override-rate monitor.

## 3. Quality: how we know it works

| Measure | Method | Target (pilot) |
|---|---|---|
| **Criterion accuracy** | Gold set of 300 synthetic CV × criterion pairs, labelled by 2 recruiters | ≥ 90% agreement on verdict |
| **Ranking quality** | Compare AI top 10 with blind recruiter shortlists on 10 past vacancies (with consent and synthetic re-creation where needed) | nDCG@10 ≥ 0.8 |
| **Evidence validity** | Automated check that every quote exists in its source | 100% |
| **Bias** | Counterfactual pairs (name, gender or ethnicity markers swapped) | Score difference ≤ 2 points, no band change |
| **Time saved** | Time-to-shortlist before vs after | ≥ 50% reduction |
| **Recruiter trust** | Survey + override rate | Override rate between 10–40% |

> Historical shortlisting decisions may themselves be biased. Use them to
> **evaluate**, never to **train** or tune weights without a separate bias review.

## 4. Cost control

- Retrieval filters first, so LLM calls are only made for the top N.
- Each criterion assessment is cached by `(profile_hash, criterion_hash,
  prompt_version, model_version)`, so re-running a vacancy after a small edit
  re-scores only what changed.
- Token budget per run is shown to admins. Rough planning figure: about
  200 candidates × 8 criteria = 1,600 small calls per run. Use batching or
  multi-criterion prompts if evals show no loss in quality.
