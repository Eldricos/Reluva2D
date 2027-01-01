# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Only independently authored metadata fixtures."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

spec = importlib.util.spec_from_file_location(
    "m531", Path(__file__).with_name("stafu-m531-astromap-range.py"))
m531 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m531)


class RangeTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.path = self.root / "private.zip"

    def table(self, values, fill=0x4000):
        return struct.pack("<512I", *(list(values) + [fill] * (512 - len(values))))

    def classify(self, values, length=256512, fill=0x4000):
        return m531.classify(io.BytesIO(self.table(values, fill)), length)

    def zip(self, entries):
        with zipfile.ZipFile(self.path, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for name, contents in entries:
                z.writestr(name, contents)
        return self.path

    def fixture(self):
        return self.table([0, 2048, 0xffffffff]) + bytes(256512 - 2048)

    def test_exact_boundaries_and_adjacent_values(self):
        last = 256512 - 36
        r = self.classify([0, 2047, 2048, 16383, 16384, last, last+1, 0xffffffff])
        self.assertEqual(r["buckets"], {
            "within_table": 2, "between_table_and_proposed_start": 2,
            "within_proposed_range": 506, "beyond_physical_upper_bound": 2})
        self.assertEqual(r["rejectedByM529Predicate"], 6)
        self.assertEqual(r["metadataBytesExamined"], 2048)

    def test_all_in_each_bucket(self):
        for value, bucket in zip((0, 2048, 16384, 0xffffffff), m531.BUCKETS):
            with self.subTest(bucket=bucket):
                r = self.classify([], fill=value)
                self.assertEqual(r["buckets"][bucket], 512)
                self.assertEqual(sum(r["buckets"].values()), 512)

    def test_minimum_supported_size(self):
        r = self.classify([16384, 16385], length=16384 + 36)
        self.assertEqual(r["buckets"]["beyond_physical_upper_bound"], 1)
        self.assertEqual(r["buckets"]["within_proposed_range"], 511)

    def test_unsupported_lengths_not_read(self):
        for length in (0, 16384+35, m531._astro.MAX_MEMBER_BYTES+1):
            with self.subTest(length=length):
                with patch.object(m531._astro, "exact", side_effect=AssertionError("read")):
                    self.assertEqual(m531.classify(io.BytesIO(b""), length)["status"], "unsupported_size")

    def test_short_table_rejected(self):
        with self.assertRaises(OSError):
            m531.classify(io.BytesIO(b"\x00" * 2047), 256512)

    def test_historical_match(self):
        r = self.classify([2048] * 29)
        self.assertEqual(m531.compare(r, m531.REFERENCE_CENTRAL)["status"], "MATCH")

    def test_historical_mismatch(self):
        r = self.classify([])
        self.assertEqual(m531.compare(r, m531.REFERENCE_CENTRAL)["status"], "MISMATCH")

    def test_different_identity_not_comparable(self):
        r = self.classify([2048] * 29)
        self.assertEqual(m531.compare(r, "different")["status"], "NOT_COMPARABLE")
        r["bytes"] = 1
        self.assertEqual(m531.compare(r, m531.REFERENCE_CENTRAL)["status"], "NOT_COMPARABLE")

    def test_zip_aggregate_and_preservation(self):
        self.zip([("private-subdir/ASTROMAP.DB", self.fixture())])
        before = self.path.read_bytes()
        with patch.object(zipfile.ZipFile, "extract", side_effect=AssertionError("extract")), \
             patch.object(zipfile.ZipFile, "extractall", side_effect=AssertionError("extract")):
            r = m531.archive(self.path)
        self.assertEqual(r["status"], "OK")
        self.assertEqual(r["rejectedByM529Predicate"], 3)
        self.assertEqual(r["historicalComparison"]["status"], "NOT_COMPARABLE")
        self.assertEqual(self.path.read_bytes(), before)

    def test_zip_ambiguous(self):
        self.zip([("ASTROMAP.DB", self.fixture()), ("folder/astromap.db", self.fixture())])
        self.assertEqual(m531.archive(self.path)["status"], "ambiguous")

    def test_zip_missing_and_malformed(self):
        self.zip([("unrelated", b"fixture")])
        self.assertEqual(m531.archive(self.path)["status"], "missing")
        self.path.write_bytes(b"invalid archive")
        self.assertNotEqual(m531.archive(self.path)["status"], "OK")

    def test_zip_size_cap(self):
        self.zip([("ASTROMAP.DB", self.fixture())])
        with patch.object(m531._astro, "MAX_MEMBER_BYTES", 100):
            self.assertEqual(m531.archive(self.path)["status"], "size_limit")

    def test_cli_privacy_and_aggregate(self):
        self.zip([("private-subdir/ASTROMAP.DB", self.fixture())])
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(m531.main([str(self.path)]), 0)
        body = out.getvalue()
        self.assertNotIn(str(self.path), body)
        self.assertNotIn("private-subdir", body)
        self.assertNotIn("4294967295", body)
        result = json.loads(body.splitlines()[0].removeprefix("M531_RANGE "))
        self.assertEqual(sum(result["buckets"].values()), 512)
        self.assertIn("decoderConfirmed=0", body)

    def test_cli_unavailable(self):
        self.zip([])
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(m531.main([str(self.path)]), 1)
        self.assertIn("checks=UNAVAILABLE", out.getvalue())


if __name__ == "__main__":
    unittest.main()
