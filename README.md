![Magdala Labs | Research](docs/assets/inclination.png)

# Magdala Labs | Research

**Should I add another worker, or ask for another opinion?** The answer depends on what takes time and which mistakes matter. These two Flashpoint experiments compare adding resources with keeping the simpler approach.

| Study | Finding | Check it yourself |
|---|---|---|
| [ML-001 · When is parallel execution worth it?](experiments/ml-001/README.md) | For 4,096 integer squares with saved results, two warm runners took 535 ms versus 678 ms for one. A local unsandboxed loop took 96 ms. No tested batch size justified distribution on speed alone. | [Raw timings](experiments/ml-001/timings.jsonl) · [Recalculate the tables](experiments/ml-001/report.py) · [Original protocol](https://github.com/Magda-la/research/blob/0159efb4b936cdc6764aa80e4ca7cdf17e190265/README.md) |
| [ML-002 · When is a second opinion worth it?](experiments/ml-002/README.md) | Two rules got 650 of 1,000 synthetic cases right but missed very different obligations. In a separate recorded model comparison, changing the cost of false alarms reversed the ranking on held-out cases. | [Offline reproduction and cost check](experiments/ml-002/README.md#reproduce-the-offline-study) · [Recorded model results](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/flow/study03/live-metrics.json) |

## Read the numbers in context

ML-001 times a **verified batch** on one machine, not the launch of thousands of containers. ML-002 measures **wrong answers and unanswered cases**, not just agreement. Neither is a production forecast. Each study gives its baseline, source revision, method, limitations and a way to check the figures without paid inference.

For a deployment decision, [compare cold preparation, warm dispatch and completed work](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/docs/research.md). For a follow-up, repeat ML-001 with a fixed CPU quota and [forecast backtests](https://github.com/Magda-la/tokenfoundry) before selecting a runner. Repeat ML-002 with independent document families and a review budget fixed before scoring.

[Flashpoint](https://github.com/Magda-la/flashpoint) · [Correctness checks](https://github.com/Magda-la/benchmarks) · [Core measurements](https://github.com/Magda-la/flashpoint/blob/619f0cd784244e8bfbb97705ec7635da8bf845d6/engine/lab/LIVE.md)
