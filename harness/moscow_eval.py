"""Shared scoring library for the MoSCoW Checker harness.

Everything that decides pass/fail is deterministic code. No LLM grades verdicts.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CRITERIA = ["labels", "balance", "must_justification", "under_priority", "dependencies", "scope"]
SHORT = {"labels": "Labels", "balance": "Balance", "must_justification": "Musts",
         "under_priority": "Under-priority", "dependencies": "Dependencies", "scope": "Scope"}
VERDICTS = {"pass", "check", "fail", "abstain"}
OVERALLS = {"ready", "needs_review", "not_ready", "not_a_moscow_list"}
CRIT_KEYS = {"verdict", "rules", "evidence", "rationale", "fix"}
ITEM_LABELS = {"must", "should", "could", "wont", "multiple", "none"}


# ---------- golden set ----------
def load_golden(split: str) -> list[dict]:
    data = yaml.safe_load((ROOT / "golden" / f"{split}.yaml").read_text(encoding="utf-8"))
    cases = data["lists"]
    for c in cases:
        c["text"] = c["text"].rstrip("\n")
        assert set(c["labels"]) == set(CRITERIA), f"{c['id']}: labels must cover all six criteria"
        assert all(v in VERDICTS for v in c["labels"].values()), f"{c['id']}: bad label"
        assert derive_overall(c["labels"]) == c["overall"], f"{c['id']}: overall label inconsistent"
    return cases


def derive_overall(verdicts: dict) -> str:
    vals = [verdicts[k] for k in CRITERIA]
    if all(v == "abstain" for v in vals):
        return "not_a_moscow_list"
    if "fail" in vals:
        return "not_ready"
    if "check" in vals:
        return "needs_review"
    return "ready"


# ---------- parsing model output ----------
def extract_json(output) -> dict:
    """Lenient on wrapping (code fences, stray prose), strict on structure."""
    if isinstance(output, dict):
        return output
    text = str(output).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    if fence:
        text = fence.group(1)
    else:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("no JSON object found in output")
        text = text[start : end + 1]
    return json.loads(text)


def schema_errors(obj: dict) -> list[str]:
    errs = []
    if obj.get("schema_version") != "1.0":
        errs.append("schema_version must be '1.0'")
    if not isinstance(obj.get("is_moscow_list"), bool):
        errs.append("is_moscow_list must be boolean")
    parsed = obj.get("parsed")
    if not isinstance(parsed, dict) or not isinstance(parsed.get("items"), list):
        errs.append("parsed.items must be a list")
    else:
        for i, it in enumerate(parsed["items"]):
            if not isinstance(it, dict) or it.get("label") not in ITEM_LABELS:
                errs.append(f"parsed.items[{i}].label invalid")
    crit = obj.get("criteria")
    if not isinstance(crit, dict):
        return errs + ["criteria missing"]
    for k in CRITERIA:
        C = crit.get(k)
        if not isinstance(C, dict):
            errs.append(f"criteria.{k} missing")
            continue
        missing = CRIT_KEYS - set(C)
        if missing:
            errs.append(f"criteria.{k} missing keys {sorted(missing)}")
        if C.get("verdict") not in VERDICTS:
            errs.append(f"criteria.{k}.verdict invalid: {C.get('verdict')!r}")
        if not isinstance(C.get("evidence", []), list) or not all(isinstance(e, str) for e in C.get("evidence", [])):
            errs.append(f"criteria.{k}.evidence must be a list of strings")
        if not isinstance(C.get("rules", []), list):
            errs.append(f"criteria.{k}.rules must be a list")
    if obj.get("overall") not in OVERALLS:
        errs.append(f"overall invalid: {obj.get('overall')!r}")
    elif not errs and obj["overall"] != derive_overall({k: crit[k]["verdict"] for k in CRITERIA}):
        errs.append("overall is inconsistent with the criterion verdicts")
    return errs


def _norm(s: str) -> str:
    s = s.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def grounding_errors(obj: dict, text: str) -> list[str]:
    """Every evidence string must be copied from the list (catches made-up evidence)."""
    hay = _norm(text)
    errs = []
    for k in CRITERIA:
        for ev in obj.get("criteria", {}).get(k, {}).get("evidence", []) or []:
            if isinstance(ev, str) and _norm(ev) and _norm(ev) not in hay:
                errs.append(f"{k}: evidence not found in list: {ev!r}")
    return errs


# ---------- scoring one case ----------
def score_case(output, case: dict) -> dict:
    rec = {"id": case["id"], "bucket": case["bucket"], "parse_ok": False, "schema_ok": False,
           "grounded": False, "verdicts": {}, "overall": None, "errors": []}
    try:
        obj = extract_json(output)
        rec["parse_ok"] = True
    except Exception as e:  # noqa: BLE001
        rec["errors"].append(f"parse: {e}")
        return rec
    s_errs = schema_errors(obj)
    rec["schema_ok"] = not s_errs
    rec["errors"] += s_errs
    g_errs = grounding_errors(obj, case["text"])
    rec["grounded"] = not g_errs
    rec["errors"] += g_errs
    crit = obj.get("criteria") or {}
    rec["verdicts"] = {k: (crit.get(k) or {}).get("verdict") for k in CRITERIA}
    rec["overall"] = obj.get("overall")
    return rec
