# Make scenarios

The automation runs as two Make scenarios. Both are public: open them in Make to see every module, filter and formula (no account needed to view).

| Scenario | Live in Make | Blueprint | Screenshot |
|---|---|---|---|
| **1 Triage**: reads the objection with Claude, runs the checks and rules, drafts the reply | [Open in Make](https://eu1.make.com/public/shared-scenario/0UJvWy3HtPR/1-triage) | [`triage.blueprint.json`](triage.blueprint.json) | [`triage.png`](triage.png) |
| **Objection outbox**: closes the cases an agent approved, edited or rejected, and writes approved replies to the outbox | [Open in Make](https://eu1.make.com/public/shared-scenario/WzWq7Tr9Mxo/objection-outbox) | [`outbox.blueprint.json`](outbox.blueprint.json) | [`outbox.png`](outbox.png) |

![1 Triage scenario in Make](triage.png)

![Objection outbox scenario in Make](outbox.png)

## Import them into your own Make account

1. Prepare the Google Sheet as described in the main [README](../README.md#try-it).
2. In Make, create a new scenario → **⋯** → **Import Blueprint** → choose a `.blueprint.json` file from this folder. Or open a live link above and copy the scenario.
3. Connect your own Google and Anthropic accounts, and pick your sheet in every Google Sheets module. The blueprints hold the placeholder `YOUR_SPREADSHEET_ID` and no connection details.

The blueprints match the scenarios that produced the results in [`docs/05_results.md`](../docs/05_results.md), except that the filter used to pick test cases was removed and `run_id` is set to `run-1`.
