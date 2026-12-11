#!/usr/bin/env python3
"""Verify the final G2 review report SHA-256.

The final line of `G2-review.md` records a SHA-256 computed over all report
bytes preceding that line. This checker recomputes it and compares.
"""

from __future__ import annotations

import hashlib
import re
import unittest
from pathlib import Path

REPORT = Path(__file__).with_name("G2-review.md")
MARKER = b"**Final report SHA-256**"


class TestReportHash(unittest.TestCase):
    def test_final_report_hash(self) -> None:
        data = REPORT.read_bytes()
        idx = data.rfind(MARKER)
        self.assertGreaterEqual(idx, 0, "final hash line missing")
        line_end = data.find(b"\n", idx)
        line = data[idx : line_end if line_end != -1 else len(data)]
        prefix = data[:idx]
        actual = hashlib.sha256(prefix).hexdigest()
        match = re.search(rb"`([0-9a-f]{64}|PENDING)`", line)
        self.assertIsNotNone(match, "final hash value missing or malformed")
        embedded = match.group(1).decode()
        if embedded == "PENDING":
            self.fail(f"embedded report hash is PENDING; computed {actual}")
        self.assertEqual(embedded, actual, f"report hash mismatch; computed {actual}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
