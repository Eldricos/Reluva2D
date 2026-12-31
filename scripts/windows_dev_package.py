# SPDX-License-Identifier: GPL-3.0-or-later
"""Assemble and verify a narrowly allowlisted Windows development ZIP."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zipfile

EXES = ("reluva.exe", "reluva-tool.exe", "reluva_sdl_smoke.exe")
LICENSES = ("licenses/Reluva.txt", "licenses/SDL3.txt", "licenses/ImGui.txt",
            "licenses/zlib.txt")
PAYLOAD = set(EXES + LICENSES + ("PACKAGE-README.txt",))
MANIFEST = "manifest.json"
README = b"""Reluva Windows x64 development package (Release)
Not a game, installer, or production release. No game resources are included.
Run reluva.exe --config "test settings.ini" to use a separate settings file.
Run reluva.exe --config "test settings.ini" testbed for the built-in Testbed.
Run reluva_sdl_smoke.exe for bounded dummy-device checks (use CTest for timeout).
Run reluva-tool.exe for developer command help.
The package uses static third-party libraries and the Release MSVC runtime;
Windows system DLLs are supplied by the operating system.
Source: https://github.com/Eldricos/Reluva2D (revision in manifest.json).
Dependency source revisions and license texts are included in the manifest
and licenses directory. Do not redistribute as an official release.
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pe_imports(data):
    """Read normal and delay import names from an authored/build-produced PE32+."""
    def unpack(fmt, offset):
        if offset < 0 or offset + struct.calcsize(fmt) > len(data):
            raise ValueError("truncated PE")
        return struct.unpack_from(fmt, data, offset)

    if data[:2] != b"MZ":
        raise ValueError("not a PE executable")
    pe, = unpack("<I", 0x3C)
    if data[pe:pe+4] != b"PE\0\0":
        raise ValueError("invalid PE signature")
    machine, nsections, _, _, _, optsize, flags = unpack("<HHIIIHH", pe + 4)
    if machine != 0x8664 or flags & 0x2000 or not flags & 2:
        raise ValueError("expected an x64 executable, not a DLL")
    opt = pe + 24
    magic, = unpack("<H", opt)
    if magic != 0x20B or optsize < 112 or opt + optsize > len(data):
        raise ValueError("invalid PE32+ optional header")
    count, = unpack("<I", opt + 108)
    if count > (optsize - 112) // 8:
        raise ValueError("invalid PE directory count")
    sections = []
    for i in range(nsections):
        _, va, rawsize, raw = unpack("<IIII", opt + optsize + 40*i + 8)
        if rawsize and raw + rawsize > len(data):
            raise ValueError("truncated section")
        sections.append((va, rawsize, raw))

    def mapped(rva, size):
        for va, rawsize, raw in sections:
            if va <= rva and rva - va + size <= rawsize:
                return raw + rva - va, raw + rawsize
        raise ValueError("unmapped import data")

    names = set()
    for index, step, nameoffset in ((1, 20, 12), (13, 32, 4)):
        if index >= count:
            continue
        rva, size = unpack("<II", opt + 112 + 8*index)
        if rva == 0 and size == 0:
            continue
        if not rva or size < step:
            raise ValueError("invalid import directory")
        offset, _ = mapped(rva, size)
        for delta in range(0, min(size, 4096*step) - step + 1, step):
            desc = data[offset+delta:offset+delta+step]
            if not any(desc):
                break
            if index == 13 and struct.unpack_from("<I", desc)[0] != 1:
                raise ValueError("unsupported delay-import addressing")
            name_rva, = struct.unpack_from("<I", desc, nameoffset)
            start, end = mapped(name_rva, 1)
            terminator = data.find(b"\0", start, min(end, start + 256))
            if terminator < 0:
                raise ValueError("unterminated DLL name")
            name = data[start:terminator].decode("ascii").lower()
            if not re.fullmatch(r"[a-z0-9_.-]+\.dll", name):
                raise ValueError("invalid DLL name")
            names.add(name)
        else:
            raise ValueError("unterminated import directory")
    if not names:
        raise ValueError("no PE imports found")
    return sorted(names)


def validate_imports(names, system32):
    """Fail closed on non-system imports and dynamic VC runtimes."""
    for name in names:
        if re.match(r"(msvcp|msvcr|vcruntime|concrt|vccorlib|ucrtbased|api-ms-win-crt-)", name):
            raise ValueError(f"unexpected dynamic C/C++ runtime: {name}")
        if name.startswith(("api-ms-win-", "ext-ms-win-")):
            continue  # Windows API-set contracts, not package-local DLLs
        if not (system32 / name).is_file():
            raise ValueError(f"non-system DLL import: {name}")


def zip_bytes(path, payload, revision, dependencies, imports, source_dirty=False):
    if set(payload) != PAYLOAD or any(not v for v in payload.values()):
        raise ValueError("package payload differs from exact nonempty allowlist")
    manifest = {
        "schema": 1, "platform": "windows-x64", "configuration": "Release",
        "source_revision": revision, "source_tracked_dirty": source_dirty, "dependencies": dependencies,
        "direct_imports": imports,
        "files": {name: {"bytes": len(data), "sha256": digest(data)}
                  for name, data in sorted(payload.items())},
    }
    entries = {**payload, MANIFEST: (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()}
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 0
            archive.writestr(info, data)


def extract_verified(path, destination):
    """Only extract the exact known members; verify their manifest hashes."""
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or set(names) != PAYLOAD | {MANIFEST}:
            raise ValueError("unexpected, missing or duplicate ZIP members")
        manifest = json.loads(archive.read(MANIFEST))
        if (manifest.get("schema") != 1 or manifest.get("platform") != "windows-x64" or
                manifest.get("configuration") != "Release" or set(manifest["files"]) != PAYLOAD):
            raise ValueError("invalid package manifest")
        contents = {}
        for name in sorted(PAYLOAD):
            data = archive.read(name)
            if manifest["files"][name] != {"bytes": len(data), "sha256": digest(data)}:
                raise ValueError(f"integrity mismatch: {name}")
            contents[name] = data
        contents[MANIFEST] = archive.read(MANIFEST)
    destination.mkdir(exist_ok=False)
    for name, data in contents.items():
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return manifest


def run_checked(args, cwd, env, expected=0):
    result = subprocess.run([str(x) for x in args], cwd=cwd, env=env,
                            text=True, encoding="utf-8", errors="replace",
                            capture_output=True, timeout=30)
    print(result.stdout, end="")
    print(result.stderr, end="")
    if result.returncode != expected:
        raise ValueError(f"{Path(args[0]).name} exited {result.returncode}, expected {expected}")
    return result.stdout + result.stderr


def smoke(package, temp, system32):
    # Separate working directory and restricted PATH, no build-tree DLLs or
    # config paths. Keep generated files outside the extracted payload.
    working = temp / "clean working directory"
    working.mkdir()
    env = os.environ.copy()
    env["PATH"] = str(system32)
    env["SDL_VIDEO_DRIVER"] = "dummy"
    env["SDL_AUDIO_DRIVER"] = "dummy"
    env["SDL_RENDER_DRIVER"] = "software"
    fixture = working / "fixture.bin"
    fixture.write_bytes(b"Reluva development package check\n")
    profile = working / "isolated settings.ini"
    text = run_checked([package / EXES[0], "--hash", fixture], working, env)
    if hashlib.md5(fixture.read_bytes(), usedforsecurity=False).hexdigest() not in text.lower():
        raise ValueError("unexpected hash tool output")
    text = run_checked([package / EXES[1], "hexdump", fixture], working, env)
    if "5265 6c75" not in text.lower():
        raise ValueError("unexpected hexdump output")
    # Real application initialization through SDL, explicit profile, bounded
    # expected unknown-target failure (no native launcher event loop).
    text = run_checked([package / EXES[0], "--config", profile, "m521-missing-target"],
                       working, env, expected=1)
    if "Unknown target" not in text or profile.exists():
        raise ValueError("unexpected profile/dispatch result")
    text = run_checked([package / EXES[2]], working, env)
    if "M520_SUMMARY" not in text or "failures=0" not in text:
        raise ValueError("missing successful SDL smoke summary")


def provenance(root):
    prefix = ["git", "-C", str(root)]
    revision = subprocess.check_output(prefix + ["rev-parse", "HEAD"],
                                       text=True, timeout=10).strip()
    status = subprocess.check_output(prefix + ["status", "--porcelain", "--untracked-files=no"],
                                     text=True, timeout=10)
    return {"revision": revision, "tracked_dirty": bool(status.strip())}


def read_regular(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"missing or unsupported package input: {path}")
    return path.read_bytes()


def package(args):
    if os.name != "nt" or args.config != "Release":
        raise ValueError("Windows x64 Release build required")
    system32 = Path(os.environ["SystemRoot"]) / "System32"
    binaries = [args.reluva, args.tool, args.smoke]
    payload = {name: read_regular(path) for name, path in zip(EXES, binaries)}
    imports = {name: pe_imports(payload[name]) for name in EXES}
    for name, dependencies in imports.items():
        validate_imports(dependencies, system32)
        print(f"M521_IMPORTS {name}: {', '.join(dependencies)}")
    sources = [args.source_root, args.sdl_source, args.imgui_source, args.zlib_source]
    for name, root, filename in zip(LICENSES, sources, ("LICENSE", "LICENSE.txt",
                                                       "LICENSE.txt", "LICENSE")):
        payload[name] = read_regular(root / filename)
    payload["PACKAGE-README.txt"] = README
    dependencies = {name: provenance(root) for name, root in
                    zip(("SDL3", "ImGui", "zlib"), sources[1:])}
    source = provenance(args.source_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # The ZIP is published only after byte reproducibility and extraction
    # verification plus executable smoke; preserve any earlier good file.
    with tempfile.TemporaryDirectory(prefix="reluva-package-", dir=args.output.parent) as staging:
        stage = Path(staging)
        archive, repeat = stage / "package.zip", stage / "repeat.zip"
        zip_bytes(archive, payload, source["revision"], dependencies, imports, source["tracked_dirty"])
        zip_bytes(repeat, payload, source["revision"], dependencies, imports, source["tracked_dirty"])
        if archive.read_bytes() != repeat.read_bytes():
            raise ValueError("same-input archive reproducibility failed")
        with tempfile.TemporaryDirectory(prefix="Reluva clean package ") as clean:
            root = Path(clean)
            extracted = root / "extracted package"
            extract_verified(archive, extracted)
            smoke(extracted, root, system32)
        os.replace(archive, args.output)
    print(f"M521_SUMMARY files={len(PAYLOAD)+1} sha256={digest(args.output.read_bytes())} verified=1")
    print(args.output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    for name in ("reluva", "tool", "smoke", "source-root", "sdl-source",
                 "imgui-source", "zlib-source", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    args = parser.parse_args()
    try:
        package(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"M521 package failed: {exc}\n")


if __name__ == "__main__":
    main()
