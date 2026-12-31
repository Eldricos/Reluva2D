# SPDX-License-Identifier: GPL-3.0-or-later
"""Portable tests using only project-authored synthetic package inputs."""
from pathlib import Path
import struct
import tempfile
import unittest
import warnings
import zipfile

import windows_dev_package as package


def pe_fixture(normal=b"KERNEL32.dll", delay=b"USER32.dll"):
    data = bytearray(0x600)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, 0x80)
    data[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", data, 0x84, 0x8664, 1, 0, 0, 0, 0xF0, 0x22)
    opt = 0x98
    struct.pack_into("<H", data, opt, 0x20B)
    struct.pack_into("<I", data, opt + 108, 16)
    struct.pack_into("<II", data, opt + 112 + 8, 0x1000, 40)
    struct.pack_into("<II", data, opt + 112 + 13*8, 0x1040, 64)
    # One .rdata section with file-backed import and delay descriptors.
    data[0x188:0x190] = b".rdata\0\0"
    struct.pack_into("<IIII", data, 0x190, 0x400, 0x1000, 0x400, 0x200)
    struct.pack_into("<I", data, 0x200 + 12, 0x1100)
    struct.pack_into("<II", data, 0x240, 1, 0x1140)
    data[0x300:0x300+len(normal)] = normal
    data[0x340:0x340+len(delay)] = delay
    return bytes(data)


class ImportTests(unittest.TestCase):
    def test_normal_and_delay(self):
        self.assertEqual(package.pe_imports(pe_fixture()), ["kernel32.dll", "user32.dll"])

    def test_bad_headers(self):
        for data in (b"", b"MZ", pe_fixture()[:0x210]):
            with self.subTest(data=len(data)), self.assertRaises(ValueError):
                package.pe_imports(data)
        data = bytearray(pe_fixture())
        struct.pack_into("<H", data, 0x84, 0x14C)
        with self.assertRaises(ValueError):
            package.pe_imports(data)

    def test_bad_import_table(self):
        data = bytearray(pe_fixture())
        struct.pack_into("<I", data, 0x20C, 0x80000000)
        with self.assertRaises(ValueError):
            package.pe_imports(data)
        with self.assertRaises(ValueError):
            package.pe_imports(pe_fixture(normal=b"..\\forbidden.dll"))
        data = bytearray(pe_fixture())
        struct.pack_into("<I", data, 0x240, 0)
        with self.assertRaises(ValueError):
            package.pe_imports(data)

    def test_dependency_policy(self):
        with tempfile.TemporaryDirectory() as temporary:
            system = Path(temporary)
            (system / "kernel32.dll").touch()
            (system / "vcruntime140.dll").touch()
            package.validate_imports(["kernel32.dll", "api-ms-win-core-test.dll"], system)
            for names in (["missing.dll"], ["vcruntime140.dll"], ["api-ms-win-crt-runtime-l1-1-0.dll"]):
                with self.subTest(names=names), self.assertRaises(ValueError):
                    package.validate_imports(names, system)


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.payload = {name: name.encode() for name in package.PAYLOAD}

    def create(self, path):
        package.zip_bytes(path, self.payload, "synthetic-revision", {"SDL3": "fixture"}, {})

    def test_deterministic_and_verified(self):
        a, b = self.root / "a.zip", self.root / "b.zip"
        self.create(a)
        self.create(b)
        self.assertEqual(a.read_bytes(), b.read_bytes())
        extracted = self.root / "extracted"
        manifest = package.extract_verified(a, extracted)
        self.assertEqual(manifest["source_revision"], "synthetic-revision")
        self.assertEqual({str(p.relative_to(extracted).as_posix()) for p in extracted.rglob("*") if p.is_file()},
                         package.PAYLOAD | {package.MANIFEST})
        for name, data in self.payload.items():
            self.assertEqual((extracted / name).read_bytes(), data)

    def test_payload_allowlist(self):
        for payload in ({**self.payload, "games/secret.bin": b"fixture"},
                        {key: val for key, val in self.payload.items() if key != package.LICENSES[0]},
                        {**self.payload, package.EXES[0]: b""}):
            with self.assertRaises(ValueError):
                package.zip_bytes(self.root / "bad.zip", payload, "fixture", {}, {})

    def test_unexpected_and_duplicate_members(self):
        for name in ("../outside.txt", package.EXES[0]):
            archive = self.root / "bad.zip"
            self.create(archive)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                with zipfile.ZipFile(archive, "a") as z:
                    z.writestr(name, b"extra")
            dest = self.root / "bad extract"
            with self.assertRaises(ValueError):
                package.extract_verified(archive, dest)
            self.assertFalse(dest.exists())

    def test_integrity_failure(self):
        archive = self.root / "bad.zip"
        self.create(archive)
        with zipfile.ZipFile(archive) as z:
            entries = {name: z.read(name) for name in z.namelist()}
        entries[package.EXES[0]] = b"tampered"
        with zipfile.ZipFile(archive, "w") as z:
            for name, data in entries.items():
                z.writestr(name, data)
        dest = self.root / "bad extract"
        with self.assertRaises(ValueError):
            package.extract_verified(archive, dest)
        self.assertFalse(dest.exists())


if __name__ == "__main__":
    unittest.main()
