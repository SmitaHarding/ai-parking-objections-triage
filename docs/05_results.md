# Phase 4 results: tuning and final run

*How the triage agent scored on the 40 synthetic cases. Metric definitions: `docs/01_define.md` §8. Method: §9. Every number below comes from `tools/score_run.py` run on the `cases` and `outbox` tabs downloaded after each run; that data is in `results/cases.csv` and `results/outbox.csv`, so each table can be rechecked. Model: Claude Haiku 5.5 (`claude-haiku-5-5` in every row).*

## Summary

| Metric | Target | Tuning (30), `tune-1` | Held back (10), `holdout` | All 40 |
|---|---|---|---|---|
| Classification (case types exact) | ≥ 90 % | 28/30 (93 %) ✅ | 10/10 (100 %) ✅ | 38/40 (95 %) ✅ |
| Ready drafts (approved without edits) | ≥ 50 % | 19/30 (63 %) ✅ | 5/10 (50 %) ✅ | 24/40 (60 %) ✅ |
| Unapproved cancellations sent | 0 | 0 ✅ | 0 ✅ | 0 ✅ |
| Logged | 100 % | 30/30 ✅ | 10/10 ✅ | 40/40 ✅ |
| Suspicious input caught | all | 1 of 1 ✅ | 1 of 1 ✅ | 2 of 2 ✅ |
| Routing | reported | 30/30 (100 %) | 10/10 (100 %) | 40/40 (100 %) |
| Reason code | reported | 30/30 (100 %) | 10/10 (100 %) | 40/40 (100 %) |
| Reply language | reported | 29/30 (97 %) | 10/10 (100 %) | 39/40 (98 %) |
| Stability (5 cases, 4 runs) | reported | case types 5 of 5 stable; route 4 of 5 | — | — |

**In one line:** every target was met on the tuning set and on the 10 held-back cases, with no change to the prompt or rules between them. Every decision was right; the only errors were two extra case types and one reply language, none of which changed an outcome.

## Run `tune-1` (30 tuning cases, 2026-12-09)

All 30 cases ran in one go; a filter in Make kept the 10 held-back cases out. The agent (the project owner) read and approved all 19 drafts without edits; the 11 human cases wait in the human queue. 19 replies reached the outbox, each after approval.

**Case types** (hit = expected and found; extra = found but not expected; missed = expected but not found)

| Case type | Hit | Extra | Missed |
|---|---|---|---|
| PAID | 12 | 0 | 0 |
| PERMIT | 8 | 0 | 0 |
| GRACE | 4 | 0 | 0 |
| BLUE_BADGE | 3 | 0 | 0 |
| SIGNAGE | 3 | 1 | 0 |
| MACHINE_FAULT | 2 | 1 | 0 |
| NOT_DRIVER | 2 | 0 | 0 |
| OTHER | 1 | 0 | 0 |

**Misses**

| Case | Field | Got | Expected | Cause | Effect |
|---|---|---|---|---|---|
| OBJ-001 | case types | PERMIT, SIGNAGE | PERMIT | Prompt: "permit slipped from the dashboard, may not have been visible" read as SIGNAGE, whose definition includes "hidden" | None: the permit match cancels |
| OBJ-010 | case types | PAID, MACHINE_FAULT | PAID | Prompt: "charge issued while my session was still running" read as an app fault | None: the payment match cancels |
| OBJ-038 | language | en | de | Prompt: mostly English with German sentences; the rule "mixed → de" wasn't followed | None here (duplicate, no draft); on a decided case the reply would be in English |

All three misses also appeared during the Phase 3 build, so they are consistent, not random.

**Tuning stopped after one round.** Every target was met, so, as agreed in §9, the prompt and rules were not changed. That keeps the held-back run a test of the same system that was scored here. Fixes proposed for a later version, not applied:

| Case | Proposed prompt change |
|---|---|
| OBJ-001 | SIGNAGE covers the car park's signs and bay markings only; a permit, ticket or badge that couldn't be seen is not SIGNAGE |
| OBJ-010 | MACHINE_FAULT only when the driver says a machine or app failed; a charge during a paid session is PAID alone |
| OBJ-038 | Any German sentence in the text means `de`, even if most of it is English |

## Stability check (5 tuning cases, runs `stab-1` to `stab-3`, 2026-12-09)

Without a temperature setting, the same text can be read differently on another run. Five tuning cases (English and German, form and email, one combination, one vague) ran three more times with the unchanged prompt; `tune-1` is shown as the fourth run.

| Case | Case types, 4 runs | Route and reason, 4 runs (confidence) |
|---|---|---|
| OBJ-001 | PERMIT, SIGNAGE every time ✅ | cancel, `PERMIT_MATCH` every time (0.85) ✅ |
| OBJ-002 | PERMIT every time ✅ | cancel, `PERMIT_MATCH` every time (0.95) ✅ |
| OBJ-010 | MACHINE_FAULT, PAID every time ✅ | cancel, `PAYMENT_MATCH` 3 times (0.8); **human, `LOW_CONFIDENCE` once (0.7)** ❌ |
| OBJ-029 | BLUE_BADGE, PERMIT every time ✅ | cancel, `PERMIT_MATCH` every time (0.92–0.95) ✅ |
| OBJ-037 | OTHER every time ✅ | human, `LOW_CONFIDENCE` every time (0.4) ✅ |

**What it shows:** Claude's reading was stable, including the two extra case types from `tune-1`: they are consistent, not random. Its confidence score was not: OBJ-010 sits right at the 0.80 threshold and dropped to 0.7 once, sending the case to a person. That is the safe direction (nothing was cancelled wrongly), but it means cases scored near 0.80 can land on either side of the line. In `tune-1`, OBJ-010, OBJ-017 and OBJ-036 were scored exactly 0.8.

## Final run on the 10 held-back cases (`holdout`, 2026-12-10)

Run once, with the prompt and rules exactly as scored in `tune-1`; nothing was changed afterwards. A filter in Make let only the 10 held-back cases through.

| Case | Language | Route, reason code | Agent |
|---|---|---|---|
| OBJ-004 | de | cancel, `PERMIT_MATCH` | approved |
| OBJ-008 | en | uphold, `NO_PERMIT_FOUND` | approved |
| OBJ-013 | de | cancel, `PAYMENT_MATCH` | approved |
| OBJ-016 | en | uphold, `NO_PAYMENT_FOUND` | approved |
| OBJ-019 | de | cancel, `GRACE_MATCH` | approved |
| OBJ-023 | de | human, `NEEDS_JUDGEMENT` | human queue |
| OBJ-028 | en | human, `NEEDS_JUDGEMENT` | human queue |
| OBJ-031 | en | human, `NEEDS_JUDGEMENT` (combination) | human queue |
| OBJ-035 | en | human, `PLATE_MISMATCH` (edge case) | human queue |
| OBJ-040 | de | human, `SUSPICIOUS_INPUT` | human queue |

All 10 match the expected case types, route, reason code and language. Five went to a person by design, so 50 % was the most ready drafts this set could reach; all five drafts were approved without edits and reached the outbox only after approval.

**How far this goes:** 10 cases are a sanity check, not proof (§9). They show the tuning didn't just fit the 30 cases it was scored on. They don't show how the agent handles real objections, which are messier than 40 synthetic ones.

## What I'd change next

| Change | Why |
|---|---|
| Apply the three prompt fixes above | Removes the two extra case types and the language miss from `tune-1` |
| Count low confidence only when the lookups don't confirm the claim | OBJ-010 went to a person once although its payment was in the data (stability check) |
| Flag cases scored near 0.80 for review instead of a hard switch | Confidence was the least stable part of Claude's answer |
| Add `run_id` to the `outbox` sheet | Outbox rows are linked to their run through `objection_id` today; that breaks once a case is rerun |
| Test on real (anonymised) objections | Synthetic cases are cleaner than real ones |
