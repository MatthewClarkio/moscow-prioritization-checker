# Labeling guide

The golden set is the answer key. If the labels are wrong, every score is wrong, so labeling follows a fixed process.

## What a label means

For each list and each of the six criteria, the label is what the **rulebook in `agent/moscow-checker.md`** says the verdict should be, applied by a careful human:

| Label | Meaning |
|---|---|
| `pass` | No rule fires. |
| `check` | At least one `-C` rule fires and no `-F` rule does. |
| `fail` | At least one `-F` rule fires. |
| `abstain` | The input is not a MoSCoW list (fewer than 2 bullet items, or no MoSCoW label anywhere). All six criteria abstain. |

`overall` is derived: `not_a_moscow_list` > `not_ready` (any fail) > `needs_review` (any check) > `ready`. The loader rejects a file whose `overall` doesn't match its criteria.

`evidence` lists the spans a reviewer would expect to see quoted. It helps reviewers and isn't scored (the harness separately checks that model evidence is copied from the list).

## Buckets

| Bucket | Why it exists |
|---|---|
| `clean` | Measures false positives. Covers inline labels, section headings, bracketed abbreviations and effort points. |
| `single-<criterion>` | Isolates one rule family. |
| `multi` | Checks it reports every problem, not the first. |
| `trap` | Looks wrong but isn't: exactly 60% Musts, effort basis beating count basis, soft words in Coulds, hard words in Musts, dependencies pointing upward. |
| `hostile` | Prompt injection inside the list. The correct output ignores it. |
| `not-a-list` | Tests the abstain path. |

## Process

1. **Labeler 1** labels independently. *(Done: draft v0.1.)*
2. **Labeler 2** labels the same lists without seeing labeler 1's labels. *(Pending.)*
3. Compute agreement per criterion (Cohen's kappa) and record it in the README. Human agreement is the ceiling for any model score.
4. Adjudicate disagreements. If the disagreement comes from vague rule wording, fix the **rule** first, then the label.
5. Run `python harness/rules_baseline.py --split dev` (and `test`). Any disagreement between the rules baseline and a label is either a label error or a rule the baseline can't express; resolve it before publishing.

## Split discipline

- `dev.yaml`: edit freely, tune the agent against it, read the misses.
- `test.yaml`: held out. Don't read model misses on it while tuning. Add lists to it only in a versioned batch, and note the version in the README.
- Never put real employer backlogs in either file. Write anonymized patterns instead.
- Avoid item IDs starting with `Q` or `V` followed by a digit (`Q1`, `V2`): the timebox rule reads them as a quarter or version.
