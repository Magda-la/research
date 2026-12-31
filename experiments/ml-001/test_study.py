"""Offline tests. The timing fixtures below are not measurement data."""

import json
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from report import crossover, stats, summarise
from run import Reference, check, order


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "test.db"
        self.worker = Reference(self.db)
        self.addCleanup(self.worker.close)
        self.items = [{"id": "r-a", "wasm": 1}, {"id": "r-b", "wasm": 2}]
        self.reply = self.worker.submit(self.items)

    def verify(self):
        return check(self.items, self.reply, self.worker.paths, "r-")

    def test_round_trip_and_duplicate(self):
        self.assertEqual(self.verify(), [2])
        with self.assertRaises(sqlite3.IntegrityError):
            self.worker.submit(self.items)

    def test_missing_and_duplicate(self):
        for bad in (self.reply[:1], self.reply + self.reply[:1]):
            with self.assertRaisesRegex(ValueError, "reply"):
                check(self.items, bad, self.worker.paths, "r-")

    def test_unfinished(self):
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE missions SET finished=NULL WHERE id='r-b'")
        with self.assertRaisesRegex(ValueError, "unfinished"):
            self.verify()

    def test_disagreeing_attempt(self):
        self.reply[0][1]["attempt"] = "another"
        with self.assertRaisesRegex(ValueError, "ledger"):
            self.verify()

    def test_bad_square_in_both_places(self):
        for value in (True, 16):
            row = self.reply[0][1]
            row["output"] = value
            with sqlite3.connect(self.db) as db:
                db.execute(
                    "UPDATE missions SET result=? WHERE id=?",
                    (json.dumps(row), row["id"]),
                )
            with self.assertRaisesRegex(ValueError, "square"):
                self.verify()

    def test_duplicate_across_runners(self):
        with self.assertRaisesRegex(ValueError, "ledger"):
            check(self.items, self.reply, dict(self.worker.paths, extra=self.db), "r-")


class ReportingTests(unittest.TestCase):
    def test_nearest_rank(self):
        self.assertEqual(stats(list(range(1, 21))), {"median": 10.5, "p95": 19})

    def test_two_consecutive_wins_required(self):
        self.assertFalse(crossover([True, False, True, False]))
        self.assertTrue(crossover([False, True, True, False]))

    def test_no_crossover_on_failure_or_missing_row(self):
        data = [
            {
                "size": n,
                "round": r,
                "condition": c,
                "ns": (3 - i) * 1000,
                "startup_ns": int(r == 0),
                "readback_ns": 100,
                "counts": [n] if c != "two" else [(n + 1) // 2, n // 2],
                "ok": True,
                "position": order(r).index(c),
            }
            for n in (1, 16, 256, 4096)
            for r in range(21)
            for i, c in enumerate(["loop", "one", "two"])
        ]
        self.assertTrue(summarise(data)["crossover"])
        self.assertEqual(summarise(data)["sizes"]["16"]["two-loop"]["median"], -2000)
        with self.assertRaises(ValueError):
            summarise(data[:-1])
        with self.assertRaises(ValueError):
            summarise(data + data[:1])
        data[-1]["ok"] = False
        self.assertFalse(summarise(data)["crossover"])
