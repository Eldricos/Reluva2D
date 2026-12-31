# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Original metadata fixtures only; no actual database contents."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

spec = importlib.util.spec_from_file_location(
    "m529", Path(__file__).with_name("stafu-m529-astro-metadata.py"))
m529 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m529)


class AstroTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.zpath = self.root / "private.zip"

    def astro(self, a=20, b=44, size=m529.ASTRO_STRINGS + 1):
        data = bytearray(size)
        if size >= m529.ASTRO_COUNTS + 8:
            struct.pack_into("<II", data, m529.ASTRO_COUNTS, a, b)
        return bytes(data)

    def amap(self, mutate=None, size=m529.MAP_DATA_START + m529.TABLE_COUNT * m529.HEADER_SPAN):
        data = bytearray(size)
        if size >= m529.TABLE_BYTES:
            offsets = [m529.MAP_DATA_START + i * m529.HEADER_SPAN for i in range(m529.TABLE_COUNT)]
            if mutate:
                mutate(offsets)
            struct.pack_into("<512I", data, 0, *offsets)
        return bytes(data)

    def evaluate(self, name, data):
        return m529.evaluate(name, io.BytesIO(data), len(data))

    def zip(self, entries):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.zpath, "w", compression=zipfile.ZIP_DEFLATED) as z:
                for name, data in entries:
                    z.writestr(name, data)
        return self.zpath

    def test_astro_valid_bounds(self):
        r = self.evaluate("astro.db", self.astro())
        self.assertEqual(set(r["claims"].values()), {"PASS"})
        self.assertEqual(r["metadataBytesExamined"], 8)

    def test_astro_station_region_short_of_boundary(self):
        r = self.evaluate("astro.db", self.astro(1, 1))
        self.assertEqual(r["claims"]["station_span_fits_before_strings"], "PASS")
        self.assertEqual(r["claims"]["station_span_exact"], "REJECT")

    def test_astro_station_region_overflow(self):
        r = self.evaluate("astro.db", self.astro(0xffffffff, 0xffffffff))
        self.assertEqual(r["claims"]["station_span_fits_before_strings"], "REJECT")
        self.assertEqual(r["claims"]["station_span_exact"], "REJECT")

    def test_astro_short_prefix(self):
        r = self.evaluate("astro.db", self.astro(size=m529.ASTRO_BODY_START))
        self.assertEqual(r["claims"]["sector_system_spans_fit"], "PASS")
        self.assertEqual(r["claims"]["fixed_prefix_fits"], "REJECT")
        self.assertEqual(r["claims"]["station_span_exact"], "UNAVAILABLE")
        self.assertEqual(r["metadataBytesExamined"], 0)

    def test_map_valid_table(self):
        r = self.evaluate("astromap.db", self.amap())
        self.assertEqual(set(r["claims"].values()), {"PASS"})
        self.assertEqual(r["metadataBytesExamined"], 2048)
        self.assertEqual(r["inBoundsEntries"], 512)

    def test_map_no_order_assumption(self):
        r = self.evaluate("astromap.db", self.amap(lambda a: a.reverse()))
        self.assertEqual(set(r["claims"].values()), {"PASS"})

    def test_map_out_of_bounds(self):
        r = self.evaluate("astromap.db", self.amap(lambda a: a.__setitem__(0, 0xffffffff)))
        self.assertEqual(r["claims"]["all_record_headers_in_bounds"], "REJECT")
        self.assertEqual(r["inBoundsEntries"], 511)
        self.assertEqual(r["claims"]["record_header_spans_disjoint"], "UNAVAILABLE")

    def test_map_duplicate(self):
        r = self.evaluate("astromap.db", self.amap(lambda a: a.__setitem__(1, a[0])))
        self.assertEqual(r["claims"]["distinct_offsets"], "REJECT")
        self.assertEqual(r["distinctEntries"], 511)
        self.assertEqual(r["claims"]["record_header_spans_disjoint"], "UNAVAILABLE")

    def test_map_overlap(self):
        r = self.evaluate("astromap.db", self.amap(lambda a: a.__setitem__(1, a[0]+1)))
        self.assertEqual(r["claims"]["distinct_offsets"], "PASS")
        self.assertEqual(r["claims"]["record_header_spans_disjoint"], "REJECT")

    def test_map_minimum_offset(self):
        r = self.evaluate("astromap.db", self.amap(lambda a: a.__setitem__(0, a[0]+1)))
        self.assertEqual(r["claims"]["minimum_offset_matches_data_start"], "REJECT")

    def test_map_short_table(self):
        r = self.evaluate("astromap.db", self.amap(size=2047))
        self.assertEqual(r["claims"]["offset_table_fits"], "REJECT")
        self.assertEqual(r["metadataBytesExamined"], 0)
        self.assertEqual(r["claims"]["distinct_offsets"], "UNAVAILABLE")

    def test_size_limit_before_read(self):
        with patch.object(m529, "MAX_MEMBER_BYTES", 1):
            r = self.evaluate("astromap.db", self.amap())
        self.assertEqual(r["status"], "size_limit")
        self.assertEqual(r["metadataBytesExamined"], 0)

    def test_loose_casefold_and_missing(self):
        path = self.root / "ASTRO.DB"
        path.write_bytes(self.astro())
        before = path.read_bytes()
        r = m529.loose(self.root)
        self.assertEqual(r["resources"]["astro.db"]["status"], "OK")
        self.assertEqual(r["resources"]["astromap.db"]["status"], "missing")
        self.assertEqual(path.read_bytes(), before)

    def test_loose_root_missing(self):
        self.assertEqual(m529.loose(self.root / "missing")["status"], "root_unavailable")

    def test_loose_links_excluded(self):
        target = self.root / "other"
        target.write_bytes(self.astro())
        try:
            (self.root / "astro.db").symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertEqual(m529.loose(self.root)["resources"]["astro.db"]["status"],
                         "unsupported_entry")

    def test_zip_both_members_and_preservation(self):
        self.zip([("ASTRO.DB", self.astro()), ("folder/ASTROMAP.DB", self.amap()),
                  ("unrelated.bin", b"original fixture")])
        before = self.zpath.read_bytes()
        with patch.object(zipfile.ZipFile, "extract", side_effect=AssertionError("extract")), \
             patch.object(zipfile.ZipFile, "extractall", side_effect=AssertionError("extract")):
            result = m529.archive(self.zpath)
        self.assertEqual(result["status"], "OK")
        self.assertEqual(set(result["resources"]["astro.db"]["claims"].values()), {"PASS"})
        self.assertEqual(set(result["resources"]["astromap.db"]["claims"].values()), {"PASS"})
        self.assertEqual(self.zpath.read_bytes(), before)

    def test_zip_duplicate_basename(self):
        self.zip([("ASTRO.DB", self.astro()), ("sub/astro.db", self.astro())])
        r = m529.archive(self.zpath)
        self.assertEqual(r["resources"]["astro.db"]["status"], "ambiguous")

    def test_zip_size_limit(self):
        self.zip([("ASTRO.DB", self.astro())])
        with patch.object(m529, "MAX_MEMBER_BYTES", 10):
            r = m529.archive(self.zpath)
        self.assertEqual(r["resources"]["astro.db"]["status"], "size_limit")

    def test_zip_malformed(self):
        self.zpath.write_bytes(b"not an archive")
        self.assertNotEqual(m529.archive(self.zpath)["status"], "OK")

    def test_cli_both_sources_and_privacy(self):
        (self.root / "ASTRO.DB").write_bytes(self.astro())
        self.zip([("private-subdir/ASTROMAP.DB", self.amap()), ("ASTRO.DB", self.astro())])
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(m529.main(["--installed", str(self.root), "--archive", str(self.zpath)]), 0)
        body = output.getvalue()
        self.assertNotIn(str(self.root), body)
        self.assertNotIn("private-subdir", body)
        r = json.loads(body.splitlines()[0].removeprefix("M529_METADATA "))
        self.assertEqual(r["outcomes"], {"PASS": 14, "REJECT": 0, "UNAVAILABLE": 6})
        self.assertIn("decoderConfirmed=0", body)

    def test_cli_missing_resource_is_partial(self):
        self.zip([("ASTRO.DB", self.astro())])
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(m529.main(["--archive", str(self.zpath)]), 1)
        self.assertIn("checks=PARTIAL", output.getvalue())


if __name__ == "__main__":
    unittest.main()
