"""promptfoo python assertions. One function per metric so results group by name in the UI.

Every check is deterministic: verdicts are compared exactly against the golden labels.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moscow_eval import CRITERIA, score_case  # noqa: E402


def _rec(output, context):
    v = context["vars"]
    case = {"id": v["id"], "bucket": v["bucket"], "text": v["list"]}
    return score_case(output, case), json.loads(v["expected"])


def schema(output, context):
    rec, _ = _rec(output, context)
    ok = rec["parse_ok"] and rec["schema_ok"]
    return {"pass": ok, "score": 1.0 if ok else 0.0,
            "reason": "valid schema" if ok else "; ".join(rec["errors"]) or "unparseable"}


def grounding(output, context):
    rec, _ = _rec(output, context)
    ok = rec["parse_ok"] and rec["grounded"]
    return {"pass": ok, "score": 1.0 if ok else 0.0,
            "reason": "all evidence quoted from list" if ok else "; ".join(e for e in rec["errors"] if "evidence" in e) or "unparseable"}


def _criterion(name):
    def fn(output, context):
        rec, exp = _rec(output, context)
        got, want = rec["verdicts"].get(name), exp["labels"][name]
        return {"pass": got == want, "score": 1.0 if got == want else 0.0, "reason": f"{name}: got {got}, expected {want}"}
    return fn


for _c in CRITERIA:
    globals()[f"check_{_c}"] = _criterion(_c)


def overall(output, context):
    rec, exp = _rec(output, context)
    ok = rec["overall"] == exp["overall"]
    return {"pass": ok, "score": 1.0 if ok else 0.0, "reason": f"overall: got {rec['overall']}, expected {exp['overall']}"}
