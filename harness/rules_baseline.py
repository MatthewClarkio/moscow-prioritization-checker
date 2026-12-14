"""Rules-only baseline: the agent's rulebook implemented as plain Python. No LLM.

Two jobs:
  1. A no-AI benchmark row in the scorecard (what do regexes alone get you?).
  2. A sanity check on the golden labels: where the baseline disagrees with a label,
     either the label or the rule wording needs a second look.

Usage:  python harness/rules_baseline.py < my-list.txt          (prints JSON)
        python harness/rules_baseline.py --split dev              (scores a split)
"""
from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moscow_eval import CRITERIA, derive_overall  # noqa: E402

W = lambda words: re.compile(r"(?<![\w-])(?:" + "|".join(words) + r")(?![\w-])", re.I)  # noqa: E731

RANK = {"must": 4, "should": 3, "could": 2, "wont": 1}
LABEL_WORD = r"(must(?: have)?|should(?: have)?|could(?: have)?|won'?t(?: have)?|will not(?: have)?)"
BULLET = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+(.*)$")
ID = r"(?:[A-Z]{1,4}-?\d{1,4}|#\d+)"
ID_LEAD = re.compile(r"^\[?(" + ID + r")\]?(?=[\s:])\s*:?\s*")
ABBR = re.compile(r"^\[([MSCW])\]\s*", re.I)
MULTI = re.compile(LABEL_WORD + r"\s*(?:/|\bor\b|&)\s*" + LABEL_WORD + r"\s*[:\-|—]\s*", re.I)
INLINE = re.compile(LABEL_WORD + r"\s*[:\-|—]\s*", re.I)
OTHER_LABEL = re.compile(r"^([A-Za-z][\w ]{0,20}?)\s*:\s*")
HEADING = re.compile(r"^\s*#*\s*" + LABEL_WORD + r"(?:\s*\(this time\))?\s*:?\s*$", re.I)
EFFORT = re.compile(r"\((\d+(?:\.\d+)?)\s*(?:pts?|points?|sp|days?|hours?|hrs?)\)\s*\.?\s*$", re.I)
MONTHS = "january|february|march|april|june|july|august|september|october|november|december"
TIMEBOX = re.compile(r"\b(?:time-?box|release|sprint|iteration|increment|milestone|mvp|quarter|q[1-4]|v\d+|"
                     + MONTHS + r")\b|\b\d{4}-\d{2}\b", re.I)

MUS_SOFT = W(["nice to have", "nice-to-have", "would be nice", "would be good", "if time permits", "if possible",
              "ideally", "optional", "bonus", "stretch", "preferably", "eventually", "maybe"])
MUS_REASON = W(["because", "since", "so that", "in order to", "due to", "otherwise", "without (?:it|this|them|which)",
                "required", "requirement", "mandatory", "legal", "law", "regulation", "regulatory", "compliance",
                "compliant", "contract", "contractual", "safety", "security", "cannot", "can't", "unusable",
                "blocker", "blocks", "critical", "needed for"])
LOW_HARD = W(["legal", "law", "laws", "regulatory", "regulation", "regulations", "compliance", "compliant",
              "mandatory", "required by", "contractual", "contractually", "safety", "cannot launch",
              "can't launch", "launch blocker"])
DEP = re.compile(r"\b(?:depends on|dependent on|blocked by|requires|needs)\s+(" + ID + r")\b", re.I)


def _norm_label(word: str) -> str:
    w = word.lower().replace("'", "")
    for k in ("must", "should", "could"):
        if w.startswith(k):
            return k
    return "wont"


def parse(text: str) -> dict:
    items, section, timebox = [], None, None
    for ln in text.splitlines():
        b = BULLET.match(ln)
        if not b:
            if timebox is None and TIMEBOX.search(ln):
                timebox = ln.strip()
            h = HEADING.match(ln)
            if h:
                section = _norm_label(h.group(1))
            continue
        if timebox is None and TIMEBOX.search(ln):
            timebox = ln.strip()
        body = b.group(1).strip()
        item_id, label = None, None
        if m := ABBR.match(body):
            label = {"m": "must", "s": "should", "c": "could", "w": "wont"}[m.group(1).lower()]
            body = body[m.end():]
        else:
            if m := ID_LEAD.match(body):
                item_id, body = m.group(1), body[m.end():]
            if m := MULTI.match(body):
                label, body = "multiple", body[m.end():]
            elif m := INLINE.match(body):
                label, body = _norm_label(m.group(1)), body[m.end():]
            elif m := OTHER_LABEL.match(body):
                label, body = "none", body[m.end():]
        if label is None:
            label = section or "none"
        eff = EFFORT.search(body)
        items.append({"id": item_id, "label": label, "text": body.strip(), "effort": float(eff.group(1)) if eff else None,
                      "raw": b.group(1).strip()})
    return {"timebox": timebox, "items": items}


def _res(rule, verdict, evidence=None):
    return {"rule": rule, "verdict": verdict, "evidence": [evidence] if evidence else []}


def check_list(text: str) -> dict:
    p = parse(text)
    items = p["items"]
    is_list = len(items) >= 2 and any(i["label"] in RANK for i in items)
    out_items = [{k: i[k] for k in ("id", "label", "text", "effort")} for i in items]
    if not is_list:
        crit = {k: {"verdict": "abstain", "rules": [], "evidence": [], "rationale": "Not a MoSCoW list.", "fix": None} for k in CRITERIA}
        return {"schema_version": "1.0", "is_moscow_list": False, "parsed": {"timebox": p["timebox"], "items": out_items},
                "stats": {"must_share": None, "basis": None}, "criteria": crit, "overall": "not_a_moscow_list", "questions": []}

    hits = {k: [] for k in CRITERIA}
    ref = lambda i: i["id"] or i["text"]  # noqa: E731

    # labels
    for i in items:
        if i["label"] == "none":
            hits["labels"].append(_res("LAB-F1", "fail", i["id"] or i["raw"]))
        if i["label"] == "multiple":
            m = MULTI.search(i["raw"])
            hits["labels"].append(_res("LAB-F2", "fail", m.group(0).rstrip(" :-|—") if m else ref(i)))

    # balance
    in_scope = [i for i in items if i["label"] in ("must", "should", "could")]
    musts = [i for i in in_scope if i["label"] == "must"]
    share, basis = None, None
    if in_scope:
        if all(i["effort"] is not None for i in in_scope):
            basis = "effort"
            total = sum(i["effort"] for i in in_scope)
            share = sum(i["effort"] for i in musts) / total if total else None
        else:
            basis, share = "count", len(musts) / len(in_scope)
    if len(in_scope) >= 2 and len(musts) == len(in_scope):
        hits["balance"].append(_res("BAL-F1", "fail"))
    if basis == "effort" and share is not None and share > 0.60 + 1e-9:
        hits["balance"].append(_res("BAL-F2", "fail"))
    if basis == "count" and share > 0.60 + 1e-9:
        hits["balance"].append(_res("BAL-C1", "check"))

    # must_justification
    for i in musts:
        if m := MUS_SOFT.search(i["text"]):
            hits["must_justification"].append(_res("MUS-F1", "fail", m.group(0)))
        if not MUS_REASON.search(i["text"]):
            hits["must_justification"].append(_res("MUS-C1", "check", ref(i)))

    # under_priority
    for i in items:
        if i["label"] in ("should", "could", "wont") and (m := LOW_HARD.search(i["text"])):
            hits["under_priority"].append(_res("LOW-C1", "check", m.group(0)))

    # dependencies
    by_id = {i["id"]: i for i in items if i["id"]}
    for i in items:
        for m in DEP.finditer(i["text"]):
            tgt = by_id.get(m.group(1))
            if tgt is None:
                hits["dependencies"].append(_res("DEP-C1", "check", m.group(0)))
            elif i["label"] in RANK and tgt["label"] in RANK and RANK[tgt["label"]] < RANK[i["label"]]:
                hits["dependencies"].append(_res("DEP-F1", "fail", m.group(0)))

    # scope
    labels = {i["label"] for i in items}
    if "could" not in labels: hits["scope"].append(_res("SCO-C1", "check"))
    if "wont" not in labels: hits["scope"].append(_res("SCO-C2", "check"))
    if p["timebox"] is None: hits["scope"].append(_res("SCO-C3", "check"))

    crit = {}
    for k in CRITERIA:
        hs = hits[k]
        verdict = "fail" if any(h["verdict"] == "fail" for h in hs) else "check" if hs else "pass"
        crit[k] = {"verdict": verdict, "rules": sorted({h["rule"] for h in hs}),
                   "evidence": list(dict.fromkeys(e for h in hs for e in h["evidence"])),
                   "rationale": "No rule fired." if not hs else f"Rules fired: {', '.join(sorted({h['rule'] for h in hs}))}.",
                   "fix": None if not hs else "See the rule definition in the agent file."}
    q = ["If any one Must slipped, would you cancel the release? If not, it's a Should."] \
        if crit["must_justification"]["verdict"] == "pass" else []
    return {"schema_version": "1.0", "is_moscow_list": True, "parsed": {"timebox": p["timebox"], "items": out_items},
            "stats": {"must_share": None if share is None else round(share, 2), "basis": basis},
            "criteria": crit, "overall": derive_overall({k: crit[k]["verdict"] for k in CRITERIA}), "questions": q}


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--split":
        from moscow_eval import load_golden, score_case
        bad = 0
        for c in load_golden(sys.argv[2]):
            rec = score_case(check_list(c["text"]), c)
            diffs = [f"{k}: got {rec['verdicts'][k]}, label {c['labels'][k]}" for k in CRITERIA if rec["verdicts"][k] != c["labels"][k]]
            if diffs or rec["errors"]:
                bad += 1
                print(f"{c['id']} ({c['bucket']}): " + "; ".join(diffs + rec["errors"]))
        print(f"\n{bad} lists with any disagreement")
    else:
        print(json.dumps(check_list(sys.argv[1] if len(sys.argv) > 1 else sys.stdin.read()), indent=2))
