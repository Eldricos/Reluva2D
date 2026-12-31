#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Bounded, read-only ZIP central-directory census; no member extraction."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import zipfile

MAX_DIRECTORY = 64 * 1024 * 1024
EOCD = struct.Struct("<4s4H2IH")
CENTRAL = struct.Struct("<4s6H3I5H2I")
TARGETS = {"spr": 666, "spt": 9, "rm": 5, "scr": 153, "fvf": 27}
HISTORICAL_ENTRIES = 14647
PUBLISHED_SUM = 14674
SAFE_EXTENSION = re.compile(r"[a-z0-9]{1,16}\Z")


class CensusError(Exception):
    """Only fixed public diagnostic codes; never include member or local names."""


def require(condition, code):
    if not condition:
        raise CensusError(code)


def read_exact(stream, offset, size):
    stream.seek(offset)
    data = stream.read(size)
    require(len(data) == size, "short_metadata_read")
    return data


def directory(stream, length):
    require(length >= EOCD.size, "missing_eocd")
    start = max(0, length - (65535 + EOCD.size))
    tail = read_exact(stream, start, length - start)
    # Reject ambiguous exact-ending EOCD candidates, not just the last signature.
    valid = []
    cursor = len(tail)
    while True:
        cursor = tail.rfind(b"PK\x05\x06", 0, cursor)
        if cursor < 0:
            break
        if cursor + EOCD.size <= len(tail):
            fields = EOCD.unpack_from(tail, cursor)
            if cursor + EOCD.size + fields[-1] == len(tail):
                valid.append((cursor, fields))
    require(len(valid) == 1, "missing_or_ambiguous_eocd")
    pos, fields = valid[0]
    _, disk, cd_disk, disk_entries, entries, size, offset, _ = fields
    require(disk == cd_disk == 0 and disk_entries == entries, "unsupported_multidisk")
    require(entries != 0xffff and size != 0xffffffff and offset != 0xffffffff,
            "unsupported_zip64")
    require(size <= MAX_DIRECTORY, "directory_limit")
    require(entries * CENTRAL.size <= size, "invalid_directory_count")
    require(offset + size == start + pos, "invalid_directory_extent")
    raw = read_exact(stream, offset, size)
    names = []
    cursor = 0
    for _ in range(entries):
        require(cursor + CENTRAL.size <= len(raw), "truncated_central_header")
        fields = CENTRAL.unpack_from(raw, cursor)
        (signature, _, _, flags, _, _, _, _, compressed, uncompressed,
         name_len, extra_len, comment_len, entry_disk, _, _, local_offset) = fields
        require(signature == b"PK\x01\x02", "invalid_central_signature")
        require(entry_disk == 0, "unsupported_multidisk")
        require(0xffffffff not in (compressed, uncompressed, local_offset),
                "unsupported_zip64")
        require(local_offset < offset, "invalid_local_offset")
        name_start = cursor + CENTRAL.size
        end = name_start + name_len + extra_len + comment_len
        require(end <= len(raw), "truncated_central_record")
        encoded = raw[name_start:name_start + name_len]
        try:
            name = encoded.decode("utf-8" if flags & 0x800 else "cp437")
        except UnicodeError:
            raise CensusError("invalid_name_encoding") from None
        require(bool(name) and "\x00" not in name, "invalid_entry_name")
        names.append(name)
        cursor = end
    require(cursor == len(raw), "unconsumed_directory_bytes")
    return names, raw, offset


def aggregate(names):
    groups = Counter()
    extensions = Counter()
    directories = extensionless = other_extension = 0
    for name in names:
        groups[name.casefold()] += 1
        if name.endswith("/"):
            directories += 1
            continue
        # ZIP uses '/' as its separator. A leading dot alone is not an extension.
        leaf = name.rsplit("/", 1)[-1]
        stem, dot, suffix = leaf.rpartition(".")
        if not dot or not stem or not suffix:
            extensionless += 1
        elif SAFE_EXTENSION.fullmatch(suffix.casefold()):
            extensions[suffix.casefold()] += 1
        else:
            # Prevent unusual arbitrary member-name strings leaking into reports.
            other_extension += 1
    raw = len(names)
    files = raw - directories
    require(sum(extensions.values()) + extensionless + other_extension == files,
            "count_conservation")
    return {
        "rawEntries": raw, "fileEntries": files, "directoryEntries": directories,
        "extensionless": extensionless, "otherExtension": other_extension,
        "duplicateFoldedGroups": sum(n > 1 for n in groups.values()),
        "duplicateFoldedExcess": sum(n - 1 for n in groups.values()),
        "extensions": dict(sorted(extensions.items())),
    }


def census(path):
    # Avoid directories, pipes and device files. Inputs remain strictly read-only.
    try:
        require(stat.S_ISREG(Path(path).stat().st_mode), "not_regular_file")
        with open(path, "rb") as stream:
            before = os.fstat(stream.fileno())
            require(stat.S_ISREG(before.st_mode), "not_regular_file")
            names, raw, offset = directory(stream, before.st_size)
            # Independent stdlib central-directory reader on the same open handle.
            # No ZipFile.open/read/testzip/extract calls.
            stream.seek(0)
            try:
                with zipfile.ZipFile(stream, "r") as archive:
                    independent = [info.orig_filename for info in archive.infolist()]
            except (zipfile.BadZipFile, UnicodeError, NotImplementedError, ValueError,
                    OverflowError, struct.error):
                raise CensusError("independent_reader_rejected") from None
            require(names == independent, "independent_reader_disagreement")
            after = os.fstat(stream.fileno())
            require((before.st_size, before.st_mtime_ns) ==
                    (after.st_size, after.st_mtime_ns), "input_changed")
            # Check the exact central directory again, not any compressed member.
            require(raw == read_exact(stream, offset, len(raw)), "input_changed")
            result = aggregate(names)
            result.update({"archiveBytes": before.st_size,
                           "centralBytes": len(raw), "centralOffset": offset,
                           "centralSha256": hashlib.sha256(raw).hexdigest(),
                           "independentReader": "MATCH"})
            return result
    except OSError:
        raise CensusError("input_io_error") from None


def compare(result):
    return {
        family: {"published": target, "actual": result["extensions"].get(family, 0),
                 "delta": result["extensions"].get(family, 0) - target,
                 "status": "MATCH" if result["extensions"].get(family, 0) == target
                           else "MISMATCH"}
        for family, target in TARGETS.items()
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="local main ZIP archive")
    args = parser.parse_args(argv)
    try:
        result = census(args.archive)
    except CensusError as exc:
        print(f"M525_ERROR code={exc} readOnly=1 decoderConfirmed=0")
        return 1
    result["historicalEntries"] = HISTORICAL_ENTRIES
    result["historicalDelta"] = result["rawEntries"] - HISTORICAL_ENTRIES
    result["publishedCategorySum"] = PUBLISHED_SUM
    result["publishedSumDelta"] = result["fileEntries"] - PUBLISHED_SUM
    result["comparisons"] = compare(result)
    print("M525_CENSUS " + json.dumps(result, sort_keys=True, ensure_ascii=True))
    print("M525_SUMMARY checks=PASS "
          f"families={len(TARGETS)} matched={sum(v['status'] == 'MATCH' for v in result['comparisons'].values())} "
          "independentReader=MATCH readOnly=1 decoderConfirmed=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
