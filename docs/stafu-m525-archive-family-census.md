# STAFU M525 — read-only archive-family census

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Baseline:** `ca8b00ee2882d9de1f2a213fd7f576ad6c76ac44` (M524).
The [M524 evidence gate](stafu-m524-independent-format-evidence.md)
established a fixed external count comparison. This milestone implements
the metadata-only census and authored-fixture tests. The actual reference
archive comparison remains pending operator execution; no original game
archive was available in the current workspace.

**M526 follow-up:** The operator ran the census; see [M526 results and
priorities](stafu-m526-census-results-and-priorities.md). All 34 non-FVF
catalogue categories match; FVF is the only count discrepancy. The historical
pre-run wording below is retained. M525 CI succeeded.

## Run on the local reference archive

From the repository root in PowerShell (Python 3.12, no extra packages):

```powershell
python scripts/stafu-m525-archive-census.py "games\STAFU-CD\STTNG.ZIP" | Tee-Object -FilePath m525-archive-census.txt
```

Adjust the archive path if it is stored elsewhere. Use the main ZIP, not
the installed loose files or the directory sidecar. The optional report
file is written by PowerShell, not the tool; only aggregate results are
written. Return the two lines starting with `M525_CENSUS` and
`M525_SUMMARY` (or `M525_ERROR` on failure). Do not upload the archive.
The run is not an extraction, installation, playback or payload-decoding
operation; originals stay unchanged.

## Implementation and contract

- [Census script](../scripts/stafu-m525-archive-census.py) accepts an
  ordinary single-disk ZIP file. Uses bounded end-of-central-directory
  discovery (maximum 65,557 bytes), an exact bounded central-directory
  extent (64 MiB cap), and strict record/count/extent validation.
  Rejects ZIP64 sentinels, split archives, ambiguous end records,
  inconsistent counts and truncated/invalid records. Not a generalized
  ZIP validity checker, self-extracting/archive-prefix or sidecar reader.
- Counts raw directory entries (including duplicates), file entries,
  conventional slash-terminated directory entries, extensionless names,
  uncommon extensions and case-folded full-name duplicate groups/excess.
  The ZIP separator is forward slash; no path rewriting or deduplication.
  Final suffix is case-folded, leading-dot-only names and trailing-dot
  names are considered extensionless. Ordinary ASCII alphanumeric
  extensions of length 1–16 are reported individually; others are
  grouped to avoid disclosing an unusual name fragment. Directory
  count plus file count equals raw count; extension categories plus
  extensionless and uncommon extensions equal file count.
- Independently compares the ordered decoded names and multiplicity with
  the Python standard library ZIP central-directory reader, on the same
  opened input. Neither reader opens an archive member, and neither
  decompresses, verifies CRCs or extracts data; the end search can read
  bytes adjacent to the central directory, as required for ZIP metadata
  discovery. Rechecks raw central-directory bytes and input size/mtime;
  this is a consistency check, not an atomic snapshot under concurrent
  modification. Do not run against an archive being changed.
- Reports central-directory SHA-256, byte count, physical offset and
  archive size. This identifies the central directory, not a full-file
  hash or content authenticity proof. Fixed-category comparison
  distinguishes match/mismatch. A missing/unreadable or rejected file
  yields a structured error and nonzero exit, not an accepted empty
  inventory. All diagnostics omit original filenames/full paths and
  payload bytes; ordinary extension names and aggregate counts are
  intentionally disclosed. A mismatch is a successful measurement,
  not a program error.
- Only the M524 published aggregate targets are used; no claim that the
  publication describes the identical release or that extension names
  establish original file semantics.

## Frozen comparison values (from M524)

| Count | Expected | Local archive result |
|---|---:|---|
| Historical central-directory entries | 14,647 | Not run |
| Published category sum | 14,674 | Not run |
| SPR file extensions | 666 | Not run |
| SPT file extensions | 9 | Not run |
| RM file extensions | 5 | Not run |
| SCR file extensions | 153 | Not run |
| FVF file extensions | 27 | Not run |

The historical entry comparison uses raw entries; the published category
sum is compared to file entries (not explicit directories).
The observed numerical discrepancy of 27 between the two sources is
not accounted for by the FVF count without actual local evidence.
Do not filter or reinterpret entries to force equality. The independent
reader tests metadata agreement, not independent source release identity.

## Validation

The [unit tests](../scripts/test_stafu_m525_archive_census.py) create
temporary original ZIPs only; no original game data is needed.
Python 3.12.16 on the local Linux environment:

```sh
python -m unittest discover -s scripts -p test_stafu_m525_archive_census.py -v
```

18/18 tests passed locally. Coverage includes upper/lower case and nested
names, directory and extensionless accounting, unusual extensions,
duplicate multiplicity, empty ZIP, Unicode and archive comments,
a corrupted stored member (no payload validation), match/mismatch
comparisons, malformed EOCD and central records, record/count and extent
checks, multi-disk/ZIP64 rejection, bounded directory size, embedded NUL
rejection, injected independent-reader disagreement, CLI output privacy
and missing source. Python compilation also passed. Both readers are
read-only; tests verify that the corrupted-member fixture remains unchanged.
No C++ or CTest registrations were changed. The existing Windows and
Linux synthetic CI lanes run the same quick Python suite; no additional
job or external dependency is added. Hosted CI acceptance is pending.

## Disposition

M525 implementation/local fixture validation is complete. **Actual
reference corpus evidence: NOT RUN**; no claim can yet be made about
which source accounts for the difference, the SPR population or the
external project's correctness. M526 reviews the returned aggregate
results and selects the next independently supported question.
No decoder confirmed, asset reconstruction, or launcher changes.
