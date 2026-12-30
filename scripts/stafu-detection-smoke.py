#!/usr/bin/env python3
"""Exercise the public detection CLI using only temporary authored marker files."""
# SPDX-License-Identifier: GPL-3.0-or-later
import argparse
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    executable = args.executable.resolve(strict=True)
    cases = 0

    def snapshot(root):
        return {str(path.relative_to(root)): None if path.is_dir() else path.read_bytes()
                for path in root.rglob("*")}

    def run(code, status, expected, *arguments):
        nonlocal cases
        before = snapshot(root)
        result = subprocess.run(
            [str(executable), *map(str, arguments)], capture_output=True,
            text=True, errors="replace", timeout=10, check=False
        )
        output = result.stdout + result.stderr
        if result.returncode != code or any(part not in output for part in expected):
            raise RuntimeError(f"{arguments}: expected exit {code}, got {result.returncode}: {output}")
        if status and f"Status: {status} (candidate identification only)" not in output:
            raise RuntimeError(f"{arguments}: unexpected status: {output}")
        if snapshot(root) != before:
            raise RuntimeError(f"{arguments}: detection modified synthetic input")
        cases += 1

    with tempfile.TemporaryDirectory(prefix="reluva-m509-") as temporary:
        root = Path(temporary)
        installed = root / "installed source"
        cd = root / "cd source"
        run(2, None, ["usage:"], "invalid", root)
        run(2, None, ["usage:"])
        run(1, "unknown", ["Cannot inspect source directory", "Choose the installed files folder"],
            "installed", installed)
        installed.mkdir()
        run(1, "unknown", ["Missing or invalid:", "MISSING STTNG.EXE"], "installed", installed)
        (installed / "sttng.exe").write_bytes(b"synthetic marker")
        run(1, "incomplete", ["FOUND   STTNG.EXE", "MISSING STTNG.OVL"], "installed", installed)
        for name in ("STTNG.OVL", "ASTRO.DB", "COMPUTER.DB"):
            (installed / name).write_bytes(b"synthetic marker")
        run(0, "recognized", ["Candidate only; integrity and playability are not verified."],
            "installed", installed)
        (installed / "COMPUTER.DB").write_bytes(b"")
        run(1, "incomplete", ["Cannot verify nonempty file: COMPUTER.DB"], "installed", installed)
        (installed / "COMPUTER.DB").write_bytes(b"synthetic marker")
        run(1, "unknown", ["Choose the CD contents folder"], "cd", installed)
        cd.mkdir()
        for name in ("STTNG.ZIP", "STTNG.DIR", "STTNGINS.ZIP", "TITLE.FVF"):
            (cd / name).write_bytes(b"synthetic marker, not a valid archive")
        run(0, "recognized", ["CD source: recognized", "Candidate only; integrity and playability are not verified."],
            "cd", cd)
        (cd / "TITLE.FVF").unlink()
        run(1, "incomplete", ["MISSING TITLE.FVF", "Choose the CD contents folder"], "cd", cd)
        run(0, "recognized", ["Candidate only"], "installed", installed)
    print(f"M509_SUMMARY suite=cli cases={cases} failures=0 syntheticOnly=1")


if __name__ == "__main__":
    main()
