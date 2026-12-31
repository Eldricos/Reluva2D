#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 The Reluva contributors
"""Read-only loose-file census and bounded endpoint metadata probe."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import stat
import struct
import sys

EXPECTED = 27
MAX_ENTRIES = 100_000
MAX_DEPTH = 32
MAX_CANDIDATES = 4096
FILE_HEADER_BYTES = 32
BLOCK_HEADER = struct.Struct("<HHIII")
ALIGNMENT = 2048
CLAIMS = ("signature", "endpoint_order_and_bounds", "endpoint_alignment",
          "endpoint_header_size", "endpoint_current_extent")
STATES = ("PASS", "REJECT", "UNAVAILABLE")


def linked(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) &
        getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def empty_claims(state="UNAVAILABLE"):
    return dict.fromkeys(CLAIMS, state)


def probe(path):
    """Read no more than 64 bytes, all at declared metadata locations.

    Extent and alignment are testable hypotheses, not a decoder contract.
    A malformed/unknown first header precludes interpreting endpoint offsets.
    """
    claims = empty_claims()
    examined = 0
    try:
        # The census doesn't follow links. Recheck before opening, and reject
        # changed metadata. This is not a race-proof hostile-directory sandbox.
        info = path.stat(follow_symlinks=False)
        if linked(info) or not stat.S_ISREG(info.st_mode):
            return claims, examined, "not_regular"
        with path.open("rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode):
                return claims, examined, "not_regular"
            def read_at(offset, length):
                nonlocal examined
                stream.seek(offset)
                data = stream.read(length)
                examined += len(data)
                return data

            head = read_at(0, min(FILE_HEADER_BYTES, before.st_size))
            if len(head) >= 4:
                claims["signature"] = "PASS" if head[:4] == b"FVF " else "REJECT"
            if len(head) == FILE_HEADER_BYTES and claims["signature"] == "PASS":
                first, last = struct.unpack_from("<II", head, 16)
                # Header locations must not overlap the fixed prefix; first
                # may equal last for a single-block file.
                valid = FILE_HEADER_BYTES <= first <= last <= before.st_size - BLOCK_HEADER.size
                claims["endpoint_order_and_bounds"] = "PASS" if valid else "REJECT"
                if valid:
                    claims["endpoint_alignment"] = (
                        "PASS" if first % ALIGNMENT == last % ALIGNMENT == 0 else "REJECT")
                    # Only inspect candidate endpoints on the stated alignment.
                    # Nonaligned offsets are reported, not followed into data.
                    if claims["endpoint_alignment"] == "PASS":
                        sizes, extents = [], []
                        for offset in sorted({first, last}):
                            data = read_at(offset, BLOCK_HEADER.size)
                            if len(data) != BLOCK_HEADER.size:
                                return empty_claims(), examined, "short_read"
                            header_size, _, _, current, _ = BLOCK_HEADER.unpack(data)
                            sizes.append(header_size == BLOCK_HEADER.size)
                            # Don't interpret current size without the expected
                            # block header size; no previous/next-chain traversal.
                            if header_size == BLOCK_HEADER.size:
                                extents.append(BLOCK_HEADER.size <= current <= before.st_size - offset)
                        claims["endpoint_header_size"] = "PASS" if all(sizes) else "REJECT"
                        if all(sizes):
                            claims["endpoint_current_extent"] = "PASS" if all(extents) else "REJECT"
            after = os.fstat(stream.fileno())
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                return empty_claims(), examined, "input_changed"
            return claims, examined, "OK"
    except OSError:
        return empty_claims(), examined, "io_error"


def census(root):
    root = Path(root)
    # Fixed codes only; paths and member names are never printed.
    try:
        info = root.stat(follow_symlinks=False)
        if linked(info) or not stat.S_ISDIR(info.st_mode):
            return None, "invalid_root"
    except OSError:
        return None, "root_unavailable"
    todo = [(root, (), 0)]
    seen = root_count = nested_count = skipped_links = skipped_special = errors = 0
    limit = False
    candidates = []
    while todo and not limit:
        current, parts, depth = todo.pop()
        try:
            # Recheck directories before opening; no deliberate symlink traversal.
            current_info = current.stat(follow_symlinks=False)
            if linked(current_info) or not stat.S_ISDIR(current_info.st_mode):
                errors += 1
                continue
            with os.scandir(current) as entries:
                for entry in entries:
                    if seen >= MAX_ENTRIES:
                        limit = True
                        break
                    seen += 1
                    try:
                        entry_info = entry.stat(follow_symlinks=False)
                    except OSError:
                        errors += 1
                        continue
                    if linked(entry_info):
                        skipped_links += 1
                        continue
                    if stat.S_ISDIR(entry_info.st_mode):
                        if depth >= MAX_DEPTH:
                            limit = True
                            break
                        todo.append((Path(entry.path), parts + (entry.name,), depth + 1))
                    elif stat.S_ISREG(entry_info.st_mode):
                        if Path(entry.name).suffix.casefold() != ".fvf":
                            continue
                        if len(candidates) >= MAX_CANDIDATES:
                            limit = True
                            break
                        if depth == 0:
                            root_count += 1
                        else:
                            nested_count += 1
                        candidates.append((Path(entry.path), parts + (entry.name,)))
                    else:
                        skipped_special += 1
        except OSError:
            errors += 1
    folded = Counter("/".join(parts).casefold() for _, parts in candidates)
    basename = Counter(parts[-1].casefold() for _, parts in candidates)
    outcomes = {claim: dict.fromkeys(STATES, 0) for claim in CLAIMS}
    statuses = Counter()
    total_examined = maximum_examined = 0
    for file_path, _ in candidates:
        claims, examined, status = probe(file_path)
        statuses[status] += 1
        total_examined += examined
        maximum_examined = max(maximum_examined, examined)
        for claim, outcome in claims.items():
            outcomes[claim][outcome] += 1
    complete = not limit and errors == 0
    count = len(candidates)
    count_status = ("MATCH" if count == EXPECTED else "MISMATCH") if complete else "UNAVAILABLE"
    if root_count + nested_count != count or any(sum(v.values()) != count for v in outcomes.values()):
        raise AssertionError("count conservation")
    return {
        "scope": "loose_regular_files_root_and_recursive_no_archive",
        "complete": complete, "rootCandidates": root_count, "nestedCandidates": nested_count,
        "recursiveCandidates": count, "scannedEntries": seen, "scanErrors": errors,
        "skippedLinksOrReparse": skipped_links, "skippedSpecial": skipped_special,
        "limitReached": limit,
        "duplicateFoldedPathGroups": sum(n > 1 for n in folded.values()),
        "duplicateFoldedPathExcess": sum(n - 1 for n in folded.values()),
        "duplicateFoldedBasenameGroups": sum(n > 1 for n in basename.values()),
        "duplicateFoldedBasenameExcess": sum(n - 1 for n in basename.values()),
        "publishedCount": EXPECTED, "recursiveCountDelta": count - EXPECTED if complete else None,
        "recursiveCountStatus": count_status, "rootCountDelta": root_count - EXPECTED if complete else None,
        "rootCountStatus": ("MATCH" if root_count == EXPECTED else "MISMATCH") if complete else "UNAVAILABLE",
        "metadataBytesExamined": total_examined, "maxMetadataBytesPerFile": maximum_examined,
        "metadataFileStatuses": dict(sorted(statuses.items())), "claims": outcomes,
    }, None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cd_root", help="existing loose CD source directory")
    args = parser.parse_args(argv)
    result, error = census(args.cd_root)
    if error:
        print(f"M527_ERROR code={error} readOnly=1 decoderConfirmed=0")
        return 1
    print("M527_CENSUS " + json.dumps(result, sort_keys=True, ensure_ascii=True))
    # Mismatch or rejected hypothesis is a successful measurement, not a tool
    # failure. Incomplete scope returns a nonzero status, with partial results.
    print("M527_SUMMARY "
          f"checks={'PASS' if result['complete'] else 'PARTIAL'} "
          f"candidates={result['recursiveCandidates']} "
          f"countStatus={result['recursiveCountStatus']} "
          "readOnly=1 decoderConfirmed=0")
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
