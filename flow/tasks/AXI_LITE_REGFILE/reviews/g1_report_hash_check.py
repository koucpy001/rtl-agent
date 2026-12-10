#!/usr/bin/env python3
"""Verify the final self-hash recorded in reviews/G1-review.md."""

import hashlib
import re
import unittest
from pathlib import Path


class ReportHashCheck(unittest.TestCase):
    def test_final_hash(self):
        report = (Path(__file__).resolve().parent / "G1-review.md").read_text(
            encoding="utf-8"
        )
        marker = "\n\n**Final report SHA-256**"
        self.assertIn(marker, report)
        prefix, tail = report.split(marker, 1)
        match = re.search(r"`([0-9a-f]{64})`", tail)
        self.assertIsNotNone(match)
        stated = match.group(1)
        actual = hashlib.sha256((prefix + "\n").encode("utf-8")).hexdigest()
        self.assertEqual(actual, stated)


if __name__ == "__main__":
    unittest.main(verbosity=2)
