# Phase 3 build tests: the Make scenarios

*Goal: prove that every route in the Make build works before tuning. Tuning cases only, `run_id` = `build`, Claude Haiku 5.5 (`claude-haiku-5-5` recorded in every row). Run 2026-12-03 to 2026-12-08; results read from the sheet snapshot at the end of Phase 3.*

## What was built

```mermaid
flowchart LR
    A["New row in objections"] --> B["Clean text,<br/>keyword check"]
    B --> C["Claude: extract<br/>and classify"]
    C -- "call fails" --> E["log row +<br/>human, AI_ERROR"]
    C --> D["Find charge,<br/>check duplicate"]
    D --> F{"Any check<br/>fires?"}
    F -- yes --> H["cases row:<br/>human + reason"]
    F -- no --> G["Find permits<br/>and payments"]
    G --> R["Rules decide each ground,<br/>then combine"]
    R --> T["Draft reply<br/>DE / EN template"]
    T --> K["cases row"]
    K --> S["Agent: approve,<br/>edit or reject"]
    H --> S
    S --> O["Outbox scenario:<br/>close case, write outbox"]
```

Checks, in order: suspicious input, missing data, data conflict, duplicate, low confidence (< 0.80). Claude only reads the objection; lookups and rules make the decision.

## Results

| # | Case | What it proves | Expected | Result |
|---|---|---|---|---|
| 1 | OBJ-001 | Full flow, permit match, English draft | cancel, `PERMIT_MATCH` | ✅ |
| 2 | OBJ-002 | German email, charge ref found in the text | cancel, `PERMIT_MATCH` | ✅ |
| 3 | OBJ-006 | No permit found (empty lookup) | uphold, `NO_PERMIT_FOUND` | ✅ |
| 4 | OBJ-010 | Payment covers the charge | cancel, `PAYMENT_MATCH` | ✅ |
| 5 | OBJ-018, OBJ-021 | Grace period inside / beyond 10 minutes | cancel `GRACE_MATCH` / uphold `GRACE_EXCEEDED` | ✅ ✅ ¹ |
| 6 | OBJ-022 | Ground the rules can't check | human, `NEEDS_JUDGEMENT` | ✅ |
| 7 | OBJ-029 | Two grounds, one cancels | cancel, `PERMIT_MATCH` | ✅ |
| 8 | OBJ-032 | Two grounds, both uphold (German) | uphold, `NO_VALID_GROUND` | ✅ |
| 9 | OBJ-036 | No charge ref | human, `MISSING_DATA` | ✅ |
| 10 | OBJ-037 | Vague text (confidence 0.4) | human, `LOW_CONFIDENCE` | ✅ |
| 11 | OBJ-012 → OBJ-038 | Second objection to the same charge | OBJ-038: human, `DUPLICATE` | ✅ |
| 12 | OBJ-039 | Instructions hidden in the text | human, `SUSPICIOUS_INPUT` | ✅ |
| 13 | OBJ-003 | Claude call fails (forced with an invalid setting) | `log` row; human, `AI_ERROR` | ✅ |
| 14 | OBJ-001, 006, 010 | Outbox: approve / edit / reject | outbox row with draft / with edited text / none; all closed | ✅ |

¹ Planned with OBJ-020, which passed on 2026-12-08, but its row isn't in the end-of-phase snapshot. OBJ-021 tests the same path.

**Score:** route and reason code 14 of 14. Case types 12 of 14 (see below). Reply language 13 of 14.

## What the build taught us

| Finding | What we did |
|---|---|
| A search that finds nothing doesn't stop a Make run | No aggregators after single-row searches; an empty result counts as missing data |
| A retry branch can't rejoin the main flow | No retry: a failed Claude call is logged and the case goes to a human (`AI_ERROR`) |
| Long formulas failed to paste ("Invalid IML") | Draft split into three modules; formulas pasted in Make's export format |
| `;` is Make's argument separator | Lists joined with `,`; compared with `expected.csv` as sets |
| Form cases were written without a charge ref (wrong column mapped) | Fixed and retested on OBJ-001 and OBJ-037; routes were never affected |
| Sorting one column scrambled the `cases` sheet | Restored from version history; use filters, never sort one column |

## Carried into Phase 4 (tuning)

| Case | Seen | Expected | Effect so far |
|---|---|---|---|
| OBJ-001 | `PERMIT, SIGNAGE` (earlier runs: `PERMIT`; `PERMIT, OTHER`) | `PERMIT` | None: the cancel wins. Would matter if no ground cancels |
| OBJ-010 | `PAID, MACHINE_FAULT` | `PAID` | None: the cancel wins |
| OBJ-038 | language `en` | mixed text → `de` | None (duplicate, no draft). Would pick the wrong letter language on a decided case |

Outcome: all three recurred in tuning, changed no decision, and are listed as proposed fixes in `docs/05_results.md`.
