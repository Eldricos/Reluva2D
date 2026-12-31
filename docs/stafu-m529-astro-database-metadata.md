# STAFU M529 — bounded astrogation database metadata checks

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Reviewed baseline:** `393b25c1425741cfa5c05f92ef486c1a114f0334` (M528).
This is the next independently supported structural question from
[M528](stafu-m528-fvf-results-and-next-format.md). The FVF census is closed;
no original database or archive was available in this workspace.

**M530 follow-up:** [Operator results](stafu-m530-astro-results-and-counterexample.md)
record eight ASTRO.DB passes and the ASTROMAP.DB range/minimum counterexamples.
M529 CI passed; historical pre-run wording below is retained.

## Previous coverage and source

The [archive research](stafu/research/resource-archives.md) records
ASTRO.DB sample decompression/CRC verification and source detection.
The current repository tree contains extensive separate COMPUTER.DB
index/browser research but no astrogation-named parser or test path.
A targeted read of the early index, experiment index, milestone coverage
and archive research did not locate this offset-table and station-span
experiment. Earlier evidence coverage (especially M1–M242) is incomplete;
private raw archives and all historical output were not reopened. This
does not establish that nobody ever tried these fields.

The independent [ASTRO.md file-format section](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/ASTRO.md)
(blob `1dfd75d54afa1fb47a6dd460e4c921cfc62a0c5d`) describes distinct
ASTRO.DB and ASTROMAP.DB layouts. It explicitly cautions that some offsets
in the former are incorrect. The following are frozen structural
predictions derived from those community notes, not a validated schema.
Independent fixtures are authored zero-filled bytes with artificial
metadata only, not game records or maps. No third-party code inspected
or imported.

## Operator run

From the repository root (PowerShell, Python 3.12):

```powershell
python scripts/stafu-m529-astro-metadata.py --installed "games\STTNG" --archive "games\STAFU-CD\STTNG.ZIP" | Tee-Object -FilePath m529-astro-metadata.txt
```

Adjust paths as necessary. Either source can be omitted, but report
coverage is partial unless both resource identities are successfully
observed across the requested sources. Return both lines beginning
`M529_METADATA` and `M529_SUMMARY`. Do not upload the archive or
database files. No rebuild required.

## Frozen question and checks

**Question:** Do the externally described fixed-region extent and
offset-table metadata relationships hold for these local database files?
No record values, coordinates, names, maps, game content or individual
offset values are returned.

ASTRO.DB: 512 × 36-byte proposed first records end at the alleged
0x4800 boundary; 2,860 × 68-byte proposed second records end at
0x33fb0. This calculation is a prediction about the documented
span, not an observation of individual record boundaries. The source
also proposes two 32-bit count fields at 0x3dad8 before a region
of 36-byte records and a boundary at 0x3e3e0. The resulting capacity
is 0x900 bytes (64 such records); the exact-fit claim is deliberately
tested separately from a bounded-fit claim. Neither is presumed correct.

| ASTRO.DB claim | PASS condition |
|---|---|
| sector_system_spans_fit | Both proposed contiguous spans fit within file size. |
| fixed_prefix_fits | File reaches the documented boundary 0x3e3e0. |
| station_span_fits_before_strings | If prefix fits, sum of the two proposed little-endian counts multiplied by 36 fits within the proposed 0x900-byte region. |
| station_span_exact | Same computed span equals the proposed region size. |

Only the 8 metadata bytes for the two counts are requested; neither count
is emitted. The first two predicates are size checks only. A successful
fit is a necessary consistency condition for the hypothesis, not proof
of actual semantic field interpretation.

ASTROMAP.DB: the source proposes an initial table of 512 32-bit
file-relative offsets and a data-region start at 0x4000. A target
header is described as 36 bytes. The diagnostic reads the 2,048-byte
table only, **not** any pointed-to record.

| ASTROMAP.DB claim | PASS condition |
|---|---|
| offset_table_fits | File is at least 2,048 bytes. |
| declared_data_start_fits | A 36-byte header can fit at the proposed data-region start. |
| all_record_headers_in_bounds | All table offsets are at or after the proposed region start and their 36-byte spans fit within the file. |
| distinct_offsets | All 512 table offsets are distinct (one-record-per-entry hypothesis). |
| record_header_spans_disjoint | If all offsets are in bounds and distinct, their proposed header spans do not overlap (independent of table order). |
| minimum_offset_matches_data_start | Smallest reported offset equals the proposed start. |

An evaluated false predicate is REJECT. A missing/truncated prerequisite
or a source error leaves dependent claims UNAVAILABLE. The count of
in-bounds and distinct table entries is emitted, but not actual offsets.
Checks do not establish record contents, region ownership, decode
semantics, record counts beyond the proposed table, or system/sector
relationships. A counterexample rejects only the specific tested
interpretation, not the file family.

## Source and read limits

- Flat installed-directory matches are case-folded; ambiguities are
  reported rather than choosing a file silently. Links/reparse points
  and nonregular matching entries are unsupported. Local archive
  matches use case-folded exact basename with ambiguity rejection;
  sources are tested separately, not merged or given precedence.
- Reuse the bounded independent M525 central-directory validator and
  compare its ordered names against the standard ZIP reader before
  opening any member. The metadata identity (central SHA-256) is
  reported, not a full archive or database hash.
- Only up to 16 MiB members/loose files are accepted (both compressed
  and uncompressed ZIP member sizes are capped); installed enumeration
  is capped at 100,000 entries. ZIP transport decompression may process
  preceding bytes to reach the small metadata span, and standard-library
  buffering may read more internally. No file extraction, original
  content reconstruction, payload export or full member CRC verification
  is intentionally performed. Reported metadataBytesExamined is the
  logical metadata bytes requested, not disk or decompressor I/O.
  Sources remain read-only; do not operate on changing/untrusted
  directory trees (size/mtime consistency is not race-proof).
- Source or member failures use fixed diagnostic status values. Missing
  at one source is allowed if the other supplies that identity;
  unavailable/ambiguous/error results or absent overall coverage yield
  PARTIAL and a nonzero status. A rejected hypothesis is a valid measurement,
  not a diagnostic failure. Logical result totals are PASS, REJECT and
  UNAVAILABLE across each explicitly requested source/resource pair.

## Local validation

```sh
python -m unittest discover -s scripts -p 'test_stafu_m52*.py' -v
```

21/21 new authored-fixture tests passed locally using Python 3.12 (Linux);
combined M525/M527/M529 Python suite **61/61**. Covered fit, short prefix
and exact-span mismatch/overflow; valid, shuffled, out-of-bounds,
duplicate, overlapping and minimum-mismatched offsets; truncated
table and size limits; casing, missing loose sources,
link exclusion (skip if unavailable), valid and ambiguous ZIPs,
unavailable/malformed ZIPs, privacy, no extraction, input preservation,
and partial CLI status. Python compilation passed.
Existing Python CI lanes discover the new suite with no additional
job or external package. No C++ or CTest changes.

Actual reference-resource observations: **NOT RUN**. The next review
M530 will record the measured accept/reject/unavailable statuses and
close this bounded question, rather than automatically expanding it
into another sequence of speculative probes. Any further format work
requires separate independently supported structural evidence. No
decoder or original gameplay compatibility is claimed.
