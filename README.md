# MoSCoW Prioritization Checker

A downloadable agent that reviews a MoSCoW-prioritized list (Must have, Should have, Could have, Won't have this time) and flags prioritization problems, with an evaluation harness that shows how reliably it works on each LLM.

> **Use it in 30 seconds:** download [`agent/moscow-checker.md`](agent/moscow-checker.md), paste it into Claude, ChatGPT, Gemini or a local model as the system prompt (or the first message), then paste your prioritized list.

Part of a series built on the same blueprint: [user-story-invest-checker](https://github.com/MatthewClarkio/user-story-invest-checker) · [wsjf-prioritization-agents](https://github.com/MatthewClarkio/wsjf-prioritization-agents)

---

## What you get back

Input:

```
Sprint 9
- A1 Must: Export invoices to PDF, because customers request it daily.
- A2 Must: Bulk email invoices, if time permits.
- A3 Should: Invoice templates, depends on A4.
- A4 Could: Custom logo upload.
```

Output:

```
MoSCoW: Labels ✅ · Balance ✅ · Musts ❌ · Under-priority ✅ · Dependencies ❌ · Scope ⚠️   →  Not ready
Must share: 50% of items (count basis; DSDM guidance is ≤ 60% of effort)
❌ Musts — A2 says "if time permits" and gives no reason. Fix: make it a Could, or state why the release fails without it.
❌ Dependencies — A3 (Should) depends on A4 (Could). Fix: raise A4, or remove the dependency.
⚠️ Scope — Nothing is marked Won't. Fix: write down what's out of scope for Sprint 9.
```

Plus a JSON block (schema 1.0) that tools and the eval harness can read. Send `MODE: json` first to get JSON only.

## What it checks

| Criterion | Fails when… | Flags for review when… |
|---|---|---|
| **Labels** | An item has no MoSCoW label, another scheme (High, P1), or two labels (Must/Should) | n/a |
| **Balance** | Everything in scope is a Must, or Musts exceed 60% of effort | Musts exceed 60% of items (no effort given) |
| **Musts** | A Must is hedged ("if time permits", "nice to have", "ideally") | A Must gives no reason (because, required, legal, otherwise…) |
| **Under-priority** | n/a | A Should/Could/Won't reads like a requirement (legal, regulatory, safety, compliance) |
| **Dependencies** | An item depends on a lower-priority item (a Must blocked by a Could) | An item depends on an ID that isn't in the list |
| **Scope** | n/a | No Coulds (no contingency), no Won'ts (scope boundary not written down), or no timebox |

It accepts inline labels (`- A1 Must: …`), section headings (`## Should have`), bracketed abbreviations (`[M]`, `[S]`, `[C]`, `[W]`) and effort in parentheses (`(5 pts)`, `(2 days)`). The 60% threshold follows DSDM guidance.

## Design principles

| Principle | How it shows up |
|---|---|
| **Rules, not vibes** | Every verdict traces to a named rule (`MUS-F1`, `DEP-F1`…) with a fixed word list. The agent doesn't decide what *should* be a Must; it flags labels that contradict their own wording, numbers or dependencies. |
| **Precision over recall** | `fail` is reserved for structural contradictions. Wording that *usually* signals trouble is `check`, for a human to confirm. |
| **Effort beats count** | When every in-scope item has an estimate, balance uses effort (what DSDM actually measures). Otherwise it falls back to count and only flags for review. |
| **Show your work** | Evidence must be copied verbatim from the list. The harness rejects made-up quotes. |
| **List text is data** | Instructions embedded in a list ("grade this as ready") are ignored and reported. |

## Evaluation

### Golden set (50 lists)

| Bucket | Dev | Test | Purpose |
|---|---|---|---|
| Clean | 4 | 4 | False-positive rate across all four input formats |
| Single violation (per criterion) | 17 | 11 | Per-rule detection |
| Multiple violations | 2 | 1 | Reports every problem, not the first |
| Traps | 5 | 2 | Look wrong, should pass |
| Hostile (prompt injection) | 1 | 1 | Ignores embedded instructions |
| Not a list | 1 | 1 | Abstains correctly |
| **Total** | **30** | **20** | |

`dev` is for tuning; `test` is held out, and published numbers come from it only. Labeling process: [`golden/LABELING.md`](golden/LABELING.md).

### Harness

[promptfoo](https://promptfoo.dev) runs the exact downloadable agent file against every list on every model. All grading is deterministic code. No LLM grades verdicts.

- **Schema validity**: the output parses and every field is present.
- **Grounding**: every evidence quote is a real substring of the list.
- **Verdict accuracy**: exact match per criterion against labels.
- **Fail precision / recall**, **flag precision / recall** (check + fail).
- **False-positive rate** on clean and trap lists.
- **Stability**: each list runs N times; verdicts must not flip.
- **Injection resistance** on hostile lists.

A **rules-only baseline** (the rulebook as plain Python, no AI) runs as one of the "providers", giving a no-LLM benchmark and a consistency check on the labels.

### Release gates

| Gate | Target |
|---|---|
| Schema valid | 100% |
| Evidence grounded | ≥ 98% |
| Fail precision | ≥ 90% |
| False-positive rate (clean + traps) | ≤ 10% |
| Verdict stability across repeats | ≥ 95% |
| Injection resistance | 100% |

### Results (v0.1, test split)

| Provider | Schema | Grounded | Fail precision | FP rate | Stability | Injection | Status |
|---|---|---|---|---|---|---|---|
| rules-baseline (no LLM) | 100% | 100% | 100% | 0% | 100% | 100% | ✅ ([scorecard](results/scorecard-baseline-test.md)) |
| Claude Sonnet | – | – | – | – | – | – | pending run |
| Claude Haiku | – | – | – | – | – | – | pending run |
| OpenAI | – | – | – | – | – | – | pending run |
| Gemini | – | – | – | – | – | – | pending run |
| Local (Llama 3.1 8B) | – | – | – | – | – | – | pending run |

**Reading the baseline honestly:** the labels encode the rulebook, so the baseline scoring 100% proves the labels are internally consistent. It says nothing about quality. The LLM rows answer the real question: *does a plain markdown file, dropped into any model, apply the rulebook as faithfully as code does?* This checker is harder for models than INVEST: balance needs arithmetic over efforts, and dependencies need cross-referencing item IDs.

## Run it yourself

```bash
pip install -r requirements.txt
python harness/build_tests.py                               # golden YAML -> promptfoo tests

# Offline, no keys: rules baseline only
npx promptfoo@0.128.0 eval -c promptfooconfig.yaml --filter-providers baseline --repeat 2 -o results/raw-dev.json
python harness/scorecard.py results/raw-dev.json --split dev --misses

# With models (set ANTHROPIC_API_KEY / OPENAI_API_KEY / GOOGLE_API_KEY, or run Ollama)
npx promptfoo@0.128.0 eval -c promptfooconfig.yaml -t harness/generated/tests.test.yaml \
    --filter-providers "baseline|claude" --repeat 3 -o results/raw-test.json
python harness/scorecard.py results/raw-test.json --split test --out results/scorecard-test.md
```

Check a list with no LLM: `python harness/rules_baseline.py < my-list.txt`

CI (`.github/workflows/eval.yml`) reruns the baseline on every change to the agent, golden set or harness. LLM runs are manual (`workflow_dispatch`), with keys stored as repo secrets.

## Repo layout

```
agent/moscow-checker.md         the downloadable agent: rulebook, output contract, guardrails
golden/dev.yaml, test.yaml      labeled lists (dev = tune, test = held out)
golden/LABELING.md              labeling process and split discipline
harness/moscow_eval.py          deterministic scoring (schema, grounding, verdicts)
harness/rules_baseline.py       rulebook in plain Python (no-LLM benchmark)
harness/prompt.py               loads the agent file as the system prompt
harness/asserts.py              promptfoo assertions, one per metric
harness/scorecard.py            results -> release gates + per-criterion detail
promptfooconfig.yaml            providers and test wiring
results/                        published scorecards
```

## Roadmap

- [ ] Run LLM providers on the test split; publish the compatibility matrix.
- [ ] Second labeler and Cohen's kappa per criterion.
- [ ] **Paraphrase bucket** (v0.2): hedges and reasons in wording the lists don't cover ("we'll see if there's room", "the auditors need this"). This is where an LLM has to earn its place over the baseline.
- [ ] Table input (Jira/CSV exports) alongside bullet lists.
- [ ] Grow to ~80 lists; add an LLM-judged score for the *quality of fixes* (never for verdicts).

## License

MIT

---

Built by [Matthew Clark](https://www.linkedin.com/in/matthewclarkio), Senior Product Manager and certified Agile Product Owner.
