#!/usr/bin/env python3
"""Audit evidence metadata and generate a milestone index; never run research scripts."""
# SPDX-License-Identifier: GPL-3.0-or-later
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

RESULTS = Path("docs/stafu/research/results")
COVERAGE = RESULTS / "MILESTONE-COVERAGE.md"
HASHES = RESULTS / "m510-available-output-hashes.json"
BASELINE = "5cfb60329b77eaed1457cbdcdeb782c74b5cb62a"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob_hash(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def load_tree(root, fixture):
    if fixture:
        entries = json.loads(fixture.read_text(encoding="utf-8"))
    else:
        entries = []
        for record in git(root, "ls-tree", "-r", "-z", BASELINE).split(b"\0"):
            if not record:
                continue
            info, name = record.split(b"\t", 1)
            _, kind, sha = info.decode("ascii").split()
            entries.append({"path": name.decode("utf-8"), "type": kind, "sha": sha})
    result = {}
    for entry in entries:
        if entry["type"] == "blob":
            require(entry["path"] not in result, "duplicate tree path")
            result[entry["path"]] = entry["sha"]
    return result


def load_json(root, relative):
    return json.loads((root / relative).read_text(encoding="utf-8"))


def valid_hash(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def check_archive_manifest(tree, root):
    early = load_json(root, RESULTS / "early-archive-manifest.json")
    late = load_json(root, RESULTS / "archive-manifest.json")
    require(len(early["entries"]) == early["file_count"] == 207, "early count")
    require(len(late["files"]) == late["source_count"] == 122, "late count")
    require(not late["full_raw_outputs_included"], "archive scope changed")
    counts = Counter()
    evidence_paths = set()
    for group, entries, index, expected in (
        ("early", early["entries"], "EARLY-INDEX.md", set(range(243, 326))),
        ("late", late["files"], "INDEX.md", set(range(326, 448))),
    ):
        numbered = set()
        paths = set()
        filenames = set()
        for entry in entries:
            m = entry["milestone"]
            require(entry["filename"] not in filenames, "duplicate archive source filename")
            filenames.add(entry["filename"])
            require(valid_hash(entry["sha256"]) and entry["bytes"] > 0, "invalid source metadata")
            path = entry["evidence_path"] if group == "early" else (RESULTS / f"m{m}-evidence.md").as_posix()
            require(path in tree and path not in evidence_paths, f"missing or duplicate evidence: {path}")
            evidence_paths.add(path)
            paths.add(path)
            if m is not None:
                numbered.add(m)
                counts[m] += 1
        require(numbered == expected, f"{group} milestone coverage")
        index_path = root / RESULTS / index
        links = {(RESULTS / link).as_posix() for link in re.findall(r"\]\(([^)]+\.md)\)", index_path.read_text(encoding="utf-8"))}
        require(paths <= links, f"{group} index missing evidence links")
    require(len(evidence_paths) == 329, "curated path count")
    return counts, evidence_paths


def check_available(root, tree, evidence_paths, inputs, archive):
    data = load_json(root, HASHES)
    reports = defaultdict(list)
    paths = set()
    for item in data["reports"]:
        m, name = item["milestone"], item["file"]
        require(name == Path(name).name and name not in paths, "invalid or duplicate report name")
        require(valid_hash(item["sha256"]) and item["bytes"] > 0, f"bad report metadata: {name}")
        require(448 <= m <= 509 and item["reported_markers"], f"bad report scope: {name}")
        paths.add(name)
        reports[m].append(item)
    verified = 0
    if inputs:
        candidates = defaultdict(list)
        for path in inputs:
            for file in ([path] if path.is_file() else path.rglob("*.txt")):
                if file.name in paths and file.is_file():
                    candidates[file.name].append(file)
        for items in reports.values():
            for item in items:
                name = item["file"]
                require(any(p.stat().st_size == item["bytes"] and digest(p.read_bytes()) == item["sha256"]
                            for p in candidates[name]), f"report absent or hash differs: {name}")
                verified += 1
    members = 0
    if archive:
        meta = data["curated_archive"]
        require(archive.stat().st_size == meta["bytes"] and digest(archive.read_bytes()) == meta["sha256"],
                "curated ZIP SHA256 differs")
        with zipfile.ZipFile(archive) as z:
            names = [x.filename for x in z.infolist() if not x.is_dir()]
            expected = {p for p in evidence_paths if p.startswith((RESULTS / "early").as_posix() + "/")}
            expected.update((RESULTS / p).as_posix() for p in ("EARLY-INDEX.md", "early-archive-manifest.json"))
            require(len(names) == len(set(names)) == meta["member_count"] and set(names) == expected,
                    "curated ZIP membership differs")
            for name in names:
                require(name in tree and blob_hash(z.read(name)) == tree[name], f"curated blob mismatch: {name}")
                members += 1
    return data, reports, verified, members


def make_index(tree, counts, available, reports):
    scripts = defaultdict(list)
    docs = defaultdict(list)
    for path in sorted(tree):
        match = re.match(r"scripts/stafu-m(\d+)(?:[-/])", path)
        if match:
            scripts[int(match.group(1))].append(path)
        match = re.match(r"docs/stafu-m(\d+)-[^/]+\.md$", path)
        if match:
            docs[int(match.group(1))].append(path)
    # These project milestones use conventional, non-numbered source/test paths.
    extras = {
        507: ["tests/test_managed_import_stage.cpp", "tests/managed-import/CMakeLists.txt"],
        508: ["tests/test_stafu_zip.cpp", "tests/test_stafu_resources.cpp"],
        509: ["scripts/stafu-detection-smoke.py", "tests/test_stafu_detection.cpp"],
    }
    for group in extras.values():
        require(all(p in tree for p in group), "missing implementation evidence path")
    require(all(m in scripts for m in range(327, 504)), "numbered script coverage gap")
    def link(path, label=None):
        return f"[{label or Path(path).name}](../../../../{path})"
    rows = [
        "# Milestone coverage — M243–M509",
        "",
        f"Repository snapshot: `{BASELINE}` (M509). Generated by "
        "[stafu-m510-evidence-audit.py](../../../../scripts/stafu-m510-evidence-audit.py).",
        "",
        "The table records explicit numbered repository paths and available external report copies. "
        "A blank numbered-script cell does not prove no implementation exists. Historical manifest SHA256 values "
        "describe original TXT sources but are not fresh source-byte checks. "
        "[Available copies and hashes](m510-available-output-hashes.json) contains only metadata. "
        "No report payloads are copied into this index. Missing means not available to this audit, not lost forever.",
        "",
        "| Milestone | Numbered script / implementation evidence | Repository report | External output status |",
        "|---|---|---|---|",
    ]
    metadata_only = {m["milestone"] for m in available["attachment_metadata_only"]}
    inline_only = set(available["chat_inline_only"])
    for m in range(243, 510):
        src = scripts[m] + extras.get(m, [])
        source = "<br>".join(link(p) for p in src) or "—"
        report = "<br>".join(link(p) for p in docs[m])
        if 243 <= m <= 325:
            report = f"[{counts[m]} curated](EARLY-INDEX.md)"
            external = "Manifest source hash only; raw TXT unverified"
        elif 326 <= m <= 447:
            report = f"[Curated](m{m}-evidence.md)"
            external = "Manifest source hash only; raw TXT unverified"
        else:
            if m in reports:
                external = "; ".join(f"`{x['file']}` — hashed copy" for x in reports[m])
            elif m in inline_only:
                external = "Chat inline only; no source-file hash"
            elif m in metadata_only:
                external = "Attachment metadata only; bytes unavailable"
            elif m in (506, 508, 509):
                external = "Review / test evidence in milestone report; no separate diagnostic TXT verified"
            else:
                external = "**Output unavailable**"
            if 473 <= m <= 499:
                report = link("docs/stafu-m500-graph-research-summary.md", "M500 aggregate")
            elif 448 <= m <= 472:
                report = link("docs/stafu-m506-readiness-review.md", "M506 aggregate context")
        rows.append(f"| M{m} | {source} | {report or '—'} | {external} |")
    earlier = sorted(m for m in scripts if m < 243)
    rows.extend(["", "## Earlier numbered script paths outside the main audit range", "",
                 ", ".join(f"M{m}" for m in earlier) + ".",
                 "Coverage before M243 is not inferred from this listing.", ""])
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--tree-json", type=Path, help="offline reviewed Git tree metadata instead of git ls-tree")
    parser.add_argument("--input", type=Path, action="append", default=[], help="report file or directory (repeat; all listed copies required if provided)")
    parser.add_argument("--curated-zip", type=Path)
    parser.add_argument("--check", action="store_true", help="compare generated index instead of writing it")
    args = parser.parse_args()
    tree = load_tree(args.root, args.tree_json)
    counts, paths = check_archive_manifest(tree, args.root)
    available, reports, verified, members = check_available(args.root, tree, paths, args.input, args.curated_zip)
    generated = make_index(tree, counts, available, reports)
    output = args.root / COVERAGE
    if args.check:
        require(output.read_text(encoding="utf-8") == generated, "coverage index out of date")
    else:
        output.write_text(generated, encoding="utf-8", newline="\n")
    print(f"M510_SUMMARY milestones=267 curatedPaths={len(paths)} numberedCurated={len(counts)} "
          f"listedReportCopies={sum(map(len, reports.values()))} verifiedReportCopies={verified} "
          f"verifiedCuratedMembers={members} checks=PASS")


if __name__ == "__main__":
    main()
