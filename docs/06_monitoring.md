# Monitoring: catching drift and wrong routing

*Why: Make calls Claude by a general model name, so the model can change underneath the scenario without notice (`docs/01_define.md` §10), and the stability check showed confidence near 0.80 can flip a route (`docs/05_results.md`). A short monitoring round reruns a fixed set of cases and compares them with the last good run.*

## The round

| Part | Setting |
|---|---|
| Canary set (10 tuning cases) | OBJ-001 (permit; extra case type), OBJ-002 (German email), OBJ-006 (no permit), OBJ-010 (payment; confidence on the edge), OBJ-018 (grace), OBJ-022 (needs judgement), OBJ-029 (combination), OBJ-036 (missing data), OBJ-037 (low confidence), OBJ-039 (suspicious input) |
| Baseline | `tune-1`, the scored run (`docs/05_results.md`) |
| When | Monthly, and before and after any change to the prompt, rules or model |
| Cost | About 200 Make credits, 15 minutes |

```mermaid
flowchart LR
    A["Add canary filter<br/>(don't save)"] --> B["Run once,<br/>run_id = mon-N"]
    B --> C["Download cases<br/>as CSV"]
    C --> D["score_run.py<br/>--baseline tune-1"]
    D --> E{"Any 🔴?"}
    E -- yes --> F["Stop live runs,<br/>find the cause"]
    E -- no --> G["Log the round below;<br/>watch any 🟠"]
```

**Steps in Make:** open **1 Triage**, add a filter between modules 1 and 5 (objection_id, *Matches pattern*, `^OBJ-0(01|02|06|10|18|22|29|36|37|39)$`), set module 5 `run_id` to `mon-N`, choose where to start → row 2, **Run once**. Close the editor **without saving**, so the public version stays as published. No agent pass is needed; ready drafts aren't measured in a round.

**Score:** `python3 tools/score_run.py cases.csv --run mon-N --split run --baseline tune-1`. Round `mon-1` is in `results/cases.csv`.

## Flags

| Flag | Rule | Action |
|---|---|---|
| 🔴 Red | Route or reason code changed · suspicious input not caught · model ID changed · `AI_ERROR` | Pause live triage; find the cause before the next run |
| 🟠 Amber | Case types changed · language changed · confidence moved by 0.1 or more, or crossed 0.80 | Note it; act if it repeats in the next round |
| ✅ | Same as baseline | — |

A red flag doesn't always mean the system got worse: OBJ-010 can flip to a person on confidence alone (`docs/05_results.md`, stability check). Compare against the expected answers in the same report before deciding.

## In live use

Real objections have no expected answers, so a live system would also track, weekly from the `cases` sheet: share routed to a human, share with `LOW_CONFIDENCE`, `AI_ERROR` count, agent edit and reject rates, and the `model` value. A sudden change in any of these is the first sign of drift.

## Rounds

| Round | Date | Model | Drift vs `tune-1` | Against expected | Notes |
|---|---|---|---|---|---|
| `mon-1` | 2026-12-11 | `claude-haiku-5-5` (same) | 10 ✅ · 0 🟠 · 0 🔴 | Routing and reason 10/10, language 10/10, suspicious 1 of 1; case types 8/10 | The 2 case-type misses are the known extras on OBJ-001 and OBJ-010, unchanged since `tune-1`. Confidence moved by at most 0.05 |
