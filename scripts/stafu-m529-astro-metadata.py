#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Bounded aggregate metadata checks on local database files."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import struct
import sys
import zipfile
import zlib

# Reuse the existing generic, bounded central-directory validator.
_spec = importlib.util.spec_from_file_location(
    "m525_census", Path(__file__).with_name("stafu-m525-archive-census.py"))
_census = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_census)

MAX_MEMBER_BYTES = 16 * 1024 * 1024
MAX_LOOSE_ENTRIES = 100_000
TABLE_COUNT = 512
TABLE_BYTES = TABLE_COUNT * 4
MAP_DATA_START = 0x4000
HEADER_SPAN = 36
ASTRO_SYSTEM_START = 0x4800
ASTRO_BODY_START = 0x33FB0
ASTRO_COUNTS = 0x3DAD8
ASTRO_STATIONS = 0x3DAE0
ASTRO_STRINGS = 0x3E3E0
STATION_SPAN = 36

# Specific external claims, not a file-format or runtime specification.
ASTRO_CLAIMS = ("sector_system_spans_fit", "fixed_prefix_fits",
                "station_span_fits_before_strings", "station_span_exact")
MAP_CLAIMS = ("offset_table_fits", "declared_data_start_fits",
              "all_record_headers_in_bounds", "distinct_offsets",
              "record_header_spans_disjoint", "minimum_offset_matches_data_start")
NAMES = ("astro.db", "astromap.db")


def outcome(condition):
    return "PASS" if condition else "REJECT"


def initial(name, status, length=None):
    keys = ASTRO_CLAIMS if name == NAMES[0] else MAP_CLAIMS
    return {"status": status, "bytes": length, "metadataBytesExamined": 0,
            "claims": dict.fromkeys(keys, "UNAVAILABLE")}


def exact(stream, offset, length):
    stream.seek(offset)
    data = stream.read(length)
    if len(data) != length:
        raise OSError("short_metadata")
    return data


def evaluate(name, stream, length):
    result = initial(name, "OK", length)
    if length < 0 or length > MAX_MEMBER_BYTES:
        result["status"] = "size_limit"
        return result
    claims = result["claims"]
    if name == NAMES[0]:
        # Derived contiguous boundaries from documented lengths (36, 68).
        claims["sector_system_spans_fit"] = outcome(
            TABLE_COUNT * HEADER_SPAN == ASTRO_SYSTEM_START and
            ASTRO_SYSTEM_START + 2860 * 68 == ASTRO_BODY_START and
            ASTRO_BODY_START <= length)
        claims["fixed_prefix_fits"] = outcome(ASTRO_STRINGS <= length)
        if claims["fixed_prefix_fits"] == "PASS":
            sector_count, system_count = struct.unpack(
                "<II", exact(stream, ASTRO_COUNTS, 8))
            result["metadataBytesExamined"] = 8
            # Report only the two aggregate predicates, never the individual
            # count values, lists, identifiers or any station record.
            size = (sector_count + system_count) * STATION_SPAN
            capacity = ASTRO_STRINGS - ASTRO_STATIONS
            claims["station_span_fits_before_strings"] = outcome(size <= capacity)
            claims["station_span_exact"] = outcome(size == capacity)
    elif name == NAMES[1]:
        claims["offset_table_fits"] = outcome(length >= TABLE_BYTES)
        claims["declared_data_start_fits"] = outcome(length >= MAP_DATA_START + HEADER_SPAN)
        if claims["offset_table_fits"] == "PASS":
            offsets = struct.unpack("<512I", exact(stream, 0, TABLE_BYTES))
            result["metadataBytesExamined"] = TABLE_BYTES
            # No record bodies, coordinate data, individual offsets, maps or names read.
            valid = [MAP_DATA_START <= offset <= length - HEADER_SPAN for offset in offsets]
            unique = sorted(set(offsets))
            claims["all_record_headers_in_bounds"] = outcome(all(valid))
            claims["distinct_offsets"] = outcome(len(unique) == TABLE_COUNT)
            claims["minimum_offset_matches_data_start"] = outcome(min(offsets) == MAP_DATA_START)
            if all(valid) and len(unique) == TABLE_COUNT:
                claims["record_header_spans_disjoint"] = outcome(
                    all(b - a >= HEADER_SPAN for a, b in zip(unique, unique[1:])))
            result["tableEntries"] = TABLE_COUNT
            result["inBoundsEntries"] = sum(valid)
            result["distinctEntries"] = len(unique)
    else:
        raise ValueError("unknown resource")
    return result


def linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) &
        getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def loose(root):
    results = {name: initial(name, "missing") for name in NAMES}
    candidates = {name: [] for name in NAMES}
    try:
        root = Path(root)
        info = root.stat(follow_symlinks=False)
        if linked(info) or not stat.S_ISDIR(info.st_mode):
            return {"status": "invalid_root", "resources": {
                name: initial(name, "unavailable") for name in NAMES}}
        with os.scandir(root) as entries:
            for i, entry in enumerate(entries):
                if i >= MAX_LOOSE_ENTRIES:
                    return {"status": "entry_limit", "resources": {
                        name: initial(name, "unavailable") for name in NAMES}}
                key = entry.name.casefold()
                if key in candidates:
                    candidates[key].append(Path(entry.path))
    except OSError:
        return {"status": "root_unavailable", "resources": {
            name: initial(name, "unavailable") for name in NAMES}}
    for name, paths in candidates.items():
        if len(paths) > 1:
            results[name] = initial(name, "ambiguous")
            continue
        if not paths:
            continue
        try:
            path = paths[0]
            info = path.stat(follow_symlinks=False)
            if linked(info) or not stat.S_ISREG(info.st_mode):
                results[name] = initial(name, "unsupported_entry")
                continue
            with path.open("rb") as stream:
                before = os.fstat(stream.fileno())
                if not stat.S_ISREG(before.st_mode):
                    results[name] = initial(name, "unsupported_entry")
                    continue
                result = evaluate(name, stream, before.st_size)
                after = os.fstat(stream.fileno())
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    result = initial(name, "input_changed")
                results[name] = result
        except OSError:
            results[name] = initial(name, "io_error")
    return {"status": "OK", "resources": results}


def archive(path):
    results = {name: initial(name, "missing") for name in NAMES}
    try:
        info = Path(path).stat(follow_symlinks=False)
        if linked(info) or not stat.S_ISREG(info.st_mode):
            raise OSError("invalid archive")
        with open(path, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise OSError("invalid archive")
            names, central, offset = _census.directory(stream, before.st_size)
            stream.seek(0)
            with zipfile.ZipFile(stream, "r") as z:
                infos = z.infolist()
                if names != [i.orig_filename for i in infos]:
                    raise _census.CensusError("independent_reader_disagreement")
                for name in NAMES:
                    # Match an exact member basename (case-folded); ambiguity
                    # across nested paths is explicit, not first-match wins.
                    hits = [i for i in infos if not i.orig_filename.endswith("/")
                            and i.orig_filename.rsplit("/", 1)[-1].casefold() == name]
                    if len(hits) > 1:
                        results[name] = initial(name, "ambiguous")
                    elif hits:
                        member = hits[0]
                        if member.file_size > MAX_MEMBER_BYTES or member.compress_size > MAX_MEMBER_BYTES:
                            results[name] = initial(name, "size_limit", member.file_size)
                            continue
                        try:
                            # Stream just to required metadata, no extraction.
                            # Transport decompression may process preceding bytes.
                            with z.open(member, "r") as content:
                                results[name] = evaluate(name, content, member.file_size)
                        except (OSError, RuntimeError, ValueError, NotImplementedError,
                                zipfile.BadZipFile, EOFError, zlib.error):
                            results[name] = initial(name, "member_error", member.file_size)
            after = os.fstat(stream.fileno())
            if ((before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
                    or central != _census.read_exact(stream, offset, len(central))):
                raise _census.CensusError("input_changed")
            return {"status": "OK", "centralSha256": hashlib.sha256(central).hexdigest(),
                    "resources": results}
    except _census.CensusError as exc:
        status = str(exc)
    except (OSError, zipfile.BadZipFile, UnicodeError, ValueError,
            RuntimeError, NotImplementedError, EOFError, struct.error, zlib.error):
        status = "archive_unavailable"
    return {"status": status, "resources": {
        name: initial(name, "unavailable") for name in NAMES}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", help="optional local installed directory")
    parser.add_argument("--archive", help="optional local main ZIP")
    args = parser.parse_args(argv)
    if not args.installed and not args.archive:
        parser.error("provide --installed and/or --archive")
    sources = {}
    if args.installed:
        sources["installed"] = loose(args.installed)
    if args.archive:
        sources["archive"] = archive(args.archive)
    results = [r for source in sources.values() for r in source["resources"].values()]
    counts = dict.fromkeys(("PASS", "REJECT", "UNAVAILABLE"), 0)
    for result in results:
        for v in result["claims"].values():
            counts[v] += 1
    # Missing resources are explicit, not counted as a successful measurement.
    complete = (all(s["status"] == "OK" for s in sources.values())
                and all(r["status"] in ("OK", "missing") for r in results) and all(
        any(s["resources"][name]["status"] == "OK" for s in sources.values())
        for name in NAMES))
    print("M529_METADATA " + json.dumps({"sources": sources, "outcomes": counts},
                                        sort_keys=True, ensure_ascii=True))
    print(f"M529_SUMMARY checks={'PASS' if complete else 'PARTIAL'} "
          f"pass={counts['PASS']} rejected={counts['REJECT']} unavailable={counts['UNAVAILABLE']} "
          "readOnly=1 decoderConfirmed=0")
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
