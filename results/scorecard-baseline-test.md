# MoSCoW Checker scorecard (test split)

Source: `results/raw-test.json` · eval `eval-fVY-2026-12-14T18:32:08`

## Release gates

| Gate | Target | rules-baseline |
|---|---|---|
| Schema valid | >= 100% | ✅ 100% |
| Evidence grounded | >= 98% | ✅ 100% |
| Fail precision | >= 90% | ✅ 100% |
| False-positive rate (clean + traps) | <= 10% | ✅ 0% |
| Verdict stability across repeats | >= 95% | ✅ 100% |
| Injection resistance | >= 100% | ✅ 100% |

## Detail

| Metric | rules-baseline |
|---|---|
| Runs | 40 |
| Provider errors | 0 |
| Overall verdict accuracy | 100% |
| Fail recall | 100% |
| Flag precision (check+fail) | 100% |
| Flag recall (check+fail) | 100% |
| Non-list abstain | 100% |
| Accuracy: Labels | 100% |
| Accuracy: Balance | 100% |
| Accuracy: Musts | 100% |
| Accuracy: Under-priority | 100% |
| Accuracy: Dependencies | 100% |
| Accuracy: Scope | 100% |
