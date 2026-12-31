# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Only original zero-filled fixtures; no source media is used."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "m527", Path(__file__).with_name("stafu-m527-fvf-metadata.py"))
m527 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m527)


class MetadataTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.file = self.root / "private.FVF"

    def fixture(self, path=None, first=2048, last=4096, size=6144,
                signature=b"FVF ", endpoint_size=16, current=2048):
        path = path or self.file
        data = bytearray(size)
        data[:4] = signature
        if size >= 24:
            struct.pack_into("<II", data, 16, first, last)
        for offset in {first, last}:
            if 32 <= offset <= size - 16:
                struct.pack_into("<HHIII", data, offset, endpoint_size, 0, 0, current, 0)
        path.write_bytes(data)
        return path

    def test_two_endpoints_only(self):
        self.fixture()
        claims, examined, status = m527.probe(self.file)
        self.assertEqual(status, "OK")
        self.assertEqual(examined, 64)
        self.assertEqual(set(claims.values()), {"PASS"})

    def test_single_block_endpoint_read_once(self):
        self.fixture(last=2048, size=4096)
        claims, examined, status = m527.probe(self.file)
        self.assertEqual(examined, 48)
        self.assertEqual(set(claims.values()), {"PASS"})
        self.assertEqual(status, "OK")

    def test_invalid_signature_not_followed(self):
        self.fixture(signature=b"BAD!")
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 32)
        self.assertEqual(claims["signature"], "REJECT")
        self.assertEqual(set(v for k, v in claims.items() if k != "signature"), {"UNAVAILABLE"})

    def test_short_file(self):
        self.file.write_bytes(b"FVF ")
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 4)
        self.assertEqual(claims["signature"], "PASS")
        self.assertEqual(claims["endpoint_order_and_bounds"], "UNAVAILABLE")

    def test_no_signature_bytes(self):
        self.file.write_bytes(b"")
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 0)
        self.assertEqual(set(claims.values()), {"UNAVAILABLE"})

    def test_reversed_endpoints(self):
        self.fixture(first=4096, last=2048)
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 32)
        self.assertEqual(claims["endpoint_order_and_bounds"], "REJECT")
        self.assertEqual(claims["endpoint_alignment"], "UNAVAILABLE")

    def test_endpoint_beyond_file(self):
        self.fixture(last=8192)
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 32)
        self.assertEqual(claims["endpoint_order_and_bounds"], "REJECT")

    def test_unaligned_endpoint_not_followed(self):
        self.fixture(first=2049)
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 32)
        self.assertEqual(claims["endpoint_alignment"], "REJECT")
        self.assertEqual(claims["endpoint_header_size"], "UNAVAILABLE")

    def test_mismatched_block_header(self):
        self.fixture(endpoint_size=24)
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 64)
        self.assertEqual(claims["endpoint_header_size"], "REJECT")
        self.assertEqual(claims["endpoint_current_extent"], "UNAVAILABLE")

    def test_block_extent_overflow(self):
        self.fixture(current=65536)
        claims, examined, _ = m527.probe(self.file)
        self.assertEqual(examined, 64)
        self.assertEqual(claims["endpoint_current_extent"], "REJECT")

    def test_block_extent_too_small(self):
        self.fixture(current=15)
        claims, _, _ = m527.probe(self.file)
        self.assertEqual(claims["endpoint_current_extent"], "REJECT")

    def test_root_and_nested_separate_and_basename_duplicates(self):
        self.fixture()
        nest = self.root / "sub"
        nest.mkdir()
        self.fixture(nest / "PRIVATE.fvf")
        (self.root / "unrelated.zip").write_bytes(b"synthetic")
        (self.root / "directory.fvf").mkdir()
        result, err = m527.census(self.root)
        self.assertIsNone(err)
        self.assertEqual(result["rootCandidates"], 1)
        self.assertEqual(result["nestedCandidates"], 1)
        self.assertEqual(result["recursiveCandidates"], 2)
        self.assertEqual(result["duplicateFoldedBasenameGroups"], 1)
        self.assertEqual(result["duplicateFoldedPathGroups"], 0)
        self.assertEqual(result["recursiveCountDelta"], -25)
        self.assertEqual(result["metadataBytesExamined"], 128)
        self.assertEqual(result["maxMetadataBytesPerFile"], 64)

    def test_27_root_count_matches(self):
        for i in range(27):
            self.fixture(self.root / f"fixture{i}.fvf")
        result, _ = m527.census(self.root)
        self.assertEqual(result["recursiveCountStatus"], "MATCH")
        self.assertEqual(result["rootCountStatus"], "MATCH")
        self.assertEqual(result["claims"]["signature"]["PASS"], 27)

    def test_empty_scope_is_valid_mismatch(self):
        result, _ = m527.census(self.root)
        self.assertTrue(result["complete"])
        self.assertEqual(result["recursiveCountStatus"], "MISMATCH")
        self.assertEqual(result["metadataBytesExamined"], 0)

    def test_missing_root_not_empty_scope(self):
        result, err = m527.census(self.root / "missing")
        self.assertIsNone(result)
        self.assertEqual(err, "root_unavailable")

    def test_regular_file_not_root(self):
        self.fixture()
        result, err = m527.census(self.file)
        self.assertIsNone(result)
        self.assertEqual(err, "invalid_root")

    def test_link_excluded(self):
        self.fixture()
        try:
            (self.root / "alias.fvf").symlink_to(self.file)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable on this host")
        result, _ = m527.census(self.root)
        self.assertEqual(result["recursiveCandidates"], 1)
        self.assertEqual(result["skippedLinksOrReparse"], 1)

    def test_entry_budget_partial(self):
        self.fixture()
        self.fixture(self.root / "second.fvf")
        with patch.object(m527, "MAX_ENTRIES", 1):
            result, _ = m527.census(self.root)
        self.assertFalse(result["complete"])
        self.assertTrue(result["limitReached"])
        self.assertEqual(result["recursiveCountStatus"], "UNAVAILABLE")
        self.assertIsNone(result["recursiveCountDelta"])

    def test_scan_failure_partial(self):
        with patch.object(m527.os, "scandir", side_effect=PermissionError):
            result, err = m527.census(self.root)
        self.assertIsNone(err)
        self.assertFalse(result["complete"])
        self.assertEqual(result["scanErrors"], 1)
        self.assertEqual(result["recursiveCountStatus"], "UNAVAILABLE")

    def test_probe_io_error_unavailable(self):
        self.fixture()
        with patch.object(Path, "open", side_effect=PermissionError):
            result, _ = m527.census(self.root)
        self.assertEqual(result["recursiveCandidates"], 1)
        self.assertEqual(result["metadataFileStatuses"], {"io_error": 1})
        self.assertEqual(result["claims"]["signature"]["UNAVAILABLE"], 1)

    def test_cli_aggregate_and_no_modification(self):
        self.fixture()
        before = self.file.read_bytes()
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(m527.main([str(self.root)]), 0)
        body = output.getvalue()
        self.assertNotIn("private.FVF", body)
        self.assertNotIn(str(self.root), body)
        result = json.loads(body.splitlines()[0].removeprefix("M527_CENSUS "))
        self.assertEqual(result["claims"]["endpoint_current_extent"]["PASS"], 1)
        self.assertIn("decoderConfirmed=0", body)
        self.assertEqual(self.file.read_bytes(), before)

    def test_cli_partial_nonzero(self):
        self.fixture()
        with patch.object(m527, "MAX_ENTRIES", 0), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(m527.main([str(self.root)]), 1)
        self.assertIn("checks=PARTIAL", output.getvalue())


if __name__ == "__main__":
    unittest.main()
