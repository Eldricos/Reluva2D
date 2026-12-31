# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Tests use only generated ZIP fixtures."""
from contextlib import redirect_stdout
import hashlib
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
    "m525", Path(__file__).with_name("stafu-m525-archive-census.py"))
m525 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m525)


class CensusTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "private-input.zip"

    def make_zip(self, names=(), comment=b""):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.path, "w") as archive:
                archive.comment = comment
                for name in names:
                    archive.writestr(name, b"synthetic data" if not name.endswith("/") else b"")
        return self.path

    def edit(self, fn):
        buf = bytearray(self.path.read_bytes())
        eocd = buf.rfind(b"PK\x05\x06")
        offset = struct.unpack_from("<I", buf, eocd + 16)[0]
        fn(buf, eocd, offset)
        self.path.write_bytes(buf)

    def rejected(self, code):
        with self.assertRaisesRegex(m525.CensusError, f"^{code}$"):
            m525.census(self.path)

    def test_case_nested_and_conservation(self):
        self.make_zip(["root/A.SPR", "ROOT/a.spr", "root/B.Spt", "nested.dir/noext",
                       "noext", ".hidden", "trailing.", "d/", "d/B.RM",
                       "one.SCR", "two.FVF", "odd.priv@te", "odd.abcdefghijklmnopq"])
        result = m525.census(self.path)
        self.assertEqual(result["rawEntries"], 13)
        self.assertEqual(result["fileEntries"], 12)
        self.assertEqual(result["directoryEntries"], 1)
        self.assertEqual(result["extensionless"], 4)
        self.assertEqual(result["otherExtension"], 2)
        self.assertEqual(result["extensions"], {"fvf": 1, "rm": 1, "scr": 1, "spr": 2, "spt": 1})
        self.assertEqual(result["duplicateFoldedGroups"], 1)
        self.assertEqual(result["duplicateFoldedExcess"], 1)
        self.assertEqual(result["independentReader"], "MATCH")
        data = self.path.read_bytes()
        off, size = result["centralOffset"], result["centralBytes"]
        self.assertEqual(result["centralSha256"], hashlib.sha256(data[off:off+size]).hexdigest())

    def test_exact_duplicate_retained(self):
        self.make_zip(["item.SPR", "item.SPR", "ITEM.SPR", "other.spr"])
        result = m525.census(self.path)
        self.assertEqual(result["extensions"], {"spr": 4})
        self.assertEqual(result["duplicateFoldedGroups"], 1)
        self.assertEqual(result["duplicateFoldedExcess"], 2)

    def test_empty_archive(self):
        self.make_zip()
        result = m525.census(self.path)
        self.assertEqual(result["rawEntries"], 0)
        self.assertEqual(result["extensions"], {})
        self.assertEqual(result["centralBytes"], 0)
        self.assertEqual(result["centralSha256"], hashlib.sha256(b"").hexdigest())

    def test_comment_and_unicode_name(self):
        self.make_zip(["é.SPR", "nested/Ñ.SPT"], b"comment" * 1000)
        self.assertEqual(m525.census(self.path)["extensions"], {"spr": 1, "spt": 1})

    def test_no_payload_validation_or_export(self):
        self.make_zip(["private-member.SPR"])
        # Change only a byte in the stored member (not the directory).
        self.edit(lambda b, e, o: b.__setitem__(o - 1, b[o - 1] ^ 1))
        before = self.path.read_bytes()
        with patch.object(zipfile.ZipFile, "open", side_effect=AssertionError("payload read")), \
             patch.object(zipfile.ZipFile, "extract", side_effect=AssertionError("extract")), \
             patch.object(zipfile.ZipFile, "testzip", side_effect=AssertionError("testzip")):
            result = m525.census(self.path)
        self.assertEqual(result["extensions"], {"spr": 1})
        self.assertEqual(self.path.read_bytes(), before)

    def test_comparison_match_and_mismatch(self):
        names = [f"fixture/{i}.SPR" for i in range(666)]
        self.make_zip(names)
        result = m525.compare(m525.census(self.path))
        self.assertEqual(result["spr"], {"published": 666, "actual": 666, "delta": 0, "status": "MATCH"})
        self.assertEqual(result["spt"]["delta"], -9)
        self.assertEqual(result["spt"]["status"], "MISMATCH")

    def test_malformed_eocd(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: b.__setitem__(slice(e, e+4), b"FAIL"))
        self.rejected("missing_or_ambiguous_eocd")

    def test_bad_central_signature(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: b.__setitem__(slice(o, o+4), b"FAIL"))
        self.rejected("invalid_central_signature")

    def test_truncated_record(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: struct.pack_into("<H", b, o + 28, 65535))
        self.rejected("truncated_central_record")

    def test_inconsistent_record_count(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: struct.pack_into("<HH", b, e + 8, 0, 0))
        self.rejected("unconsumed_directory_bytes")

    def test_multidisk_rejected(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: struct.pack_into("<H", b, e + 4, 1))
        self.rejected("unsupported_multidisk")

    def test_zip64_rejected(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: struct.pack_into("<I", b, e + 12, 0xffffffff))
        self.rejected("unsupported_zip64")

    def test_invalid_extent(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: struct.pack_into("<I", b, e + 16, o + 1))
        self.rejected("invalid_directory_extent")

    def test_directory_budget(self):
        self.make_zip(["a.spr"])
        with patch.object(m525, "MAX_DIRECTORY", 10):
            self.rejected("directory_limit")

    def test_embedded_nul_rejected(self):
        self.make_zip(["a.spr"])
        self.edit(lambda b, e, o: b.__setitem__(o + m525.CENTRAL.size, 0))
        self.rejected("invalid_entry_name")

    def test_independent_disagreement(self):
        self.make_zip(["a.spr"])
        with patch.object(zipfile.ZipFile, "infolist", return_value=[]):
            self.rejected("independent_reader_disagreement")

    def test_cli_privacy_and_summary(self):
        self.make_zip(["private-name.SPR", "unique.never@expose"])
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(m525.main([str(self.path)]), 0)
        body = output.getvalue()
        for token in ("private-name", "never@expose", str(self.path)):
            self.assertNotIn(token, body)
        census = json.loads(body.splitlines()[0].removeprefix("M525_CENSUS "))
        self.assertEqual(census["otherExtension"], 1)
        self.assertEqual(census["historicalDelta"], 2 - 14647)
        self.assertEqual(census["publishedSumDelta"], 2 - 14674)
        self.assertIn("checks=PASS", body)

    def test_missing_source_is_error_not_empty_archive(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(m525.main([str(self.path)]), 1)
        self.assertIn("M525_ERROR code=input_io_error", output.getvalue())
        self.assertNotIn("M525_SUMMARY", output.getvalue())
        self.assertNotIn(str(self.path), output.getvalue())


if __name__ == "__main__":
    unittest.main()
