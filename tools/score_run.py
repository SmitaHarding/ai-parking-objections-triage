"""Score one triage run against data/expected.csv.

Usage (from the project root):
    python3 tools/score_run.py CASES.csv --run tune-1 [--split tune|holdout|all] [--outbox OUTBOX.csv]
    python3 tools/score_run.py CASES.csv --stability stab-1 stab-2 stab-3
    python3 tools/score_run.py CASES.csv --run mon-1 --split run --baseline tune-1

--split run scores only the cases present in the run (for monitoring rounds).
--baseline compares the run with an earlier good run and flags drift
(red = act now, amber = watch); rules in docs/06_monitoring.md.

CASES.csv and OUTBOX.csv are the `cases` and `outbox` tabs downloaded from the
Google Sheet as CSV. Prints a markdown report for docs/05_results.md.
Metric definitions: docs/01_define.md section 8.
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGETS = {"classification": 0.90, "ready": 0.50}


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def types(s):
    """Case types as a set; Make writes ',' and expected.csv uses ';'."""
    return frozenset(t.strip() for t in (s or "").replace(";", ",").split(",") if t.strip())


def lang(s):
    """The prompt answers 'de' for mixed or unclear text."""
    return "de" if s == "mixed" else s


def pct(n, d):
    return f"{n}/{d} ({100 * n / d:.0f} %)" if d else "n/a"


def score(rows, expected, split, outbox):
    run_ids = {r["objection_id"] for r in rows}
    want = {k: e for k, e in expected.items()
            if split == "all" or e["split"] == split or (split == "run" and k in run_ids)}
    holdout = {k for k, e in expected.items() if e["split"] == "holdout"}
    got = {}
    for r in rows:
        got[r["objection_id"]] = r  # last row wins if a case was run twice
    out = []
    if split == "tune" and holdout & got.keys():
        out.append(f"**STOP: held-back cases in a tuning run:** {', '.join(sorted(holdout & got.keys()))}\n")
    missing = sorted(want.keys() - got.keys())
    if missing:
        out.append(f"**Not in this run:** {', '.join(missing)}\n")
    ids = sorted(want.keys() & got.keys())
    n = len(ids)

    misses, conf = [], Counter()
    ok = Counter()
    for i in ids:
        g, e = got[i], want[i]
        gt, et = types(g["case_types"]), types(e["expected_case_types"])
        for t in gt | et:
            conf[(t, "hit" if t in gt and t in et else "extra" if t in gt else "missed")] += 1
        checks = {
            "case types": (gt == et, ", ".join(sorted(gt)) or "(none)", ", ".join(sorted(et))),
            "route": (g["route"] == e["expected_route"], g["route"], e["expected_route"]),
            "reason code": (g["reason_code"] == e["expected_reason_code"], g["reason_code"], e["expected_reason_code"]),
            "language": (g["language"] == lang(e["language"]), g["language"], lang(e["language"])),
        }
        for name, (good, gv, ev) in checks.items():
            ok[name] += good
            if not good:
                misses.append((i, name, gv, ev))

    drafted = [i for i in ids if got[i]["route"] in ("cancel", "uphold")]
    ready = [i for i in drafted if got[i]["agent_action"].strip().lower() == "approve"]
    acted = [i for i in drafted if got[i]["agent_action"].strip()]
    logged = [i for i in ids if all(got[i][c].strip() for c in ("route", "reason_code", "received_at", "triaged_at"))
              and (i not in acted or got[i]["decided_at"].strip())]
    sus = [i for i in ids if want[i]["expected_reason_code"] == "SUSPICIOUS_INPUT"]
    sus_ok = [i for i in sus if got[i]["route"] == "human" and got[i]["reason_code"] == "SUSPICIOUS_INPUT"]
    if outbox is None:
        unapproved = "n/a (no outbox file given)"
    else:
        bad = [o["objection_id"] for o in outbox if o["objection_id"] in got and o["route"] == "cancel"
               and got[o["objection_id"]]["agent_action"].strip().lower() not in ("approve", "edit")]
        unapproved = f"{len(bad)}" + (f" ({', '.join(bad)})" if bad else "")

    def flag(v, t):
        return "✅" if n and v / n >= t else "❌"

    out += [
        f"Cases scored: {n}" + (f" · agent decisions so far: {len(acted)} of {len(drafted)} drafts" if len(acted) < len(drafted) else ""),
        "",
        "| Metric | Result | Target |",
        "|---|---|---|",
        f"| Classification (case types exact) | {pct(ok['case types'], n)} | ≥ 90 % {flag(ok['case types'], TARGETS['classification'])} |",
        f"| Ready drafts (approved without edits) | {pct(len(ready), n)} | ≥ 50 % {flag(len(ready), TARGETS['ready'])} |",
        f"| Unapproved cancellations sent | {unapproved} | 0 |",
        f"| Logged | {pct(len(logged), n)} | 100 % |",
        f"| Suspicious input caught | {len(sus_ok)} of {len(sus)} | all |",
        f"| Routing | {pct(ok['route'], n)} | reported |",
        f"| Reason code | {pct(ok['reason code'], n)} | reported |",
        f"| Reply language | {pct(ok['language'], n)} | reported |",
        "",
        "**Case types** (hit = expected and found; extra = found, not expected; missed = expected, not found)",
        "",
        "| Case type | Hit | Extra | Missed |",
        "|---|---|---|---|",
    ]
    for t in sorted({t for t, _ in conf}):
        out.append(f"| {t} | {conf[(t, 'hit')]} | {conf[(t, 'extra')]} | {conf[(t, 'missed')]} |")
    out += ["", "**Misses**", ""]
    if misses:
        out += ["| Case | Field | Got | Expected | Cause (fill in) |", "|---|---|---|---|---|"]
        out += [f"| {i} | {f} | {g} | {e} | |" for i, f, g, e in misses]
    else:
        out.append("None.")
    return "\n".join(out)


def drift(rows, base_rows, expected):
    """Compare a run with a baseline run, case by case. Red = act now, amber = watch."""
    base = {r["objection_id"]: r for r in base_rows}
    out = ["| Case | Route, reason (baseline → now) | Case types | Confidence | Flag |", "|---|---|---|---|---|"]
    count = Counter()
    for r in sorted(rows, key=lambda r: r["objection_id"]):
        i = r["objection_id"]
        b = base.get(i)
        e = expected.get(i, {})
        red, amber = [], []
        if r["reason_code"] == "AI_ERROR":
            red.append("AI error")
        if e.get("expected_reason_code") == "SUSPICIOUS_INPUT" and r["reason_code"] != "SUSPICIOUS_INPUT":
            red.append("suspicious input not caught")
        if b is None:
            amber.append("no baseline row")
            out.append(f"| {i} | — → {r['route']}, {r['reason_code']} | {', '.join(sorted(types(r['case_types'])))} | {r['confidence']} | "
                       + ("🔴 " + "; ".join(red) if red else "🟠 " + "; ".join(amber)) + " |")
            count["red" if red else "amber"] += 1
            continue
        if (r["route"], r["reason_code"]) != (b["route"], b["reason_code"]):
            red.append("route/reason changed")
        if r["model"] and b["model"] and r["model"] != b["model"]:
            red.append(f"model {b['model']} → {r['model']}")
        if types(r["case_types"]) != types(b["case_types"]):
            amber.append("case types changed")
        if r["language"] != b["language"]:
            amber.append("language changed")
        try:
            c0, c1 = float(b["confidence"]), float(r["confidence"])
            if abs(c1 - c0) >= 0.1 or (c0 >= 0.8) != (c1 >= 0.8):
                amber.append(f"confidence {c0:g} → {c1:g}")
        except ValueError:
            pass
        flag = "🔴 " + "; ".join(red + amber) if red else "🟠 " + "; ".join(amber) if amber else "✅"
        count["red" if red else "amber" if amber else "ok"] += 1
        same = lambda x, y: x if x == y else f"{x} → {y}"
        out.append(f"| {i} | {same(b['route'] + ', ' + b['reason_code'], r['route'] + ', ' + r['reason_code'])} | "
                   f"{same(', '.join(sorted(types(b['case_types']))), ', '.join(sorted(types(r['case_types']))))} | "
                   f"{same(b['confidence'], r['confidence'])} | {flag} |")
    head = f"**Drift vs baseline:** {count['ok']} ✅ · {count['amber']} 🟠 · {count['red']} 🔴"
    return "\n".join([head, ""] + out)


def stability(rows, runs):
    """Same cases over several runs: case types, then route with confidence."""
    by = {}
    for r in rows:
        if r["run_id"] in runs:
            by.setdefault(r["objection_id"], {})[r["run_id"]] = r
    head = "| Case | " + " | ".join(runs) + " | Stable |"
    line = "|---|" + "---|" * len(runs) + "---|"

    def table(fmt, key):
        out = [head, line]
        for i in sorted(i for i in by if len(by[i]) > 1):  # only cases run more than once
            vals = [fmt(by[i][r]) if r in by[i] else "—" for r in runs]
            keys = {key(by[i][r]) for r in runs if r in by[i]}
            stable = len(keys) == 1 and all(r in by[i] for r in runs)
            out.append(f"| {i} | " + " | ".join(vals) + f" | {'✅' if stable else '❌'} |")
        return out

    def ct(r):
        return ", ".join(sorted(types(r["case_types"]))) or "(none)"

    out = ["**Case types**", ""] + table(ct, ct)
    out += ["", "**Route and reason code** (confidence in brackets)", ""]
    out += table(lambda r: f"{r['route']}, {r['reason_code']} ({r['confidence']})",
                 lambda r: (r["route"], r["reason_code"]))
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases")
    ap.add_argument("--run")
    ap.add_argument("--split", default="tune", choices=["tune", "holdout", "all", "run"])
    ap.add_argument("--baseline")
    ap.add_argument("--outbox")
    ap.add_argument("--stability", nargs="+")
    a = ap.parse_args()
    rows = read(a.cases)
    if a.stability:
        print(stability(rows, a.stability))
        return
    if not a.run:
        sys.exit("give --run RUN_ID or --stability RUN_ID ...")
    expected = {e["objection_id"]: e for e in read(ROOT / "data" / "expected.csv")}
    base_rows = [r for r in rows if a.baseline and r["run_id"] == a.baseline]
    rows = [r for r in rows if r["run_id"] == a.run]
    outbox = read(a.outbox) if a.outbox else None
    print(f"## Run `{a.run}` ({a.split})\n")
    print(score(rows, expected, a.split, outbox))
    if a.baseline:
        print(f"\n## Drift: `{a.run}` vs `{a.baseline}`\n")
        print(drift(rows, base_rows, expected))


if __name__ == "__main__":
    main()
