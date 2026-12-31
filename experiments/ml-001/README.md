# ML-001 · When is parallel execution worth it?

**For integer squares on one machine, keep the loop.** If isolation is already required, two warm Flashpoint processes beat one at the larger sizes in this run. At 4,096 jobs their median fell from 678 ms to 535 ms. The single local loop saved and checked the same number of answers in 96 ms. It supplied neither a sandbox nor a network service.

[Original protocol](https://github.com/Magda-la/research/blob/0159efb4b936cdc6764aa80e4ca7cdf17e190265/README.md) · [Raw timings](timings.jsonl) · [Aggregates](summary.json) · [Harness](run.py) · [Analysis](report.py)

## Warm results

Elapsed milliseconds per batch, **median / p95** over 20 paired rounds. Lower is better. The last column counts rounds where the two-runner configuration beat one runner. All 252 measurements, cold and warm, passed. Of 275,247 independently checked receipts, 183,498 came from Flashpoint and the rest from the reference loop. These are not counts of containers or agents.

| Jobs | Local Python + SQLite | One runner, two slots | Two runners, one slot each | Two faster |
|---:|---:|---:|---:|---:|
| 1 | 0.359 / 0.543 | 0.826 / 0.999 | 0.970 / 1.123 | 1/20 |
| 16 | 0.469 / 0.730 | 1.629 / 2.337 | 2.352 / 6.371 | 1/20 |
| 256 | 3.231 / 8.361 | 20.155 / 54.078 | 17.303 / 44.746 | 12/20 |
| 4,096 | 96.078 / 226.698 | 677.510 / 1,417.780 | 535.416 / 812.031 | 16/20 |

**No crossover against the local baseline.** The protocol requires complete verified runs and the same runner configuration to beat the local median at two consecutive sizes. Neither beat it at any size. The two-runner median was 21% lower than the one-runner median at 4,096 jobs, but that is a different comparison. The second process lost four of those 20 rounds.

### What the paired rounds show

Subtract the two timings **within each round**, then take the median / p95 of those differences in ms. A negative number favours the left side. The median of paired differences need not equal the difference between medians.

| Jobs | One minus loop | Two minus loop | Two minus one |
|---:|---:|---:|---:|
| 1 | 0.473 / 0.611 | 0.607 / 0.734 | 0.141 / 0.339 |
| 16 | 1.213 / 1.832 | 1.790 / 5.898 | 0.778 / 4.209 |
| 256 | 16.043 / 51.411 | 11.774 / 42.290 | -1.598 / 17.616 |
| 4,096 | 620.144 / 1,292.165 | 442.011 / 686.416 | -153.000 / 145.948 |

### First use, measured separately

One observation per cell in ms. Includes initial database setup, plus launching the runner(s) and client for Flashpoint. Servers start sequentially. The Python interpreter is already running in all conditions. These are fresh processes and ledgers, **not** a cold OS cache, a Docker image pull or a distribution of startup times.

| Jobs | Loop | One | Two |
|---:|---:|---:|---:|
| 1 | 1.366 | 17.441 | 21.797 |
| 16 | 1.621 | 20.339 | 27.435 |
| 256 | 3.598 | 40.783 | 62.682 |
| 4,096 | 42.363 | 309.983 | 597.284 |

## What ran

- 31 December 2026 UTC. Apple M4 Max, 14 CPU cores, 36 GiB unified memory, arm64 macOS 26.7.3, internal APFS SSD. Shared workstation, not a dedicated lab. One-minute load averages were 3.68 at the start and 4.66 at the end. The first and last JSONL lines also record the longer averages.
- [Core v0.2.0](https://github.com/Magda-la/flashpoint/tree/c2f64a2f2da0ec43c1031ed6665f49a6b7b6569e/engine), locked release build, Rust 1.95.0. Python 3.12.12, Python SQLite 3.53.4. Core uses its own bundled SQLite. Binary, module and harness digests are in the header.
- Single-host variant. One or two persistent `serve` processes, separate ledgers and a persistent `fleet-stream` client on IPv4 loopback. No cloud, GPU, model, Docker or external service. Unique ephemeral tokens. No adaptive scheduling or work stealing. The server totals for slots, advertised CPU budgets and Tokio worker threads were each two. One additional client worker was used in both configurations. At size one, the second runner was probed but received no job.
- These are application settings, **not a fixed OS CPU quota**. Additional blocking threads, client overhead, two independent writers and different languages matter. This is not a comparison of equally provisioned physical hosts. It cannot identify which of these factors caused the difference.
- The reference loop reserves each mission with an attempt ID, computes in process and writes JSON receipts in SQLite WAL mode. It uses transactions of up to 128 completions. Core groups ready results into chunks of up to 128; it can commit smaller chunks. Persistence and verification have similar goals, not identical I/O costs. No durability-after-power-loss claim.

## How the clock and checks work

1. Generate integers `1..N` and unique job IDs. Each size uses fresh ledgers and starts with a separate cold round. Warm order alternates *two, one, loop* and *loop, one, two*. No waves exceed the 10,000-job limit. The loopback runs use only the pinned [square module](https://github.com/Magda-la/flashpoint/blob/v0.2.0/engine/examples/square.wat).
2. Warm time starts before preparing inputs and ends after independently reopening every ledger read-only. Check the complete set of replies, owner, unique attempt and job IDs, completion, result type and square against the original integer. A duplicated, missing, wrong or unfinished receipt fails the round. For cold runs, setup begins inside the timer. Shutdown and removal of disposable data are outside it.
3. `ns` is the full elapsed time, including `readback_ns` and, on first use, `startup_ns`. For each condition the deadline is 120 seconds. A failure is written to the JSONL and stops the experiment without resubmission. An incomplete or smoke run cannot become a published result. The published observations contain counts and times, not the temporary databases. Re-running verifies new receipts, not the originals.
4. The p95 is the nearest rank (19th of 20). This is descriptive, with no confidence interval. Do not extrapolate these numbers to inference, hostile tenants, cold containers or multi-host capacity.

## Reproduce on a trusted Unix machine

Requirements: Python 3.12+, SQLite with `unixepoch()`, Git, stable Rust, C build tools and `protoc`. Run the following from this directory. Use an approved local temporary filesystem. The harness binds only to loopback and will not overwrite a measurement file.

```sh
set -eu
umask 077
work=$(mktemp -d)
git clone --branch v0.2.0 --depth 1 https://github.com/Magda-la/flashpoint.git "$work/flashpoint"
test "$(git -C "$work/flashpoint" rev-parse HEAD)" = c2f64a2f2da0ec43c1031ed6665f49a6b7b6569e
engine="$work/flashpoint/engine"
(cd "$engine" && cargo build --locked --release --target-dir "$engine/target")
python3.12 -B -m unittest -v test_study
python3.12 -B report.py timings.jsonl > "$work/recorded.json"
cmp summary.json "$work/recorded.json"
python3.12 -B run.py "$engine/target/release/flashpoint" "$engine/examples/square.wat" "$work/local.jsonl"
python3.12 -B report.py "$work/local.jsonl"
```

For a connectivity check only, add `--smoke` to `run.py` with a different output path; do not include that file in analysis. Keep the raw file even on failure. New timings will differ. Remove only your own scratch checkout and output when finished.

**Next experiment:** hold total CPU with an enforced quota, vary work per job, and measure independent forecast backtests including scoring and persistence. Only then choose an execution policy for [TokenFoundry](https://github.com/Magda-la/tokenfoundry). A faster square is not a better forecast.
