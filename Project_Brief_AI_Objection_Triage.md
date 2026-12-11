# Project Brief: AI-First Triage of Parking-Charge Objections

*A hands-on learning project: designing, building, testing and monitoring an AI-assisted process end to end, in Make with Claude. Synthetic data only.*

## 1. What, why and result

- **What:** a Make automation that reads a driver's objection (English or German), checks it against permit and payment data, drafts a reply and routes the case. A person approves every reply.
- **Why:** objections are high-volume and repetitive, and most are settled by a simple lookup. Agents read, search and type instead of judging the hard cases.
- **Goal:** less manual handling per case; every decision explainable and approved by a person.

**Result:** every target met, measured on 40 synthetic cases: 30 for tuning, 10 held back for a final unseen run.

| Target | Goal | All 40 | Held back (10) |
|---|---|---|---|
| Cases classified correctly | ≥ 90 % | 95 % | 100 % |
| Ready drafts that only need approval | ≥ 50 % | 60 % | 50 % (the maximum possible) |
| Cancellations sent without approval | 0 | 0 | 0 |
| Cases logged with route and timestamps | 100 % | 100 % | 100 % |
| Attempts to instruct the AI routed to a person | all | 2 of 2 | 1 of 1 |

Routing was right for all 40 cases. Details: `docs/05_results.md`.

## 2. Business value (illustrative)

**Handling time per objection: ~11 → ~4.8 minutes (−56 %; cautious case −44 %)**, with no reply sent without approval (see the result above).

| Per objection | Expected | Cautious |
|---|---|---|
| Manual handling | 11 min | 11 min |
| Ready draft (60 % of cases): review | 2 min | 3 min |
| Routed to a person (40 % of cases) | 9 min | 11 min |
| With triage: 0.6 × draft + 0.4 × person | 4.8 min | 6.2 min |
| **Time saved** | **6.2 min (−56 %)** | **4.8 min (−44 %)** |

| Objections per year | Hours saved per month | Hours saved per year |
|---|---|---|
| 50,000 | ~430 | ~5,200 |
| 150,000 | ~1,300 | ~15,500 |
| 300,000 | ~2,600 | ~31,000 |

*Hours = objections × 6.2 min ÷ 60 (expected case). The cautious case saves about a quarter less.*

The time moves from reading, searching and typing to cases that need judgement. Beyond time: a documented reason for every decision, same-day replies, growth without matching workload, and per-site data on what causes objections.

*Scenarios, not company data. Manual time from contact-centre surveys (10–20 min per email); review times are assumptions; 60 % ready drafts is the test result. A pilot would confirm this by measuring handling time before and after.*

## 3. How it works

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 160, "htmlLabels": true}}}%%
flowchart LR
    A["Objection<br/>form or email"] --> B["AI: Claude reads it<br/>case types, charge ref, plate,<br/>language, confidence, suspicious?"]
    B --> K{"Safety checks"}
    K -- "suspicious, unclear,<br/>missing data, duplicate,<br/>AI error" --> H["Person decides<br/>and writes the reply"]
    K -- pass --> C["Rules check each reason<br/>against permits and payments"]
    C -- "needs judgement" --> H
    C -- "cancel or uphold" --> D["Draft reply<br/>from template"]
    D --> G["Person approves,<br/>edits or rejects"]
    G --> O["Outbox and log"]
    H --> O
    classDef ai fill:#E9E3FB,stroke:#6D28D9,color:#1F2937
    classDef auto fill:#E0ECFF,stroke:#2563EB,color:#1F2937
    classDef human fill:#FDE7D3,stroke:#C2410C,color:#1F2937
    class B ai
    class A,K,C,D,O auto
    class H,G human
```

*Purple = AI, blue = automated, orange = person.* See both scenarios live in Make: [1 Triage](https://eu1.make.com/public/shared-scenario/0UJvWy3HtPR/1-triage) · [Objection outbox](https://eu1.make.com/public/shared-scenario/WzWq7Tr9Mxo/objection-outbox).

- **AI** reads and classifies, and flags text that tries to instruct it. It never decides.
- **Automation** runs checks, lookups and rules, drafts replies from templates and logs every case.
- **People** approve every reply and handle every unclear or suspicious case.

## 4. Before and after

| Before (manual) | After |
|---|---|
| Every case read and looked up by hand | Agent reviews a ready draft |
| Decisions and tone vary by agent | Same rules and templates; a reason code for every decision |
| No data on handling or outcomes | Every case logged with route and timestamps |
| Backlog grows with every new site | A new site is new data, not more reading |

## 5. Phases

| Phase | Outcome | Detail |
|---|---|---|
| 1. Define | Case types, rules, data model, targets, test plan | `docs/01_define.md` |
| 2. Data & prompt | 40 synthetic objections, mock data, prompt; first check 5 of 5 | `docs/02_templates.md`, `docs/03_extraction_check.md`, `prompts/extract_classify.md` |
| 3. Build | Two Make scenarios; 14 build tests passed | `docs/04_build_tests.md` |
| 4. Test & measure | Targets met in one tuning round; held-back run 10 of 10 | `docs/05_results.md` |
| 5. Publish & monitor | Public write-up others can rerun; first monitoring round: no drift | `README.md`, `docs/06_monitoring.md` |

## 6. Scope, lessons and next steps

**Out of scope:** real customer data, sending replies automatically (approved replies go to an outbox sheet).

**Lessons:**
- AI reads, rules decide: routing stayed right even where the AI added an extra case type.
- Confidence was the least stable part of the AI's answer; a case on the 0.80 threshold flipped once. Better as a signal than a hard switch.
- Low-code limits shaped the design, so every route was tested on its own.

**Next:** three small prompt fixes, let a confirmed lookup outweigh low confidence, monthly monitoring, a test on real anonymised objections.
