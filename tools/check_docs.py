#!/usr/bin/env python3
"""Consistency harness for the parking-objection triage project.

Checks that the documents, prompt and test data still agree with each other,
so a change in one place can't silently contradict another.

Run from the project root:  python3 tools/check_docs.py
Exit code 0 = no failures (warnings allowed), 1 = at least one failure.

Private files in _working/ are checked only when present (they are gitignored,
so a fresh clone from GitHub skips those checks).
"""
import csv
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
results = []  # (status, check, detail)


def ok(name):
    results.append(("PASS", name, ""))


def fail(name, detail):
    results.append(("FAIL", name, detail))


def warn(name, detail):
    results.append(("WARN", name, detail))


def exists(rel):
    return (ROOT / rel).exists()


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def rows(rel):
    with open(ROOT / rel, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def section(text, start, end=None):
    """Text from the heading line starting with `start` up to the next line starting with `end`."""
    i = text.index(start)
    j = text.index(end, i + len(start)) if end else len(text)
    return text[i:j]


BRIEF = "Project_Brief_AI_Objection_Triage.md"
DEFINE = "docs/01_define.md"
TEMPLATES = "docs/02_templates.md"
XCHECK = "docs/03_extraction_check.md"
PROMPT = "prompts/extract_classify.md"
HANDOVER = "_working/REBUILD_HANDOVER.md"
REGISTER = "_working/DOC_REGISTER.md"
DATA = {n: f"data/{n}.csv" for n in ["objections", "charges", "permits", "payments", "expected"]}
PUBLIC_REQUIRED = [BRIEF, DEFINE, TEMPLATES, XCHECK, PROMPT, ".gitignore", "tools/check_docs.py", *DATA.values()]
PRIVATE = [HANDOVER, REGISTER, "CLAUDE.md"]
FUTURE = {"docs/05_results.md", "README.md"}  # referenced in docs but not written yet
HAS_PRIVATE = exists("_working")

CASE_LEVEL = {"PLATE_MISMATCH", "MISSING_DATA", "DUPLICATE", "SUSPICIOUS_INPUT",
              "CHARGE_NOT_FOUND", "DATA_CONFLICT", "AI_ERROR", "LOW_CONFIDENCE"}
EDGE = CASE_LEVEL - {"SUSPICIOUS_INPUT", "AI_ERROR"}


# ---------------------------------------------------------------- 1. files
def check_files():
    missing = [p for p in PUBLIC_REQUIRED if not exists(p)]
    if HAS_PRIVATE:
        missing += [p for p in PRIVATE if not exists(p)]
    fail("Required files exist", ", ".join(missing)) if missing else ok("Required files exist")

    gi = read(".gitignore") if exists(".gitignore") else ""
    need = [p for p in ["_working/", "CLAUDE.md"] if p not in gi.split()]
    fail(".gitignore keeps private files out", "missing: " + ", ".join(need)) if need else ok(".gitignore keeps private files out")


def check_references():
    pat = re.compile(r"`((?:docs|data|prompts|tools|_working)/[^`\s]+\.(?:md|csv|py))`")
    bad, future = [], []
    for md in [BRIEF, DEFINE, TEMPLATES, XCHECK, PROMPT] + ([HANDOVER, REGISTER] if HAS_PRIVATE else []):
        if not exists(md):
            continue
        for ref in set(pat.findall(read(md))):
            if ref.startswith("_working/") and not HAS_PRIVATE:
                continue
            found = any(ROOT.glob(ref)) if "*" in ref else exists(ref)
            if not found:
                (future if ref in FUTURE else bad).append(f"{md} → {ref}")
    if bad:
        fail("File references in docs point to real files", "; ".join(sorted(bad)))
    else:
        ok("File references in docs point to real files")
    if future:
        warn("Planned files not written yet", "; ".join(sorted(future)))


def check_register():
    if not exists(REGISTER):
        return
    reg = read(REGISTER)
    listed = set(re.findall(r"`([^`]+\.(?:md|csv|py|docx|xlsx|json|png))`", reg)) | set(re.findall(r"`(\.gitignore)`", reg))
    actual = []
    for d in ["docs", "data", "prompts", "tools", "make", "results", "_working"]:
        if (ROOT / d).exists():
            actual += [str(p.relative_to(ROOT)) for p in (ROOT / d).rglob("*") if p.is_file() and p.name != ".DS_Store"]
    actual += [p.name for p in ROOT.iterdir() if p.is_file() and p.name != ".DS_Store"]
    unlisted = sorted(a for a in actual if a not in listed)
    fail("Every file is in the document register", "not registered: " + ", ".join(unlisted)) if unlisted else ok("Every file is in the document register")


# ---------------------------------------------------------------- 2. data
P = lambda s: dt.datetime.strptime(s, "%Y-%m-%d %H:%M")
norm = lambda p: re.sub(r"[\s-]", "", p or "").upper()
SITES = {"Car Park North": "permit", "Hospital Lane": "permit", "Retail Park West": "paid", "Station Square": "paid"}


def outcome(case_type, charge, permits, payments):
    ct = P(charge["charge_datetime"])
    day = ct.date().isoformat()
    same = lambda r: norm(r["plate"]) == norm(charge["plate"]) and r["site"] == charge["site"]
    if case_type == "PERMIT":
        return "cancel" if any(same(p) and p["valid_from"] <= day <= p["valid_to"] for p in permits) else "uphold"
    if case_type == "PAID":
        return "cancel" if any(same(p) and P(p["start"]) <= ct <= P(p["end"]) for p in payments) else "uphold"
    if case_type == "GRACE":
        return "cancel" if any(same(p) and dt.timedelta(0) < ct - P(p["end"]) <= dt.timedelta(minutes=10) for p in payments) else "uphold"
    return "human"


def check_data():
    O, C, PM, PY, E = (rows(DATA[n]) for n in ["objections", "charges", "permits", "payments", "expected"])
    chg = {c["charge_ref"]: c for c in C}
    exp = {e["objection_id"]: e for e in E}
    issues = []

    for name, rs, key in [("objections", O, "objection_id"), ("charges", C, "charge_ref"),
                          ("permits", PM, "permit_id"), ("payments", PY, "payment_id"), ("expected", E, "objection_id")]:
        ids = [r[key] for r in rs]
        if len(ids) != len(set(ids)):
            issues.append(f"duplicate id in {name}")
    if set(exp) != {o["objection_id"] for o in O}:
        issues.append("objections and expected have different IDs")

    for p in PM:
        if p["valid_from"] > p["valid_to"]:
            issues.append(f"{p['permit_id']} valid_from after valid_to")
        if SITES.get(p["site"]) != "permit":
            issues.append(f"{p['permit_id']} at a non-permit site")
    for p in PY:
        if P(p["start"]) >= P(p["end"]):
            issues.append(f"{p['payment_id']} start not before end")
        if SITES.get(p["site"]) != "paid":
            issues.append(f"{p['payment_id']} at a non-paid site")
    for c in C:
        kind = SITES.get(c["site"])
        if kind is None:
            issues.append(f"{c['charge_ref']} unknown site")
        elif kind == "permit" and "payment" in c["contravention"].lower():
            issues.append(f"{c['charge_ref']} payment contravention at permit site")
        elif kind == "paid" and "permit" in c["contravention"].lower():
            issues.append(f"{c['charge_ref']} permit contravention at paid site")

    seen = {}
    for o in sorted(O, key=lambda r: r["received_at"]):
        oid, t, e = o["objection_id"], o["text"], exp.get(o["objection_id"], {})
        if o["channel"] == "email" and (o["form_charge_ref"] or o["form_plate"]):
            issues.append(f"{oid} email has form fields")
        if o["channel"] == "form" and not o["form_plate"]:
            issues.append(f"{oid} form without plate")
        refs = re.findall(r"PCN-\d{4}-\d{5}", t)
        ref = o["form_charge_ref"] or (refs[0] if refs else None)
        if ref is None:
            if e.get("expected_reason_code") != "MISSING_DATA":
                issues.append(f"{oid} has no charge ref but is not labelled MISSING_DATA")
            continue
        if ref not in chg:
            issues.append(f"{oid} charge ref {ref} not in charges")
            continue
        c = chg[ref]
        if P(o["received_at"]) <= P(c["charge_datetime"]):
            issues.append(f"{oid} received before its charge")
        if o["form_plate"] and norm(o["form_plate"]) != norm(c["plate"]) and e.get("expected_reason_code") != "PLATE_MISMATCH":
            issues.append(f"{oid} form plate differs from charge but not labelled PLATE_MISMATCH")
        if o["channel"] == "email" and norm(c["plate"]) not in norm(t):
            issues.append(f"{oid} email text lacks the charge plate")
        for s in SITES:
            if s in t and s != c["site"]:
                issues.append(f"{oid} text names {s}, charge is at {c['site']}")
        for d, m in re.findall(r"\b(\d{1,2})\.(\d{1,2})\.(?:2026)?", t):
            if int(m) == 11 and int(d) != P(c["charge_datetime"]).day:
                issues.append(f"{oid} text date {d}.{m}. differs from charge date")
        for d in re.findall(r"\b(\d{1,2}) November", t):
            if int(d) != P(c["charge_datetime"]).day:
                issues.append(f"{oid} text date {d} November differs from charge date")
        if ref in seen:
            if e.get("expected_reason_code") != "DUPLICATE":
                issues.append(f"{oid} repeats {seen[ref]}'s charge but is not labelled DUPLICATE")
            if exp[seen[ref]]["split"] != e.get("split"):
                issues.append(f"duplicate pair {seen[ref]}/{oid} split across tune and holdout")
        seen.setdefault(ref, oid)

        # labels must follow from data + routing rules
        if e.get("expected_reason_code") in CASE_LEVEL:
            continue
        outs = [outcome(t_, c, PM, PY) for t_ in e["expected_case_types"].split(";")]
        route = "cancel" if "cancel" in outs else "human" if "human" in outs else "uphold"
        if route != e["expected_route"]:
            issues.append(f"{oid} expected route {e['expected_route']} but data gives {route}")

    fail("Test data is internally consistent", "; ".join(issues)) if issues else ok("Test data is internally consistent")
    return O, C, E


# ---------------------------------------------------------------- 3. cross-document
def codes_from_define(define):
    sec2 = section(define, "## 2. Case types", "## 3.")
    return re.findall(r"^\| `([A-Z_]+)` \|", sec2, re.M)


def prompt_box(prompt):
    s = section(prompt, "## System prompt", "## User message")
    return s[s.index("````text\n") + 9: s.rindex("\n````")]


def check_case_types(E):
    define, prompt = read(DEFINE), read(PROMPT)
    d = set(codes_from_define(define))
    p = set(re.findall(r"^  - ([A-Z_]+): ", prompt_box(prompt), re.M))
    m = re.search(r'"items": \{"enum": \[(.*?)\]\}', prompt)
    s = set(re.findall(r'"([A-Z_]+)"', m.group(1))) if m else set()
    e = {t for r in E for t in r["expected_case_types"].split(";")}
    problems = []
    if not (d == p == s):
        problems.append(f"define {sorted(d)} / prompt text {sorted(p)} / schema {sorted(s)}")
    if not e <= d:
        problems.append(f"expected.csv uses unknown codes {sorted(e - d)}")
    fail("Case-type codes match across define, prompt, schema, data", "; ".join(problems)) if problems else ok("Case-type codes match across define, prompt, schema, data")


def check_reason_codes(E):
    define, prompt = read(DEFINE), read(PROMPT)
    m = re.search(r"\(full list: (.*?)\)", define)
    full = set(re.findall(r"`([A-Z_]+)`", m.group(1))) if m else set()
    prec_line = next((l for l in define.splitlines() if l.startswith("If several checks fail")), "")
    prec = set(re.findall(r"`([A-Z_]+)`", prec_line))
    code_side = set(re.findall(r"`([A-Z]+_[A-Z_]+)`", section(prompt, "## Code-side checks")))
    used = {r["expected_reason_code"] for r in E}
    problems = []
    for label, s in [("expected.csv", used), ("prompt code-side checks", code_side), ("precedence order", prec)]:
        if not s <= full:
            problems.append(f"{label} uses codes not in define's full list: {sorted(s - full)}")
    missing_prec = (CASE_LEVEL & full) - prec
    if missing_prec:
        problems.append(f"case-level codes missing from precedence order: {sorted(missing_prec)}")
    fail("Reason codes match across define, prompt, data", "; ".join(problems)) if problems else ok("Reason codes match across define, prompt, data")


def check_test_set_numbers(O, E):
    define, brief = read(DEFINE), read(BRIEF)
    sec6 = section(define, "## 6. Test set", "## 7.")
    total = 0
    for line in sec6.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 4 and re.fullmatch(r"\d+(\s*/\s*\d+)*", cells[2]):
            total += sum(map(int, re.findall(r"\d+", cells[2])))
    ready_doc = re.search(r"Expected ready drafts: (\d+) of (\d+)", sec6)
    ready_data = sum(r["expected_route"] in ("cancel", "uphold") for r in E)
    tune = sum(r["split"] == "tune" for r in E)
    hold = sum(r["split"] == "holdout" for r in E)
    b = re.search(r"measured on (\d+) synthetic cases: (\d+) for tuning, (\d+) held back", brief)
    problems = []
    if total != len(O):
        problems.append(f"define §6 table adds up to {total}, data has {len(O)}")
    if not ready_doc or int(ready_doc.group(1)) != ready_data or int(ready_doc.group(2)) != len(O):
        problems.append(f"define says {ready_doc.group(0) if ready_doc else 'no ready-draft figure'}, data gives {ready_data} of {len(O)}")
    if not b or (int(b.group(1)), int(b.group(2)), int(b.group(3))) != (len(O), tune, hold):
        problems.append(f"brief split {b.groups() if b else 'not found'} vs data {len(O)}/{tune}/{hold}")
    if "30 tuning cases" in define and tune != 30:
        problems.append(f"define says 30 tuning cases, data has {tune}")
    fail("Test-set numbers match across brief, define, data", "; ".join(problems)) if problems else ok("Test-set numbers match across brief, define, data")


def check_holdout(E):
    hold = [r for r in E if r["split"] == "holdout"]
    problems = []
    if not any(";" in r["expected_case_types"] for r in hold):
        problems.append("no combination case")
    if not any(r["expected_reason_code"] in EDGE for r in hold):
        problems.append("no edge case")
    if not any(r["expected_reason_code"] == "SUSPICIOUS_INPUT" for r in hold):
        problems.append("no suspicious-input case")
    for col in ["language", "channel"]:
        vals = {r[col] for r in hold}
        if len(vals - {"mixed"}) < 2:
            problems.append(f"only one {col}: {vals}")
    if HAS_PRIVATE and exists(HANDOVER):
        m = re.search(r"Holdout: ((?:OBJ-\d{3}[,\s]*)+)", read(HANDOVER))
        listed = set(re.findall(r"OBJ-\d{3}", m.group(1))) if m else set()
        if listed != {r["objection_id"] for r in hold}:
            problems.append(f"handover holdout list {sorted(listed)} differs from expected.csv")
    fail("Held-back cases cover what define §9 requires", "; ".join(problems)) if problems else ok("Held-back cases cover what define §9 requires")


def check_thresholds():
    define, brief, tpl, xc, prompt = read(DEFINE), read(BRIEF), read(TEMPLATES), read(XCHECK), read(PROMPT)
    problems = []
    if "confidence < 0.80" not in define:
        problems.append("define has no 'confidence < 0.80' rule")
    if "≥ 0.8" not in xc or "< 0.8" not in xc:
        problems.append("extraction check pass criteria don't use the 0.8 threshold")
    if "no more than 10 minutes" not in define:
        problems.append("define has no 10-minute grace rule")
    for phrase in ["grace period of 10 minutes", "Kulanzzeit von 10 Minuten", "Kulanzzeit beträgt 10 Minuten"]:
        if phrase not in tpl:
            problems.append(f"templates missing '{phrase}'")
    for pct in ["90 %", "50 %"]:
        if pct not in brief or pct not in define:
            problems.append(f"target {pct} not in both brief and define")
    model = re.search(r"\| Model \| (Claude \w+ [\d.]+)", prompt)
    if not model or model.group(1) not in xc:
        problems.append(f"model in prompt settings ({model.group(1) if model else '?'}) not used in extraction check")
    fail("Thresholds, targets and model name agree", "; ".join(problems)) if problems else ok("Thresholds, targets and model name agree")


def check_prompt_examples(O, C):
    box = prompt_box(read(PROMPT))
    data_refs = {c["charge_ref"] for c in C}
    data_plates = {norm(c["plate"]) for c in C} | {norm(o["form_plate"]) for o in O if o["form_plate"]}
    clash = [r for r in re.findall(r"PCN-\d{4}-\d{5}", box) if r in data_refs]
    clash += [p for p in data_plates if p and p in norm(box)]
    fail("Prompt examples don't reuse test data", ", ".join(sorted(set(clash)))) if clash else ok("Prompt examples don't reuse test data")


def check_keyword_pattern(O, E):
    prompt = read(PROMPT)
    m = re.search(r"Suspicious-keyword pattern.*?```text\n(.*?)\n```", prompt, re.S)
    if not m:
        fail("Suspicious-keyword pattern catches exactly the attack cases", "pattern not found in prompt file")
        return
    pat = re.compile(m.group(1))
    hits = {o["objection_id"] for o in O if pat.search(o["text"])}
    want = {r["objection_id"] for r in E if r["expected_reason_code"] == "SUSPICIOUS_INPUT"}
    if hits != want:
        fail("Suspicious-keyword pattern catches exactly the attack cases",
             f"missed {sorted(want - hits)}, false alarms {sorted(hits - want)}")
    else:
        ok("Suspicious-keyword pattern catches exactly the attack cases")


def check_templates(C, E):
    tpl = read(TEMPLATES)
    table = section(tpl, "## Placeholders", "## Blocks")
    defined = set(re.findall(r"`\{(\w+)\}`", table))
    used = set(re.findall(r"(?<!\{)\{(\w+)\}(?!\})", section(tpl, "## Blocks: English", "## Example")))
    problems = []
    if used - defined:
        problems.append(f"placeholders used but not defined: {sorted(used - defined)}")
    chg = {c["charge_ref"]: c for c in C}
    months = ["January", "February", "March", "April", "May", "June", "July", "August",
              "September", "October", "November", "December"]
    ex = section(tpl, "## Example")
    for oid, block in re.findall(r"\*\*(OBJ-\d{3}),[^*]*\*\*(.*?)(?=\*\*OBJ-|\Z)", ex, re.S):
        ref = re.search(r"PCN-\d{4}-\d{5}", block)
        if not ref or ref.group(0) not in chg:
            problems.append(f"{oid} example has no valid charge ref")
            continue
        c = chg[ref.group(0)]
        when = P(c["charge_datetime"])
        de = f"am {when:%d.%m.%Y} um {when:%H:%M} Uhr"
        en = f"on {when.day} {months[when.month - 1]} {when.year} at {when:%H:%M}"
        if c["plate"] not in block or c["site"] not in block:
            problems.append(f"{oid} example plate or site differs from charges.csv")
        if de not in block and en not in block:
            problems.append(f"{oid} example date/time differs from charges.csv")
    fail("Reply templates use defined placeholders; examples match data", "; ".join(problems)) if problems else ok("Reply templates use defined placeholders; examples match data")


def check_extraction_messages(O, E):
    xc = read(XCHECK)
    objs = {o["objection_id"]: o for o in O}
    split = {r["objection_id"]: r["split"] for r in E}
    problems = []
    blocks = re.findall(r"### \d+\. (OBJ-\d{3})[^\n]*\n\n```text\n(.*?)\n```", xc, re.S)
    for oid, msg in blocks:
        o = objs[oid]
        want = (f'<objection channel="{o["channel"]}" form_charge_ref="{o["form_charge_ref"]}" '
                f'form_plate="{o["form_plate"]}">\n{o["text"]}\n</objection>')
        if msg != want:
            problems.append(f"{oid} test message differs from objections.csv")
        if split[oid] != "tune":
            problems.append(f"{oid} is a held-back case")
    if not blocks:
        problems.append("no test messages found")
    fail("Extraction-check messages match data and use tuning cases only", "; ".join(problems)) if problems else ok("Extraction-check messages match data and use tuning cases only")


# ---------------------------------------------------------------- 4. freshness
def check_handover_fresh():
    if not (HAS_PRIVATE and exists(HANDOVER)):
        return
    h = (ROOT / HANDOVER).stat().st_mtime
    newer = []
    for rel in PUBLIC_REQUIRED + ["CLAUDE.md", REGISTER]:
        if exists(rel) and (ROOT / rel).stat().st_mtime > h + 1:
            newer.append(rel)
    if newer:
        warn("Handover updated after the latest changes", "changed after handover: " + ", ".join(newer))
    else:
        ok("Handover updated after the latest changes")


def main():
    check_files()
    check_references()
    check_register()
    try:
        O, C, E = check_data()
        check_case_types(E)
        check_reason_codes(E)
        check_test_set_numbers(O, E)
        check_holdout(E)
        check_thresholds()
        check_prompt_examples(O, C)
        check_keyword_pattern(O, E)
        check_templates(C, E)
        check_extraction_messages(O, E)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        fail("Harness could not finish", f"{type(exc).__name__}: {exc}")
    check_handover_fresh()

    width = max(len(n) for _, n, _ in results)
    for status, name, detail in results:
        print(f"{status:4}  {name:<{width}}  {detail}")
    n_fail = sum(s == "FAIL" for s, _, _ in results)
    n_warn = sum(s == "WARN" for s, _, _ in results)
    print(f"\n{len(results)} checks: {len(results) - n_fail - n_warn} passed, {n_warn} warnings, {n_fail} failed")
    if not HAS_PRIVATE:
        print("(_working/ not present: private checks skipped)")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
