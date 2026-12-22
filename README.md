![Magdala Labs | Research](docs/assets/inclination.png)

# Magdala Labs | Research

## ML-001 · When is parallel execution worth it?

**Question.** At what batch size, if any, does distributing a fixed computation reduce time to a verified answer? This is a proposed experiment, not a performance claim.

### Protocol

1. Use the [Flashpoint square module](https://github.com/Magda-la/flashpoint/blob/main/engine/examples/square.wat). Generate consecutive integers from 1 through N for N = 1, 16, 256 and 4,096. Use distinct job identifiers per run. Split oversized waves to respect the configured limit, recording the limit.
2. Compare a local integer loop with equivalent result persistence, one Flashpoint runner and two runners. Keep the module, inputs and total CPU budget fixed. Record host specifications, software revisions, slot limits, process startup, storage, network and background load.
3. Run a cold trial separately. For warm measurements, run 20 paired rounds per size, alternating order. Time from input preparation through reading every saved result. Set a 120-second deadline per round and retain failures.
4. An independent checker must match every identifier exactly once and compare each result with the square of its original input. A missing, duplicated or wrong answer fails the round. Never silently resubmit uncertain jobs.
5. Publish raw timings and failures, median and p95 per condition, and paired differences. Report a crossover only if both parallel conditions have complete verified runs and the faster configuration beats the best local baseline at two consecutive sizes. Otherwise report no demonstrated crossover.

### Interpretation

This measures scheduling and persistence overhead for tiny deterministic jobs. It says nothing about AI inference speed or forecast quality. A follow-up should repeat the comparison on independent forecast backtests before selecting an execution policy for [TokenFoundry](https://github.com/Magda-la/tokenfoundry).

[Existing Flashpoint measurements](https://github.com/Magda-la/flashpoint/blob/main/engine/lab/LIVE.md) · [Correctness checks](https://github.com/Magda-la/benchmarks)
