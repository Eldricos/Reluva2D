# STAFU M527 — FVF loose-source scope and endpoint metadata

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Reviewed baseline:** `c3408f80534ad956c04aa5611de8504c7b66e4bf` (M526).
The [M526 results](stafu-m526-census-results-and-priorities.md) show zero
FVF entries in the main ZIP versus 27 in the independent catalogue; all 34
other catalogue categories match. This bounded milestone asks whether
loose CD scope accounts for that discrepancy and whether separately
published endpoint metadata claims hold for the available files. No
reference CD directory is available in this workspace.

**M528 follow-up:** [Operator results](stafu-m528-fvf-results-and-next-format.md)
confirm 27 loose CD-root FVF files and 135/135 reported metadata check outcomes.
The census discrepancy is numerically reconciled. Historical pre-run wording
below is retained.

## Prior research overlap and independent source

The reviewed repository tree and indexed early/recent output inventories
do not identify a cross-file FVF endpoint-metadata census. A targeted scan
of 50 numbered M183–M207 scripts and relevant STAFU probe/inspection tool
sources found that M183/M184 refer to offsets in TITLE.FVF, and M186
explicitly distinguishes the executable overlay from the video file.
Earlier title-file region work and FVF-related executable/dispatcher work
were already performed; they are not repeated here. The unindexed
M1–M242 coverage remains incomplete, and the historical raw binary archive
was not reopened. Absence of an indexed experiment does not prove that
no historical work considered identical fields.

Independent reference: [MultimediaWiki FVF](https://wiki.multimedia.cx/index.php/FVF)
(page reports revision 16090; the direct revision URL could not be opened
in the search tool). Its community documentation describes a header with
first/last block offsets, 2048-byte block alignment and block header/size
metadata. These are external hypotheses, not confirmed format semantics
or a rights-holder specification. Do not test image, palette, frame,
audio, video or codec data; the tool deliberately does not follow the
block chain or reconstruct any content.

## Run on the CD source

From the repository root in PowerShell, with Python 3.12:

```powershell
python scripts/stafu-m527-fvf-metadata.py "games\STAFU-CD" | Tee-Object -FilePath m527-fvf-metadata.txt
```

Use the actual extracted CD root if stored elsewhere. Do not point it at the
main ZIP or installed directory. Return both `M527_CENSUS` and
`M527_SUMMARY` lines (or `M527_ERROR` for an unavailable root).
Do not upload original files. The report contains aggregate counts, not
names, paths, bytes or media. PowerShell creates the optional report file;
the diagnostic itself writes only stdout.

## Frozen protocol

### Source-scope comparison

- Enumerate regular loose files only; count root-level candidates and
  recursive total separately (case-insensitive final extension FVF).
  No ZIP traversal, member extraction or installation. Explicitly
  skip symlinks, Windows reparse points and special files; report those
  exclusions. Fold full relative paths and basenames separately when
  reporting duplicate groups/excess, without dropping any observed
  regular entry. This is a count, not a content-identity assessment.
- Limits: 100,000 directory entries, depth 32, and 4,096 candidates. Scan
  errors or limits mean partial inventory; the comparison is unavailable
  with nonzero exit rather than falsely treating a partial count as the
  full corpus. Root-not-available/invalid also returns a fixed error.
  Scope completeness means enumeration of the ordinary, non-linked
  files completed without reported error, not an immutable snapshot.
- Compare both root-level count and inclusive recursive count with the
  fixed published 27. A match supports the loose-source scope hypothesis;
  it does not prove identity with the external catalogue. A mismatch
  rejects equality for that observed scope. If links were excluded or
  names collide, report those constraints rather than silently adjust
  the count. M526's 0 within the archive is an independent historical
  report, not a new archive read.

### Bounded outer-metadata claims

The test reads at most 32 header bytes and two distinct 16-byte candidate
endpoint headers (64 bytes per file maximum). It opens regular files in
read-only mode, rechecks file size/mtime, follows only in-bounds aligned
candidate metadata offsets, and never reads any declared media payload,
chains or frames. It is not a race-proof scanner for hostile directories.
Do not run on a changing source tree. For each candidate each claim has
one status: PASS, REJECT or UNAVAILABLE. Later claims are unavailable if
their prerequisite fails; no unavailable check is counted as passing.
Aggregate counters reconcile across the candidate count.

| Claim | Prespecified test / rejection |
|---|---|
| Signature | Compare the documented four-byte identifier; reject differing identifier; unavailable if too short or I/O error. |
| Endpoint order and bounds | Once the fixed prefix is complete and signature matches, both alleged first/last block header offsets fit in the file and first <= last. Reject invalid extent or reversed order. |
| Endpoint alignment | Both reported offsets are multiples of 2048; reject if not aligned. The reader does not follow rejected unaligned locations. |
| Endpoint header size | On accessible aligned endpoint locations, test both candidate header sizes against the published 16-byte expectation; single-block endpoints checked once. Reject differing size. |
| Endpoint current extent | Only if both headers have expected size, test whether reported current block length is at least the header length and fits within the file from that endpoint. Reject impossible extent. This tests a specific size interpretation, not a verified universal block-size rule. |

Multiple blocks, inter-block relationships, exact frame boundaries,
audio/video encoding, timing and original display are expressly untested.
The published block/frame specification includes tentative fields: a
counterexample rejects only the exact tested claim or interpretation,
not necessarily the fact that a file is FVF. Do not promote a passing
endpoint check into a complete parser.

## Local validation

```sh
python -m unittest discover -s scripts -p test_stafu_m527_fvf_metadata.py -v
```

22/22 tests passed locally on Python 3.12 (Linux) using only zero-filled,
authored metadata fixtures: single/two endpoints and read budgets,
wrong/missing signature and short prefix, reversed/out-of-range/unaligned
endpoints, unexpected header size, small/oversized extent, root/nested
census and duplicate basenames, exact 27 match, empty/missing/invalid
roots, link exclusion (skip explicitly if unsupported on host),
scan budget and permission errors, unavailable probe I/O, output privacy,
byte preservation and partial CLI return status. Python compilation
passed. Combined with the M525 suite, all 40 Python tests passed locally.
Add the tests to the existing Windows and Linux Python lanes;
no extra CI job or dependency; no C++ or CTest registration changes.

Actual reference source count and all five claim outcomes: **NOT RUN**.
A complete count can still contain unavailable probe results; the report
distinguishes the enumeration status from per-file and per-claim status.
A count mismatch or metadata rejection is a valid measurement, not
automatically a tool failure.

## Stop gate

M527 implementation and local fixture validation are complete. Await
operator output. Review once in M528, retaining rejected and unavailable
claims; if the scope can be accounted for, close the census issue rather
than launch another long sequence of FVF experiments. Rank remaining
independently supported metadata questions using the observed results.
SPR payload semantics remain unresolved, and no decoder or original
gameplay compatibility is claimed. Launcher remains in maintenance.
