#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Classify a previously rejected metadata-range predicate; aggregate only."""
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

_spec = importlib.util.spec_from_file_location(
    "m529_astro", Path(__file__).with_name("stafu-m529-astro-metadata.py"))
_astro = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_astro)

REFERENCE_CENTRAL = "ab9110bdcf5ad9d6e4c77f9f46f5f061bce094583ba44a01a87f00d181e18a3d"
REFERENCE_BYTES = 256512
REFERENCE_IN_RANGE = 483
REFERENCE_REJECTED = 29
BUCKETS = ("within_table", "between_table_and_proposed_start",
           "within_proposed_range", "beyond_physical_upper_bound")


def classify(stream, length):
    """Return mutually exclusive aggregate buckets, never individual offsets."""
    # Earlier data-region extent must exist; otherwise this comparison is unsupported.
    if not (_astro.MAP_DATA_START + _astro.HEADER_SPAN <= length <= _astro.MAX_MEMBER_BYTES):
        return {"status": "unsupported_size", "bytes": length, "metadataBytesExamined": 0}
    raw = _astro.exact(stream, 0, _astro.TABLE_BYTES)
    counts = dict.fromkeys(BUCKETS, 0)
    last_allowed = length - _astro.HEADER_SPAN
    for (value,) in struct.iter_unpack("<I", raw):
        if value > last_allowed:
            key = BUCKETS[3]
        elif value < _astro.TABLE_BYTES:
            key = BUCKETS[0]
        elif value < _astro.MAP_DATA_START:
            key = BUCKETS[1]
        else:
            key = BUCKETS[2]
        counts[key] += 1
    if sum(counts.values()) != _astro.TABLE_COUNT:
        raise AssertionError("table count conservation")
    return {"status": "OK", "bytes": length, "metadataBytesExamined": len(raw),
            "tableEntries": _astro.TABLE_COUNT, "buckets": counts,
            "rejectedByM529Predicate": _astro.TABLE_COUNT - counts[BUCKETS[2]]}


def compare(result, central_hash):
    same = (central_hash == REFERENCE_CENTRAL and result.get("bytes") == REFERENCE_BYTES)
    comparable = same and result.get("status") == "OK"
    match = comparable and (result["buckets"][BUCKETS[2]] == REFERENCE_IN_RANGE
                            and result["rejectedByM529Predicate"] == REFERENCE_REJECTED)
    return {"centralAndSizeMatch": same, "expectedInRange": REFERENCE_IN_RANGE,
            "expectedRejected": REFERENCE_REJECTED,
            "status": ("MATCH" if match else "MISMATCH") if comparable else "NOT_COMPARABLE"}


def archive(path):
    """Read only the selected member's table through a bounded ZIP reader."""
    central_hash = None
    try:
        info = Path(path).stat(follow_symlinks=False)
        if _astro.linked(info) or not stat.S_ISREG(info.st_mode):
            raise _astro._census.CensusError("invalid_archive")
        with open(path, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise _astro._census.CensusError("invalid_archive")
            names, central, offset = _astro._census.directory(stream, before.st_size)
            central_hash = hashlib.sha256(central).hexdigest()
            stream.seek(0)
            with zipfile.ZipFile(stream, "r") as z:
                infos = z.infolist()
                if names != [i.orig_filename for i in infos]:
                    raise _astro._census.CensusError("independent_reader_disagreement")
                hits = [i for i in infos if not i.orig_filename.endswith("/")
                        and i.orig_filename.rsplit("/", 1)[-1].casefold() == "astromap.db"]
                if len(hits) != 1:
                    result = {"status": "ambiguous" if hits else "missing"}
                else:
                    member = hits[0]
                    if (member.file_size > _astro.MAX_MEMBER_BYTES or
                            member.compress_size > _astro.MAX_MEMBER_BYTES):
                        result = {"status": "size_limit", "bytes": member.file_size}
                    else:
                        try:
                            with z.open(member, "r") as content:
                                result = classify(content, member.file_size)
                        except (OSError, RuntimeError, ValueError, NotImplementedError,
                                zipfile.BadZipFile, EOFError, zlib.error):
                            result = {"status": "member_error", "bytes": member.file_size}
            after = os.fstat(stream.fileno())
            if ((before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns)
                    or central != _astro._census.read_exact(stream, offset, len(central))):
                raise _astro._census.CensusError("input_changed")
    except _astro._census.CensusError as exc:
        result = {"status": str(exc)}
    except (OSError, zipfile.BadZipFile, UnicodeError, ValueError, RuntimeError,
            NotImplementedError, EOFError, struct.error, zlib.error):
        result = {"status": "archive_unavailable"}
    return {"centralSha256": central_hash, **result,
            "historicalComparison": compare(result, central_hash)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="local main ZIP")
    args = parser.parse_args(argv)
    result = archive(args.archive)
    available = result["status"] == "OK"
    comparison = result.get("historicalComparison", {}).get("status", "NOT_COMPARABLE")
    print("M531_RANGE " + json.dumps(result, sort_keys=True, ensure_ascii=True))
    print(f"M531_SUMMARY checks={'PASS' if available else 'UNAVAILABLE'} "
          f"historicalComparison={comparison} readOnly=1 decoderConfirmed=0")
    # A comparable mismatch is a finding, not a failed measurement.
    return 0 if available else 1


if __name__ == "__main__":
    sys.exit(main())
