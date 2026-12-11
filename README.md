# AI objection triage for parking charges

A Make automation that reads drivers' objections to parking charges (English and German), checks them against permit and payment data, drafts a reply and sends each case to the right queue. Claude reads; rules decide; a person approves every reply.

**Status:** built and measured on 40 synthetic cases. Every target met, including on 10 cases held back until the end.

▶ **See it live in Make** (no account needed): [1 Triage](https://eu1.make.com/public/shared-scenario/0UJvWy3HtPR/1-triage) · [Objection outbox](https://eu1.make.com/public/shared-scenario/WzWq7Tr9Mxo/objection-outbox)

## Why

Objections are high-volume and repetitive, and most are settled by a simple data lookup: was there a valid permit, was the parking paid? Agents spend their time reading, searching and typing instead of judging the hard cases. The goal is to cut that manual handling while keeping every decision explainable and approved by a person.

## How it works

```mermaid
flowchart LR
    A["Objection<br/>(form or email)"] --> C["Claude reads it:<br/>case types, charge ref,<br/>plate, language, confidence"]
    C --> K{"Safety checks"}
    K -- "suspicious, unclear,<br/>missing or conflicting data,<br/>duplicate, AI error" --> H["Human queue"]
    K -- pass --> L["Look up permits<br/>and payments"]
    L --> R["Rules decide:<br/>cancel / uphold / human"]
    R --> D["Draft reply<br/>from template"]
    D --> P["Agent approves,<br/>edits or rejects"]
    P --> O["Outbox"]
```

- **Claude only fills a fixed form.** It never decides an outcome. Lookups and written rules do, so every decision has a reason code.
- **Anything doubtful goes to a person:** hidden instructions in the text, missing or conflicting data, duplicates, low confidence, or a failed AI call.
- **Nothing leaves without approval.** Replies reach the outbox only after an agent approves or edits them.

## Results

| Metric | Target | Tuning (30) | Held back (10) | All 40 |
|---|---|---|---|---|
| Case types classified exactly | ≥ 90 % | 93 % | 100 % | 95 % |
| Ready drafts (approved without edits) | ≥ 50 % | 63 % | 50 % | 60 % |
| Correct route and reason code | reported | 100 % | 100 % | 100 % |
| Cancellations sent without approval | 0 | 0 | 0 | 0 |
| Suspicious input sent to a person | all | 1 of 1 | 1 of 1 | 2 of 2 |

The prompt and rules were tuned on 30 cases and frozen before the 10 held-back cases ran. Details, misses, a stability check and what I'd change next: [`docs/05_results.md`](docs/05_results.md). The raw run data is in [`results/`](results/); recheck any number with `python3 tools/score_run.py results/cases.csv --run tune-1 --outbox results/outbox.csv` (or `--run holdout --split holdout`).

## Try it

**See the scenarios in Make** (no account needed to view):
- [1 Triage](https://eu1.make.com/public/shared-scenario/0UJvWy3HtPR/1-triage)
- [Objection outbox](https://eu1.make.com/public/shared-scenario/WzWq7Tr9Mxo/objection-outbox)

**Run it yourself:**
1. Create a Google Sheet with tabs `objections`, `charges`, `permits`, `payments` (import the CSVs from [`data/`](data/)) and empty tabs `cases`, `outbox`, `log` (headers in [`docs/01_define.md`](docs/01_define.md) §5).
2. In Make, import [`make/triage.blueprint.json`](make/triage.blueprint.json) and [`make/outbox.blueprint.json`](make/outbox.blueprint.json) (or copy them from the public links), connect your own Google and Anthropic accounts, and pick your sheet in every Google Sheets module.
3. Run **1 Triage** once, set `agent_action` in `cases`, then run **Objection outbox**.
4. Download the `cases` and `outbox` tabs as CSV and score the run: `python3 tools/score_run.py cases.csv --run run-1 --split all --outbox outbox.csv`

## What's in the repo

| Path | What |
|---|---|
| [`Project_Brief_AI_Objection_Triage.md`](Project_Brief_AI_Objection_Triage.md) | Goal, targets, as-is and to-be process |
| [`docs/01_define.md`](docs/01_define.md) | Case types, routing rules, data model, safeguards, evaluation method |
| [`docs/02_templates.md`](docs/02_templates.md) | Reply templates in German and English |
| [`docs/03_extraction_check.md`](docs/03_extraction_check.md) | First prompt check on 5 cases |
| [`docs/04_build_tests.md`](docs/04_build_tests.md) | Build tests and what the build taught us |
| [`docs/05_results.md`](docs/05_results.md) | Measured results |
| [`docs/06_monitoring.md`](docs/06_monitoring.md) | Monitoring rounds to catch drift and wrong routing |
| [`prompts/extract_classify.md`](prompts/extract_classify.md) | The Claude prompt and output schema |
| [`data/`](data/) | 40 synthetic objections, mock charges, permits and payments, expected answers |
| [`results/`](results/) | Raw output of every measured run (`cases.csv`: 65 rows; `outbox.csv`: 24 rows) |
| [`make/`](make/) | Live Make links, blueprints (personal connection details removed) and screenshots |
| [`tools/score_run.py`](tools/score_run.py) | Scores a run against the expected answers; flags drift against a baseline run |
| [`tools/check_docs.py`](tools/check_docs.py) | Checks that docs, prompt and data agree; skips the checks that need private working notes |

## Built with

Make (Google Sheets, Anthropic Claude modules), Claude Haiku 5.5, Python for scoring. All data is synthetic: no real drivers, plates or charges.
