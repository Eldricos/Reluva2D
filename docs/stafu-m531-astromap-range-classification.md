# STAFU M531 — bounded ASTROMAP.DB counterexample classification

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Baseline:** `280a3f4af853da20439a5828959295f0d0ffaed5` (M530).
[M530](stafu-m530-astro-results-and-counterexample.md) retained 29 of 512
values that failed the M529 combined range predicate. This is the one
prespecified follow-up to distinguish failures of the proposed lower
bound from actual span containment failures. No original database was
available locally.

## Run from repository root (PowerShell, Python 3.12)

```powershell
python scripts/stafu-m531-astromap-range.py "games\STAFU-CD\STTNG.ZIP" | Tee-Object -FilePath m531-astromap-range.txt
```

Adjust the archive location if necessary. Return `M531_RANGE` and
`M531_SUMMARY` lines; do not upload the archive or database. No rebuild
or additional Python package required.

## Frozen classification

Reuse the M529 assumed 512 little-endian values (2,048 metadata
bytes), proposed lower bound 0x4000 and proposed 36-byte target span.
Do not alter the hypothesis, infer replacement offsets, follow any
value into records, or correlate world contents.

For a supported length (at least the proposed start plus the span,
and no larger than M529's 16 MiB cap), assign each value to exactly
one category:

| Bucket | Predicate |
|---|---|
| within_table | Below table end, with a physically contained proposed span. |
| between_table_and_proposed_start | At or after table end and below proposed start, with a physically contained span. |
| within_proposed_range | At or after proposed start, at or before file size minus proposed span. |
| beyond_physical_upper_bound | Greater than file size minus proposed span (checked first). |

Equality at the table end and proposed start belongs to the next
interval; the physical upper bound is inclusive. Short/unsupported size or unreadable table is unavailable.
The four buckets must total 512, and the sum of the three non-proposed
range buckets must equal the original predicate's rejection count.
This is not a record-layout or semantic validator: even a physically
contained candidate can point into unrelated metadata. No values,
minimum/maximum offsets, names, record contents or media are output.

The historical comparison uses the central-directory SHA-256 and
reported member length from M529. For that identity, expect 483 in
the proposed range, 29 outside. If the actual count differs, report
MISMATCH; a different identity/size is NOT_COMPARABLE. A matching
central-directory hash and member length do not prove identical
full archive or member bytes. Report a measured mismatch as a finding,
not a tool failure.

The diagnostic reuses M529's constants and bounded M525 ZIP directory
validator, compares independent central name lists before matching
a unique case-folded member basename, rejects unsupported or ambiguous
sources and checks size/mtime and central-directory consistency.
No extraction or writes; standard ZIP buffering/transport decompression
may read more than the 2,048 logical metadata bytes requested.
Both compressed and uncompressed member sizes remain capped. Original
record data is never exported; only aggregate counters, status and
central-directory identity appear.

## Local validation

```sh
python -m unittest discover -s scripts -p 'test_stafu_m5[23]*.py' -v
```

14/14 new authored-fixture tests passed on local Python 3.12/Linux:
exact and adjacent interval edges, all-bucket conservation, minimum
supported size, short/oversize inputs, historical match/mismatch and
non-comparability, bounded synthetic ZIPs, ambiguity, unavailable
and malformed archives, size cap, aggregate output privacy, byte
preservation and CLI failure status. Combined M525/M527/M529/M531
suite: **75/75** locally. No extra CI job or dependency; existing
Python lanes discover the new test pattern. No C++/CTest changes.

**M532 follow-up:** [Reference results reviewed](stafu-m532-astromap-range-results-and-stop.md): all 29 rejects fall between table end and proposed start; none exceeds the physical upper bound. The bounded investigation is closed.

At M531 implementation time, actual reference observations remained NOT RUN. M532 will review the
four observed bucket counts and the historical comparison, retain
any mismatch, and close this bounded question. Do not make the
classification an excuse for replacement-boundary guessing or
further speculative probes. Neither a decoder nor original
game compatibility is established.
