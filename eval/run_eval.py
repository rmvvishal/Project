"""Evaluate ReportSaathi.

1. Extraction accuracy on synthetic reports with known ground truth.
2. Verifier stress test: take correct extractions and corrupt them the way an
   LLM typically fails (changed value, wrong line, invented test, wrong unit,
   decimal slip). Measures how many corruptions the verifier blocks, and how
   many correct results it wrongly blocks.
3. Number-guard test: explanations with and without invented numbers.

Run:  python samples/generate.py eval 60 && python eval/run_eval.py
"""
from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from reportsaathi import read_pdf, extract_rules, verify  # noqa: E402
from reportsaathi.catalog import TESTS  # noqa: E402
from reportsaathi.explain import facts, template_lines, number_guard  # noqa: E402

gt = json.loads((ROOT / "eval" / "ground_truth.json").read_text())
rng = random.Random(0)

# ------------------------------------------------------------ 1. extraction
tp = fp = fn = status_ok = 0
by_layout = defaultdict(lambda: Counter())
docs, all_cands = {}, []
for name, g in gt.items():
    doc = read_pdf(ROOT / "eval" / "reports" / name)
    docs[name] = doc
    cands = extract_rules(doc)
    all_cands += [(name, c) for c in cands]
    v = verify(cands, doc)
    truth = {t["test_key"]: t for t in g["results"]}
    got = {r.test_key: r for r in v.results}
    lay = by_layout[g["layout"]]
    for k, t in truth.items():
        r = got.get(k)
        if r and abs(r.value - t["value"]) <= 1e-3 * max(1, abs(t["value"])):
            tp += 1; lay["tp"] += 1
            if r.status == t["status"]:
                status_ok += 1; lay["status_ok"] += 1
        else:
            fn += 1; lay["fn"] += 1
    for k, r in got.items():
        t = truth.get(k)
        if not t or abs(r.value - t["value"]) > 1e-3 * max(1, abs(t["value"])):
            fp += 1; lay["fp"] += 1
    lay["date_ok"] += int(doc.report_date is not None and doc.report_date.isoformat() == g["date"])
    lay["n"] += 1

n_results = sum(len(g["results"]) for g in gt.values())
extraction = {
    "reports": len(gt), "results": n_results,
    "precision": tp / (tp + fp), "recall": tp / (tp + fn), "status_accuracy": status_ok / tp,
    "date_accuracy": sum(c["date_ok"] for c in by_layout.values()) / len(gt),
    "by_layout": {k: {"reports": c["n"], "recall": c["tp"] / (c["tp"] + c["fn"]),
                      "precision": c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0}
                  for k, c in sorted(by_layout.items())},
}

# ------------------------------------------------------ 2. verifier stress test
# Only start from candidates that are themselves correct.
good = []
for name, c in all_cands:
    truth = {t["test_key"]: t for t in gt[name]["results"]}
    if c.test_key in truth and abs(float(c.value_str) - float(truth[c.test_key]["printed"])) < 1e-9:
        good.append((name, c))


def corrupt(kind, name, c):
    doc = docs[name]
    if kind == "changed_value":
        f = float(c.value_str) * rng.choice([0.7, 0.8, 1.15, 1.3, 1.5])
        d = len(c.value_str.split(".")[1]) if "." in c.value_str else 0
        return replace(c, value_str=f"{f:.{d}f}", method="llm")
    if kind == "decimal_slip":
        return replace(c, value_str=f"{float(c.value_str) * 10:g}", method="llm")
    if kind == "wrong_line":
        other = rng.choice([l for l in doc.lines if l.no != c.line_no])
        return replace(c, line_no=other.no, quote=other.text, method="llm")
    if kind == "invented_test":
        present = {t["test_key"] for t in gt[name]["results"]}
        absent = [k for k in TESTS if k not in present]
        if not absent:
            return None
        return replace(c, test_key=rng.choice(absent), method="llm")
    if kind == "wrong_unit":
        wrong = {"mg/dL": "mmol/L", "mmol/L": "mg/dL", "g/dL": "g/L", "g/L": "g/dL", "%": "mmol/mol",
                 "mmol/mol": "%", "µmol/L": "mg/dL", "ng/mL": "nmol/L", "nmol/L": "ng/mL",
                 "pg/mL": "pmol/L", "pmol/L": "pg/mL"}.get(c.unit)
        return replace(c, unit=wrong, method="llm") if wrong else None
    raise ValueError(kind)


kinds = ["changed_value", "decimal_slip", "wrong_line", "invented_test", "wrong_unit"]
stress = {}
for kind in kinds:
    caught = total = 0
    for name, c in good:
        bad = corrupt(kind, name, c)
        if bad is None:
            continue
        total += 1
        caught += int(not verify([bad], docs[name]).results)
    stress[kind] = {"corrupted": total, "blocked": caught, "rate": caught / total}

false_blocks = sum(int(not verify([c], docs[n]).results) for n, c in good)
stress["clean_results_wrongly_blocked"] = {"clean": len(good), "blocked": false_blocks,
                                           "rate": false_blocks / len(good)}

# ------------------------------------------------------- 3. number guard
from reportsaathi.trends import build  # noqa: E402

FABRICATIONS = [
    "This is about {n}% higher than ideal.",
    "Your risk is roughly {n} times the average.",
    "Most doctors aim for below {n}.",
    "This usually takes {n} weeks to improve.",
    "Your value is equivalent to {n} in other units.",
]
clean_pass = fab_block = n_clean = n_fab = 0
for name in list(gt)[:40]:
    doc = docs[name]
    v = verify(extract_rules(doc), doc)
    fj = facts(v.results, {})
    text = " ".join(template_lines(v.results))
    n_clean += 1
    clean_pass += int(number_guard(text.replace("**", ""), fj).ok)
    for tmpl in FABRICATIONS:
        n_fab += 1
        n = rng.choice([17, 23, 2.7, 3.4, 640, 41.5, 8])
        fab_block += int(not number_guard(text + " " + tmpl.format(n=n), fj).ok)
guard = {"clean_explanations": n_clean, "clean_passed": clean_pass,
         "fabricated_explanations": n_fab, "fabricated_blocked": fab_block,
         "block_rate": fab_block / n_fab}

out = {"extraction": extraction, "verifier_stress_test": stress, "number_guard": guard}
(ROOT / "eval" / "results.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
