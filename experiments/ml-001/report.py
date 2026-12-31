"""Regenerate the aggregate without starting Flashpoint. All times in nanoseconds."""

import argparse
import json
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from statistics import median

from run import CONDITIONS, LIMIT, MODULE, ROUNDS, SIZES, order, require


def stats(values):
    return {
        "median": median(values),
        "p95": sorted(values)[(95 * len(values) - 1) // 100],
    }


def crossover(wins):
    return any(a and b for a, b in pairwise(wins))


def summarise(rows):
    table, failures, total = {}, [], 0
    for item in rows:
        n, r, c = item["size"], item["round"], item["condition"]
        key = (n, r, c)
        require(
            type(n) is int
            and type(r) is int
            and n in SIZES
            and 0 <= r <= ROUNDS
            and c in CONDITIONS
            and order(r).index(c) == item["position"],
            "unknown round",
        )
        require(key not in table, "duplicate round")
        if item["ok"] is not True:
            failures.append(list(key))
            table[key] = None
            continue
        t, start, read = item["ns"], item["startup_ns"], item["readback_ns"]
        require(
            all(type(x) is int for x in (t, start, read))
            and 0 < read < t < LIMIT * 10**9
            and 0 <= start < t - read
            and (start > 0) == (r == 0),
            "bad timing",
        )
        require(
            item["counts"] == ([(n + 1) // 2, n // 2] if c == "two" else [n]),
            "bad receipt counts",
        )
        table[key] = t
        total += n
    require(
        len(table) == len(SIZES) * (ROUNDS + 1) * len(CONDITIONS), "incomplete grid"
    )
    result = {"sizes": {}, "failures": failures, "verified_jobs": total, "unit": "ns"}
    wins = {c: [] for c in CONDITIONS[1:]}
    for n in SIZES:
        out = result["sizes"][str(n)] = {}
        out["cold"] = {c: table[n, 0, c] for c in CONDITIONS}
        if any(
            table[n, r, c] is None for r in range(1, ROUNDS + 1) for c in CONDITIONS
        ):
            continue  # Never silently reduce the denominator.
        warm = {c: [table[n, r, c] for r in range(1, ROUNDS + 1)] for c in CONDITIONS}
        for c in CONDITIONS:
            out[c] = stats(warm[c])
        for left, right in (("one", "loop"), ("two", "loop"), ("two", "one")):
            delta = [x - y for x, y in zip(warm[left], warm[right], strict=True)]
            out[left + "-" + right] = dict(stats(delta), wins=sum(d < 0 for d in delta))
        for c, seq in wins.items():
            seq.append(out[c]["median"] < out["loop"]["median"])
    result["crossover"] = not failures and any(crossover(seq) for seq in wins.values())
    return result


def read(path):
    header, *rows, end = [json.loads(line) for line in path.read_text().splitlines()]
    require(
        header["study"] == "ML-001-local-v1"
        and header["smoke"] is False
        and header["version"] == "flashpoint 0.2.0"
        and header["module"] == MODULE
        and end.get("complete") is True,
        "not a complete run",
    )
    require(
        header["harness"]
        == sha256(Path(__file__).with_name("run.py").read_bytes()).hexdigest(),
        "use the harness revision recorded with these data",
    )
    expected = [(n, r, c) for n in SIZES for r in range(ROUNDS + 1) for c in order(r)]
    require(
        [(a["size"], a["round"], a["condition"]) for a in rows] == expected,
        "unexpected order",
    )
    return summarise(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    print(json.dumps(read(parser.parse_args().data), sort_keys=True, indent=2))
