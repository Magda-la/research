"""ML-001: single-host, local-only variant. Python 3.12+, Unix, stdlib."""

import argparse
import json
import os
import platform
import re
import secrets
import signal
import sqlite3
import subprocess as sp
from contextlib import closing
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns as clock
from uuid import uuid4

SIZES = (1, 16, 256, 4096)
CONDITIONS = ["loop", "one", "two"]
ROUNDS = 20
LIMIT = 120
MODULE = "89d80645f57a9b139cb084f6c689e8394dc6c060c1aaf755de1c1baeeddfc61d"


def order(r):
    return CONDITIONS[::-1] if r % 2 else CONDITIONS[:]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check(items, reply, paths, prefix):
    """Reopen every ledger, independently of both execution paths."""
    expected = {j["id"]: pow(j["wasm"], 2) for j in items}
    require(len(expected) == len(items), "duplicate input")
    acknowledgements = {}
    for owner, row in reply:
        key = row["id"]
        require(
            owner in paths and key in expected and key not in acknowledgements,
            "invalid reply",
        )
        acknowledgements[key] = (owner, row)
    require(acknowledgements.keys() == expected.keys(), "missing reply")
    seen, attempts, counts = set(), set(), []
    for owner, path in paths.items():
        count = 0
        sql = (
            "SELECT id, attempt, kind, finished, result FROM missions "
            "WHERE id >= ? AND id < ?"
        )
        # All generated keys are ASCII and start with a prefix ending in '-'.
        with closing(
            sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        ) as db:
            for key, attempt, kind, finished, raw in db.execute(
                sql, (prefix, prefix + "~")
            ):
                require(key in expected and key not in seen, "unexpected ledger ID")
                require(finished is not None and raw is not None, "unfinished job")
                actual = json.loads(raw)
                require(
                    attempt
                    and attempt not in attempts
                    and actual["attempt"] == attempt,
                    "bad attempt in ledger",
                )
                require(
                    kind == "wasm" and actual["id"] == key and actual["ok"] is True,
                    "bad ledger status",
                )
                require(
                    type(actual["output"]) is int and actual["output"] == expected[key],
                    "wrong square",
                )
                host, sent = acknowledgements[key]
                require(
                    host == owner
                    and sent == actual
                    and sent["ok"] is True
                    and type(sent["output"]) is int,
                    "reply and ledger differ",
                )
                seen.add(key)
                attempts.add(attempt)
                count += 1
        counts.append(count)
    require(seen == expected.keys(), "missing ledger ID")
    return counts


class Reference:
    """Single Python loop. Match Core's reservation and receipt shape, not its isolation."""

    def __init__(self, path):
        self.paths = {"loop": path}
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE missions(id TEXT PRIMARY KEY, wave TEXT NOT NULL,
            attempt TEXT UNIQUE NOT NULL, kind TEXT NOT NULL,
            accepted INTEGER DEFAULT(unixepoch()), finished INTEGER, result TEXT);
        CREATE INDEX wave_idx ON missions(wave);
        """)

    def submit(self, items):
        start = clock()
        wave = str(uuid4())
        entries = [(x["id"], wave, str(uuid4()), "wasm") for x in items]
        with self.db:
            self.db.executemany(
                "INSERT INTO missions(id,wave,attempt,kind) VALUES(?,?,?,?)", entries
            )
        out = []
        for offset in range(0, len(items), 128):
            batch = []
            for i in range(offset, min(offset + 128, len(items))):
                n = items[i]["wasm"]
                key, _, attempt, _ = entries[i]
                row = {
                    "id": key,
                    "attempt": attempt,
                    "ok": True,
                    "output": n * n,
                    "finished_us": (clock() - start) // 1000,
                }
                out.append(("loop", row))
                batch.append((json.dumps(row, separators=(",", ":")), attempt))
            with self.db:
                self.db.executemany(
                    "UPDATE missions SET result=?, finished=unixepoch() "
                    "WHERE attempt=? AND result IS NULL",
                    batch,
                )
        return out

    def close(self):
        self.db.close()


class Fleet:
    def __init__(self, directory, count, exe, module):
        self.children = []
        self.paths = {}
        env = {"TOKIO_WORKER_THREADS": "1", "FP_ADAPTIVE": "0"}
        slots = str(2 // count)
        hosts = []
        try:
            for i in range(count):
                name, key = f"runner{i}", f"KEY_{i}"
                token = env[key] = secrets.token_hex(32)
                self.paths[name] = directory / (name + ".db")
                server = sp.Popen(
                    [exe, "serve", self.paths[name]],
                    text=True,
                    stdin=sp.DEVNULL,
                    stdout=sp.DEVNULL,
                    stderr=sp.PIPE,
                    env={
                        "FP_TOKEN": token,
                        "FP_BIND": "127.0.0.1",
                        "FP_PORT": "0",
                        "FP_RUNNER_ID": name,
                        "FP_WASM": str(module),
                        "FP_SLOTS": slots,
                        "FP_CPU_BUDGET": slots,
                        "TOKIO_WORKER_THREADS": slots,
                    },
                )
                self.children.append(server)
                match = re.fullmatch(
                    r"listening 127[.]0[.]0[.]1:([0-9]+)",
                    server.stderr.readline().strip(),
                )
                require(match, "runner did not start on loopback")
                hosts.append(
                    {
                        "id": name,
                        "url": "http://127.0.0.1:" + match[1],
                        "token_env": key,
                    }
                )
            spec = directory / "fleet.json"
            spec.write_text(json.dumps(hosts))
            self.client = sp.Popen(
                [exe, "fleet-stream", "@" + str(spec)],
                env=env,
                text=True,
                stdin=sp.PIPE,
                stdout=sp.PIPE,
                stderr=sp.DEVNULL,
            )
            self.children.append(self.client)
        except BaseException:
            self.close()
            raise

    def submit(self, items):
        self.client.stdin.write(json.dumps(items, separators=(",", ":")) + "\n")
        self.client.stdin.flush()
        report = json.loads(self.client.stdout.readline())
        require(
            report["ok"] is True
            and report["skipped"] == 0
            and report["unstarted"] == []
            and report["dynamic"] is False
            and report["trace_error"] is False,
            "incomplete wave",
        )
        rows = []
        for shard in report["shards"]:
            require(shard["ok"] is True and shard["wave"]["ok"] is True, "failed shard")
            rows.extend((shard["runner"], r) for r in shard["wave"]["results"])
        return rows

    def close(self):
        for p in reversed(self.children):
            if p.poll() is None:
                p.terminate()
            try:
                p.wait(timeout=5)
            except sp.TimeoutExpired:
                p.kill()
                p.wait(timeout=5)
            for stream in (p.stdin, p.stdout, p.stderr):
                if stream:
                    stream.close()


def timeout(*_):
    raise TimeoutError("round deadline")


def emit(output, **data):
    print(json.dumps(data, separators=(",", ":")), file=output, flush=True)


def trial(directory, n, exe, module, output, rounds, run_id):
    workers = {}
    try:
        for r in range(rounds + 1):
            for pos, name in enumerate(order(r)):
                prefix = f"{run_id}-{name}-{n}-{r}-"
                row = {"size": n, "round": r, "condition": name, "position": pos}
                t0 = clock()
                signal.setitimer(signal.ITIMER_REAL, LIMIT)
                try:
                    if not r:
                        root = directory / name
                        root.mkdir()
                        workers[name] = (
                            Reference(root / "local.db")
                            if name == "loop"
                            else Fleet(root, 1 if name == "one" else 2, exe, module)
                        )
                    ready = clock() if not r else t0
                    items = [
                        {"id": f"{prefix}{i:04}", "wasm": i} for i in range(1, n + 1)
                    ]
                    reply = workers[name].submit(items)
                    returned = clock()
                    counts = check(items, reply, workers[name].paths, prefix)
                    end = clock()
                    require(
                        counts == ([(n + 1) // 2, n // 2] if name == "two" else [n]),
                        "unexpected split",
                    )
                    require(end - t0 < LIMIT * 10**9, "deadline exceeded")
                    row.update(
                        ok=True,
                        ns=end - t0,
                        startup_ns=ready - t0,
                        readback_ns=end - returned,
                        counts=counts,
                    )
                except Exception as exc:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                    emit(
                        output,
                        **row,
                        ok=False,
                        ns=clock() - t0,
                        error=type(exc).__name__,
                    )
                    raise  # Preserve the failing row, never replay a submission.
                finally:
                    signal.setitimer(signal.ITIMER_REAL, 0)
                emit(output, **row)
    finally:
        for worker in workers.values():
            worker.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("binary", type=Path)
    cli.add_argument("module", type=Path)
    cli.add_argument("output", type=Path, help="new JSONL file, never overwritten")
    cli.add_argument(
        "--smoke", action="store_true", help="short check, not publishable measurements"
    )
    args = cli.parse_args()
    exe, module = args.binary.resolve(strict=True), args.module.resolve(strict=True)
    require(sha256(module.read_bytes()).hexdigest() == MODULE, "wrong square.wat")
    version = sp.check_output([exe, "--version"], env={}, text=True, timeout=10).strip()
    require(version == "flashpoint 0.2.0", "use Core v0.2.0")
    signal.signal(signal.SIGALRM, timeout)
    run_id = secrets.token_hex(4)
    os.umask(0o077)
    with args.output.open("x") as output:
        emit(
            output,
            study="ML-001-local-v1",
            smoke=args.smoke,
            run_id=run_id,
            utc=datetime.now(UTC).isoformat(),
            os=platform.system(),
            release=platform.mac_ver()[0] or platform.release(),
            arch=platform.machine(),
            cpus=os.cpu_count(),
            load=os.getloadavg(),
            python=platform.python_version(),
            sqlite=sqlite3.sqlite_version,
            binary=sha256(exe.read_bytes()).hexdigest(),
            version=version,
            module=MODULE,
            harness=sha256(Path(__file__).read_bytes()).hexdigest(),
        )
        for n in SIZES:
            with TemporaryDirectory(prefix="ml001-") as folder:
                trial(
                    Path(folder),
                    n,
                    exe,
                    module,
                    output,
                    1 if args.smoke else ROUNDS,
                    run_id,
                )
        emit(
            output,
            complete=True,
            load=os.getloadavg(),
            utc=datetime.now(UTC).isoformat(),
        )


if __name__ == "__main__":
    main()
