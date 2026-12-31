# ML-002 · When is a second opinion worth it?

**On these held-out cases, asking another model prevented nine misses but caused one extra false alarm.** If a false alarm costs more than nine misses, that trade is unfavourable even before counting the extra computation. This is a break-even point for these cases, not a universal model ranking.

[Study design](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/flow/study03/README.md) · [Offline results](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/flow/study03/results.json) · [Recorded inference](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/flow/study03/FULL.md) · [Scored metrics](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/flow/study03/live-metrics.json)

## What was the decision?

A signature was due by **31 March 2030 inclusive**. Flag a form for follow-up if the signature was still missing at that cut-off. A false alarm means chasing a signed form. A miss means overlooking an outstanding form. A third outcome, *review*, is unresolved work, not a negative answer.

The [generator](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/flow/study03/study.py) creates 1,000 fictional histories before producing the documents. Half the forms are outstanding. A dated register and a memo can contradict each other, one can be missing, or neither may be present. The recorded model prompt gives the register precedence. The gold answers stay out of the inputs. No messages are sent and no records are updated.

## Experiment A: change the rule, keep the evidence fixed

The offline experiment uses literal matches for `awaiting` and `signed`, not models. With both sources available, changing which signal wins a conflict changes **who gets the wrong answer**, not the total number correct. The third row changes the evidence as well as the rule.

| Evidence and rule | Correct | False alarms | Misses | Review |
|---|---:|---:|---:|---:|
| All available sources, favour outstanding | 650 | 200 | 50 | 100 |
| All available sources, favour signed | 650 | 50 | 200 | 100 |
| Register only, require agreement | 500 | 0 | 0 | 500 |

The last rule made no errors **on the half it decided**. A team able to check only 100 forms would have 400 too many to review. For example, the phrase “Previously awaiting; now signed” contains both signals. Detecting both words is not the same as understanding their order.

Each case goes through six stages in three evidence views: all sources, register only and memo only. That makes 18,000 records, **not** 18,000 independent cases. The four decision rules in each view give 12 scored policies. The [reference test](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/flow/study03/test_results.py) independently derives the counts from the generated texts.

## Experiment B: add a reviewer only on disagreement

These are **previously recorded local model results**, not calls made by the offline reproduction. The single-model baseline is Qwen 3 0.6B. The alternative asks both Qwen and Gemma 3 1B to review each of the 900 cases with evidence. Llama 3.2 3B then reviews their 551 disagreements without seeing the earlier answers. The 100 forms without evidence stay unresolved.

| Policy, all 1,000 cases | Correct | False alarms | Misses | Review | Calls | Tokens |
|---|---:|---:|---:|---:|---:|---:|
| Qwen alone | 767 | 16 | 117 | 100 | 900 | 193,800 |
| Two reviewers, then escalate disagreements | 775 | 17 | 108 | 100 | 2,351 | 501,197 |

Eight more correct answers required 1,451 additional calls and 307,397 additional tokens. That is the cost of the **whole alternative**, not just the third model. Gemma flagged all evidenced forms. Its agreement with another reviewer is not independent confirmation of the underlying facts.

### Which errors matter most?

The first 200 shuffled cases were used for calibration. The comparison below uses the other 800. The three measures are counts of false alarms, misses and reviews. Multiply each count by its penalty and add. Lower loss is better.

| Held-out rule | False alarms | Misses | Review | Equal weights (1, 1, 1) | Expensive false alarms (10, 1, 2) |
|---|---:|---:|---:|---:|---:|
| Qwen alone | 14 | 95 | 81 | 190 | **397** |
| Escalation | 15 | 86 | 81 | **182** | 398 |

The difference, escalation minus Qwen, is `1 × false-alarm cost − 9 × miss cost`. The review cost cancels because both leave 81 forms for review. At a ratio of nine to one the two policies tie. This calculation excludes computation. The one-unit reversal in the last column is a sensitivity result, not a statistically established winner.

The two policies and a third rule tied in calibration for both penalty tables. The tie-break selected escalation, not a unique winner. The templates repeat, a development sample overlapped calibration and an interrupted remote attempt was excluded from the scored run. The token totals do not include that attempt, probes, energy, hardware or human review. These are illustrative loss units, not dollars. Do not authorise action from this experiment.

## Reproduce the offline study

Use Python 3.12, Git, a C toolchain and stable Rust supporting edition 2024 on a trusted Unix machine. Fetching source and Cargo dependencies may require a network. The experiment itself needs no model, API key, GPU or container. Start from an empty directory. The checkout is pinned so later changes to `main` do not change the question.

```sh
set -eu
umask 077
git clone https://github.com/Magda-la/flashpoint.git flashpoint-study
cd flashpoint-study
git checkout --detach 619f0cd784244e8bfbb97705ec7635da8bf845d6
test "$(git rev-parse HEAD)" = 619f0cd784244e8bfbb97705ec7635da8bf845d6
cd flow
cargo build --release --locked --target-dir target
cd study03
python3.12 -B -m unittest -v
python3.12 -B study.py
```

In this fresh checkout there should be one `runs/offline-*` directory. From the same `study03` directory, check the new ledger and compare the counts. A different compiler or build path can change the executable digest. The check reports that difference while comparing every other field. The second part recalculates the two **recorded** loss columns from the aggregate counts, not by rerunning any model.

```sh
set -eu
set -- runs/offline-*
test "$#" = 1 && test -f "$1/results.json" || exit 1
../target/release/flashpoint-flow verify "$1/ledger" >/dev/null
python3.12 -IB - "$1/results.json" <<'PY'
import json
import sys
from pathlib import Path

def load(path):
    return json.loads(Path(path).read_text())

recorded, fresh = load('results.json'), load(sys.argv[1])
print('Same binary digest:', recorded.pop('binary') == fresh.pop('binary'))
if fresh != recorded or fresh['mode'] != 'offline' or fresh['models']:
    raise SystemExit('Offline results differ; inspect both files')
print(fresh['n'], 'cases;', fresh['records'], 'records;', len(fresh['policies']), 'policies')
metrics = load('live-metrics.json')
for table in ['balanced', 'precision']:
    risk = metrics['risk'][table]
    for policy in ['second', 'escalate']:
        row = risk['holdout'][policy]
        loss = sum(row[k] * risk['penalties'][k] for k in ('fp', 'fn', 'review'))
        if row['n'] != 800 or loss != row['loss']:
            raise SystemExit('Inconsistent holdout')
        print(table, policy, loss)
PY
```

Expected: 1,000 cases, 18,000 records and 12 policies, then `190`, `182`, `397`, `398`. Keep the run private for inspection. This procedure checks the offline answers and published arithmetic; it does not reconstruct the original live model receipts.

**Next test:** freeze the cost of each mistake and the available review capacity before scoring, then hold out entire document families. Compare the simplest acceptable single reviewer against selective escalation, including the cost of unresolved work.

[Research index](../../README.md) · [ML-001: the cost of adding a runner](../ml-001/README.md)
