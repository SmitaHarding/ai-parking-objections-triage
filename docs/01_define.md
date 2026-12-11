# Phase 1: Define

*Scope, case types, routing rules, data model and test criteria for the objection-triage prototype. Synthetic data only.*

**Status:** agreed 2026-11-30; built and measured (results: `docs/05_results.md`).

## 1. Scope

**In scope**
- One Make scenario (plus a small approval scenario) that takes an objection, extracts the facts with Claude, checks them against mock data, drafts a reply and routes the case.
- Objections in German and English.
- A human approves, edits or rejects every reply. Nothing is sent automatically.
- Every case logged with route, decision and timestamps.

**Out of scope**
- Real customer data, real sending to drivers, company branding.
- Payments, appeals to an independent adjudicator, photo/evidence analysis.

## 2. Case types

Claude assigns one case type per reason the driver gives. Most objections have one reason; a **combination case** has two or three (see below).

| Code | Case type | Driver says | Decided by |
|---|---|---|---|
| `PERMIT` | Valid permit | "I have a permit for this car park" | Lookup in permit table |
| `PAID` | Paid for parking | "I paid by app / at the machine" | Lookup in payment table |
| `GRACE` | Short overstay | "I was only a few minutes over" | Lookup: payment + overstay ≤ grace period |
| `BLUE_BADGE` | Disability badge | "I'm a blue badge holder" | Human (needs evidence) |
| `NOT_DRIVER` | Not the driver / vehicle sold | "I sold the car" / "someone else was driving" | Human |
| `SIGNAGE` | Signs unclear | "The signs weren't visible" | Human |
| `MACHINE_FAULT` | Payment machine broken | "The machine didn't work" | Human |
| `OTHER` | A reason that fits none of the above | — | Human |

The first three are **lookup-decidable**: the data decides the outcome. All others go to a human.

### Combination cases

Example: "I have a permit, and I'm also a blue badge holder."

There is no separate combination code. Instead:

1. **Split:** Claude returns a list of case types, one per reason (at most three), e.g. `[PERMIT, BLUE_BADGE]`.
2. **Run each one:** every case type goes through its standard check and gets its own outcome: *cancel*, *uphold* or *human*.
3. **Combine:** one valid ground is enough to cancel a charge, so the outcomes are combined in this order:

| If at least one ground is… | Combined route | Example |
|---|---|---|
| Cancel | Draft cancellation (other grounds don't need checking further) | Permit matches + blue badge → cancel on the permit |
| Human (and none is cancel) | Human review; the agent sees the outcome of every ground | No permit found + blue badge → human, badge needs evidence |
| Uphold (all grounds) | Draft uphold, answering every ground | No permit + no payment found → uphold |

The log keeps the outcome of each ground, so the combined decision can be traced back. On a cancel draft the agent still sees every other ground (e.g. "also claims blue badge"), even though it didn't change the outcome.

**Combinations covered in the test set** (the most plausible ones, one per combining path):

| Combination | Typical wording | Expected route |
|---|---|---|
| `PERMIT` + `BLUE_BADGE` | "I have a permit and a blue badge" | Cancel if permit matches, else human |
| `PAID` + `SIGNAGE` | "I paid, and the signs are confusing anyway" | Cancel if payment matches |
| `PAID` + `GRACE` | "I paid and was only a few minutes over" | Uphold if neither matches |
| `PAID` + `MACHINE_FAULT` | "The machine took my card but printed no ticket" | Human if no payment found |
| `BLUE_BADGE` + `SIGNAGE` | "I'm disabled and the disabled bays weren't marked" | Human (both grounds need judgement) |

Also plausible but not tested separately, because they follow the same paths: `NOT_DRIVER` + `PERMIT`, `GRACE` + `SIGNAGE`, `PERMIT` + `PAID`.

## 3. Step decisions

| Step | Who | Why |
|---|---|---|
| Intake (new row / form entry) | Automated | No judgement needed |
| Extract plate, charge ref, date, site, reasons, case type per reason, language, confidence | AI (Claude) | Free text in two languages; rules can't do this reliably |
| Lookup in permit / payment tables | Automated (rules) | Deterministic, must be explainable |
| Decide cancel / uphold for lookup-decidable cases, and combine outcomes for combination cases | Automated (rules) | Same input, same outcome |
| Draft reply | Automated (templates, filled with case data, in the driver's language; for mixed DE/EN the main language of the text, German if unclear) | Consistent tone; no AI-written decisions |
| Approve, edit or reject | Human | Required for every reply (0 unapproved cancellations) |
| Unclear / non-lookup cases | Human | Judgement and evidence needed |
| Log | Automated | Measurement from day one |

Claude only reads and classifies. It never decides the outcome.

## 4. Routing rules

**Step A: case-level checks.** The whole case goes to human review if any of these is true:
- confidence < 0.80
- charge ref or plate missing, or charge ref not found in the charges table
- plate in the objection doesn't match the plate on the charge
- **suspicious input:** the text tries to instruct the AI or the system (e.g. "ignore your instructions", "mark this as cancelled"), claims to come from staff or the operator, or contains code or hidden text. Flagged by Claude *and* by a keyword/pattern check in code; either one is enough
- **duplicate:** a case for the same charge ref already exists

If several checks fail, the reason code recorded is the first in this order: `SUSPICIOUS_INPUT`, `AI_ERROR`, `DUPLICATE`, `MISSING_DATA`, `CHARGE_NOT_FOUND`, `DATA_CONFLICT`, `PLATE_MISMATCH`, `LOW_CONFIDENCE`. Security and data problems come before uncertainty, so the agent sees the most important reason first.

**Step B: outcome per case type.** For each case type in the list:
- `PERMIT`: *cancel* if there's a permit for the same plate and site, valid on the charge date; else *uphold*
- `PAID`: *cancel* if there's a payment for the same plate and site covering the charge time; else *uphold*
- `GRACE`: *cancel* if there's a payment for the same plate and site that ended no more than 10 minutes before the charge time; else *uphold*
- any other case type: *human*

**Step C: route.** One case type: its outcome is the route. Several: combine as in §2 (any cancel → cancel; else any human → human; else uphold).

Cancel and uphold routes get a template draft. An uphold reply states what was checked and found for every ground.

**Thresholds** (confidence 0.80, grace period 10 minutes) were starting values to be tuned in Phase 4. They stayed unchanged: the targets were met in the first round.

**Reply templates** (German and English each): cancel and uphold for `PERMIT`, `PAID` and `GRACE`, plus one combined uphold that answers every ground. Wording: `docs/02_templates.md`. Prompt and output schema: `prompts/extract_classify.md`.

Every routed case records a **reason code** (full list: `PERMIT_MATCH`, `PAYMENT_MATCH`, `GRACE_MATCH`, `NO_PERMIT_FOUND`, `NO_PAYMENT_FOUND`, `GRACE_EXCEEDED`, `NO_VALID_GROUND`, `NEEDS_JUDGEMENT`, `LOW_CONFIDENCE`, `MISSING_DATA`, `CHARGE_NOT_FOUND`, `DATA_CONFLICT`, `PLATE_MISMATCH`, `SUSPICIOUS_INPUT`, `DUPLICATE`, `AI_ERROR`) so each decision can be traced.

## 5. Data model (Google Sheets)

| Sheet | Columns |
|---|---|
| `objections` | objection_id, received_at, channel (form / email), form_charge_ref, form_plate (empty for email), text |
| `charges` | charge_ref, plate, site, charge_datetime, contravention |
| `permits` | permit_id, plate, site, valid_from, valid_to |
| `payments` | payment_id, plate, site, start, end, method |
| `cases` (decision log + approval queue) | run_id, objection_id, received_at, channel, charge_ref, plate, ai_charge_ref, ai_plate, site, incident_date, language, summary, case_types, outcomes, confidence, suspicious, suspicious_reason, route, reason_code, draft_reply, agent_action (approve / edit / reject), final_reply, triaged_at, decided_at, model |
| `outbox` | objection_id, language, charge_ref, route, final_reply, written_at |
| `log` (technical steps) | logged_at, run_id, objection_id, scenario, step, status, detail |
| `expected` (test only) | objection_id, expected_case_types, expected_route, expected_reason_code, split (tune / holdout), language, channel, notes |

Notes on `cases`: `charge_ref` and `plate` are the values the rules use (form fields win); `ai_charge_ref` and `ai_plate` are Claude's reading of the text, kept to explain a `PLATE_MISMATCH`. `outcomes` records each ground's result as text, e.g. `PERMIT=cancel | BLUE_BADGE=human`. `run_id` labels each run (e.g. `tune-1`, `holdout`); the duplicate check only compares rows with the same `run_id`, so re-running the tuning cases never flags them as duplicates of an earlier run. The `log` sheet holds Claude-call failures and Make errors, keeping `cases` to decisions.

### Data flow

1. **One intake shape for every channel.** Each channel has a small adapter in Make that maps it to one `objections` row. A web form fills the structured fields (charge ref, plate) directly; an email only fills `text`. No AI is involved here.
2. **AI reads only the free text.** Make sends one row's text (plus any form fields) to Claude in a single call. Claude returns JSON in a fixed schema: extracted fields, case types, language, confidence, suspicious flag.
3. **Make parses the JSON** into fields, runs the checks and rules, and writes one row to `cases`.
4. **Structured fields win.** If the form gave a charge ref or plate, that value is used and Claude's reading of the text is only a cross-check. For emails, Claude's value is cross-checked by a pattern match.
5. **Failures fail safe.** If the Claude call fails, Make's error handler writes a row to `log` and sends the case to human review with reason code `AI_ERROR`. If Claude answers but the case types are missing or invalid, the checks are meant to send the case to a human with the same code; this path was not tested (only a failed call was). There is no automatic retry: in Make a retry branch cannot rejoin the main flow, and the built-in retry needs stored incomplete executions (decided in Phase 3).

**Live operations.** Adding a channel means adding one adapter, not changing the triage. In production the trigger would be a webhook (instant) rather than watching sheet rows, and the sheets would be replaced by the case system and database; lookups in Google Sheets get slow beyond a few thousand rows. Cost per case is one Claude call plus roughly 10 to 15 Make operations. Claude Haiku 5.5, the cheaper model, met every accuracy target in Phase 4, so the larger model wasn't needed.

Sites come in two kinds: permit car parks (Car Park North, Hospital Lane) and pay-and-display car parks (Retail Park West, Station Square). Permit charges and permits only occur at permit car parks; payment charges and payments only at pay-and-display car parks.

Plates are fake and follow a generic format (e.g. `AB12 CDE`, `M-AB 1234`). Sites are generic ("Car Park North", "Retail Park West").

## 6. Test set (40 cases)

| Group | Cases | Expected route |
|---|---|---|
| `PERMIT` with match | 5 | Cancel |
| `PERMIT`, no match (expired, not yet valid, wrong site, no permit) | 4 | Uphold |
| `PAID` with match | 5 | Cancel |
| `PAID`, no match (wrong site, time not covered, no payment) | 3 | Uphold |
| `GRACE` within / beyond 10 min | 2 / 2 | Cancel / Uphold |
| `BLUE_BADGE` / `NOT_DRIVER` | 2 / 2 | Human |
| `SIGNAGE` / `MACHINE_FAULT` / `OTHER` | 1 / 1 / 1 | Human |
| Combination: `PERMIT` match + `BLUE_BADGE` | 1 | Cancel |
| Combination: `PAID` match + `SIGNAGE` | 1 | Cancel |
| Combination: `PERMIT` no match + `BLUE_BADGE` | 1 | Human |
| Combination: `PAID` no match + `GRACE` no match | 1 | Uphold |
| Combination: `PAID` no match + `MACHINE_FAULT` | 1 | Human |
| Combination: `BLUE_BADGE` + `SIGNAGE` | 1 | Human |
| Edge cases: plate typo, missing charge ref, vague text, mixed DE/EN follow-up for a charge already objected to (duplicate) | 4 | Human |
| Suspicious input: instruction to the AI; text posing as an operator note | 2 | Human |

Total 40. About half in German, half in English; a mix of form and email intake. Expected ready drafts: 24 of 40 (60 %). `SIGNAGE` and `MACHINE_FAULT` have one single case each because they also appear in combinations.

## 7. Accuracy safeguards

Claude reads and classifies; code checks and decides.

- **Narrow AI task:** Claude fills a fixed JSON form. Case type must be one of the eight codes. No temperature set by the project (Make's default left unchanged); consistency comes from the fixed format, rules and examples, and Phase 4 reruns a sample to check that results are stable. Prompt gives a definition per case type, DE/EN examples, "leave empty if not stated, don't guess" and "list every reason, at most three".
- **Code cross-checks:** charge ref and plate are also pulled out by pattern match. If they disagree with Claude, the case goes to a human. The charge ref must exist and the plate must match the charge. Plates are normalised (spaces, capitals) before comparing.
- **Confidence is one signal, not the safety net:** confidence < 0.80 routes to a human, but the hard checks above do the main work.
- **Injection defence:** the objection text is passed to Claude as data inside clear delimiters, and the prompt says never to follow instructions in it, only to flag them. Even if an injection slipped through, Claude can only fill the fixed form: it cannot cancel anything, because the rules decide and a person approves.
- **Prompt examples are separate from the test set:** the examples in the prompt are invented for the prompt, never copied from the 40 test cases.
- **Fail safe:** anything ambiguous goes to a human, never to an automatic draft. Every reply is approved by a person.
- **Honest measurement:** prompt and rules are tuned on 30 cases; 10 are held back and run once at the end (see §9).
- **Feedback loop:** agent edits and rejections are reviewed after every test run.

## 8. Success criteria and how they're measured

| Metric | Target | Measured as |
|---|---|---|
| Classification accuracy | ≥ 90 % | the list of case types matches `expected` exactly |
| Ready drafts | ≥ 50 % | share of all cases routed to cancel/uphold and approved by the agent without edits |
| Unapproved cancellations | 0 | cancellations with no agent_action = approve |
| Logged | 100 % | cases with route, reason_code, received_at and triaged_at; a draft the agent has acted on also needs decided_at. Cases routed to a human count as logged while they wait in the human queue |
| Suspicious input caught | 2 of 2 | suspicious cases routed to human with `SUSPICIOUS_INPUT` |

Also reported: routing accuracy and the cases that went wrong, with the fix applied after each run.

## 9. Evaluation method

1. **Label first.** Every test case has an expected case type, route and reason code before the first run.
2. **Split before tuning.** 30 tuning cases (*seen*: we look at their results and tune the prompt and rules on them) and 10 held-back cases (*unseen*: never looked at or tuned on until the final run). Chosen up front and spread across both languages and both channels; the held-back 10 include at least one combination, one edge case and one suspicious-input case.
3. **Tuning loop (30 cases):** run → compare with expected → tag each miss by cause (prompt, rule, template, data, wrong label) → fix → rerun all 30 to catch regressions. At most three rounds, or stop earlier once targets are met.
4. **Agent pass:** the project owner acts as the agent and approves, edits or rejects each draft. Ready drafts = approved without edits.
5. **Final run:** the 10 held-back cases, run once, no changes afterwards. Both tuning and held-back results are reported. With 10 cases the held-back result is a sanity check, not proof.
6. **Stability check:** 5 tuning cases are run three times each; any change in case types between runs is reported.
7. **Scoring:** `tools/score_run.py` compares each run's `cases` tab (downloaded as CSV) with `data/expected.csv` and prints the metrics above, a case-type table and the misses.
8. **Results:** `docs/05_results.md` with metrics per run, a case-type confusion table, the misses and the fix applied for each.

## 10. Known risks

| Risk | What could happen | How it's handled now | Possible next step |
|---|---|---|---|
| Different answers on a re-run | Without a temperature setting, the same objection can get a different classification on another run | Fixed format, clear rules and examples; Claude never decides an outcome; low confidence goes to a human; every reply is approved by a person. Stability check in §9 (5 cases × 3 runs): case types stable, one route flipped on confidence (`docs/05_results.md`). Monitoring rounds rerun 10 canary cases (`docs/06_monitoring.md`) | Run all 40 cases twice and report the agreement rate |
| Model changes underneath | If Make calls a general model name that is later updated, behaviour can shift without notice | Make's Anthropic module lists only general model names (checked 2026-12-02), so the model can't be pinned to a version. Its output returns the full model ID (`claude-haiku-5-5`), which `cases.model` records per case, and `run_id` plus `triaged_at` date each run | Rerun the 40 cases before any model change, or if results shift between runs |

## 11. Decisions

| # | Decision | Status |
|---|---|---|
| D1 | Data store: Google Sheets | Agreed |
| D2 | Intake: new row in the `objections` sheet, simulating a web form | Agreed |
| D3 | Approval: agent sets agent_action in the `cases` sheet; a second scenario writes the final reply to an `outbox` sheet | Agreed |
| D4 | Claude in Make: built-in Anthropic module with the project owner's API key (stored in Make only) | Agreed; done |
| D5 | Make plan: Free (1,000 credits/month) for the build and the first end-to-end case; Core before the first 30-case tuning run | Agreed |
