# STAFU M530 — astrogation metadata results and counterexample

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Baseline:** `b12a6e1a0b379afdcf0fb5c4da226c86aa58496a` (M529).

[M526](https://github.com/Eldricos/Reluva2D/actions/runs/52911271429),
[M527](https://github.com/Eldricos/Reluva2D/actions/runs/52911967364),
[M528](https://github.com/Eldricos/Reluva2D/actions/runs/52912290219)
and [M529 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52912918781)
all completed successfully. The local 61/61 authored-fixture tests are
recorded in [M529](stafu-m529-astro-database-metadata.md); no fresh
build or hosted test-log count is claimed here.

**M531 follow-up:** [Bounded range classification](stafu-m531-astromap-range-classification.md)
is implemented and locally fixture-tested. Actual reference results remain
pending at M531. [M532 — range results](stafu-m532-astromap-range-results-and-stop.md) records all 29 lower-bound rejections and closes the question.

## 1. Operator evidence

The supplied `m529-astro-metadata.txt` is 3,090 bytes, UTF-16LE with BOM;
SHA-256 `bdca45bcfe06f934b32e48212fcd49eb776ef5efe67a41663f376f472ee0b0b3`.
The [normalized UTF-8 aggregate report](stafu/research/results/m529-astro-metadata.txt) is
1,542 bytes with LF endings; SHA-256
`74b7863bd5e6459b3d7d27fed022ff61f0c1d9845ca9b30979195a94cb2d808c`.
Only aggregate metadata is committed, not resource records, individual
offsets, coordinates, world content or media. Original source files
were not available to the reviewer.

Both source scopes report OK. The reported archive central SHA-256
`ab9110bdcf5ad9d6e4c77f9f46f5f061bce094583ba44a01a87f00d181e18a3d`
equals the [M525 report](stafu/research/results/m525-archive-census.txt).
This is agreement of reported central-directory identities, not
independent verification of full archive bytes.

| Resource | Installed | Main archive |
|---|---:|---:|
| ASTRO.DB | 314,871 bytes / OK | 314,871 bytes / OK |
| ASTROMAP.DB | Missing | 256,512 bytes / OK |

ASTRO.DB's sizes agree with the historical archive evidence. Matching
sizes and four outcomes do not prove byte identity. The missing
installed ASTROMAP.DB is explicitly unavailable, not rejected.
Logical metadata bytes requested: 8 + 8 + 2,048 = 2,064.

## 2. Frozen ASTRO.DB outcomes

| Claim | Installed | Archive |
|---|---|---|
| sector_system_spans_fit | PASS | PASS |
| fixed_prefix_fits | PASS | PASS |
| station_span_fits_before_strings | PASS | PASS |
| station_span_exact | PASS | PASS |

Both fixed-span size checks and both proposed station-region
arithmetic conditions hold in the two tested copies. Exact-fit
supports the tested metadata relationship, not the actual semantic
meaning of alleged fields or full record boundaries. Do not infer
complete layout, record values, cross-references or game behavior.

## 3. Frozen ASTROMAP.DB counterexample

| Claim | Archive |
|---|---|
| offset_table_fits | PASS |
| declared_data_start_fits | PASS |
| all_record_headers_in_bounds | REJECT |
| distinct_offsets | PASS |
| record_header_spans_disjoint | UNAVAILABLE |
| minimum_offset_matches_data_start | REJECT |

512 table values are distinct; 483 meet the combined proposed range
predicate. **29 of 512 do not meet it** (5.6641%, with 94.3359% in
range). The claimed exact minimum offset fails. M529's prerequisite
for the disjoint-header test failed, so that claim is unavailable.

This is a real counterexample to the tested interpretation of the
[pinned ASTRO.md notes](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/ASTRO.md).
It does not establish that 29 records are corrupt or that all 29
are outside physical file bounds. The M529 predicate combines a
hypothesized lower bound (0x4000) with a physical upper bound (file
length minus a proposed 36-byte span). The aggregate cannot
distinguish failures of those two conditions, nor establish the
actual start or semantics of any record.

## 4. Reconciled outcomes and decision

| Source/resource pair | PASS | REJECT | UNAVAILABLE |
|---|---:|---:|---:|
| Installed ASTRO.DB | 4 | 0 | 0 |
| Archive ASTRO.DB | 4 | 0 | 0 |
| Installed ASTROMAP.DB (missing) | 0 | 0 | 6 |
| Archive ASTROMAP.DB | 3 | 2 | 1 |
| Total | 11 | 2 | 7 |

Recomputed counts agree exactly with the report summary.
`checks=PASS` means successful measurement of both resource
identities across requested sources, not that every hypothesis
passed. These are 20 claim outcomes, not 20 independent files.

Accept M529 as a successful diagnostic with counterexamples.
Close the original ten-predicate measurement and retain the
rejections. Neither an original-game decoder nor playable
compatibility is established. SPR remains unresolved.

## 5. Next priority — M531: one bounded counterexample classification

M529 exposed a specific ambiguity in an external claim. One follow-up
is justified to separate the two kinds of range rejection, not to
sweep alternative layouts:

- Reuse the read-only 2,048-byte metadata table and explicit bounds.
  Divide values into mutually exclusive categories: candidate begins
  within the table, between table end and proposed data start, within
  the proposed data range, or beyond the physical upper bound.
  Handle short input/unsupported source and require conservation.
  Return counts only; no individual offsets, minimum values, pointed-to
  records, coordinates, names or content.
- Compare provenance and size with M529; the same source is expected
  to retain 483 in the proposed-range bucket and 29 in other buckets.
  A discrepancy is reported, not forced into agreement.
- If all 29 satisfy physical span containment but precede the proposed
  start, reject that lower bound as universal; if any violate physical
  containment, report it separately. Neither result establishes a
  replacement boundary or the semantics of the table.
- Author negative/boundary fixtures first, including equality and
  one-byte edges. Stop after M532 result review; do not turn this
  counterexample into iterative guessing or original-content research.

Then prioritize a separate independently documented structural
question for another resource family or an attributable SPR format
documentation lead. Launcher maintenance and M523 evidence rules
remain active. This review changes only documentation and aggregate
evidence, not code, tests or CI configuration.
