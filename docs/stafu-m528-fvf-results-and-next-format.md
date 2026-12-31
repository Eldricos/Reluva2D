# STAFU M528 — FVF source scope reconciled and next research priority

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Reviewed baseline:** `d1aac85629845fe7eb7a6499f8e2b7a38df18939` (M527).
[M526 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52911271429)
and [M527 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52911967364)
were both still in progress when checked; no hosted acceptance is inferred
from the operator results. M527's 40/40 combined local Python tests are
documented in [M527](stafu-m527-fvf-scope-and-metadata.md).

**M529 follow-up:** [Astrogation database metadata](stafu-m529-astro-database-metadata.md)
implements bounded structural checks on the two database identities. Actual
operator source observations were pending at M529. [M530 — actual database
results](stafu-m530-astro-results-and-counterexample.md) records the counterexample
and next bounded step; no game data is reconstructed.

## 1. Operator result and provenance

The supplied `m527-fvf-metadata.txt` is 2,164 bytes, UTF-16LE with BOM,
SHA-256 `5fbe8715ac63e324100e4c24a489b85df7381a0324277fef2a5a945f057743d5`.
The [normalized UTF-8 aggregate report](stafu/research/results/m527-fvf-metadata.txt) is 1,079
bytes with LF line endings, SHA-256
`48fb40d7f97c109eb34e939e9d903c041a2ea7fd3063474cc9add3246c4390d2`.
Only the aggregate two-line report is committed: no original media,
filenames, paths, headers or payload bytes.

The returned census is complete for the declared ordinary loose-file
scope: 95 scanned entries, 27 root FVF candidates, zero nested,
zero scan errors, skipped links/reparse points, special entries or
duplicate case-folded path/basename groups. Limits were not reached.
All 27 metadata probe statuses report OK. The original CD source was
not available in this workspace; this review verifies the uploaded
report and arithmetic, not the underlying files independently.

## 2. Census reconciliation (M525–M528)

| Scope | Published | Observed | Delta |
|---|---:|---:|---:|
| Non-FVF archive categories (34) | 14,647 | 14,647 | 0 |
| Loose FVF candidates | 27 | 27 (all CD root) | 0 |
| Combined numerical total | 14,674 | 14,674 | 0 |

[M526](stafu-m526-census-results-and-priorities.md) found no FVF in the
main ZIP, whereas the independent
[FILES.md catalogue](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/FILES.md)
lists 27. All non-FVF categories matched. M527's scope-specific count
now accounts exactly for the discrepancy: 14,647 main-ZIP entries plus
27 loose root FVF files = 14,674. Both root and recursive FVF count
comparisons report MATCH. This **closes the numerical census discrepancy**
for these tested scopes and supports the loose-source explanation.
It does not prove independent catalogue file identity, content hashes,
full-release equivalence or required runtime dependencies. This is a
reconciliation of the defined scopes, not a claim that everything on
the CD (including setup files, etc.) totals 14,674.

## 3. FVF metadata hypotheses (M527)

| Frozen endpoint hypothesis | PASS | REJECT | UNAVAILABLE |
|---|---:|---:|---:|
| Signature | 27 | 0 | 0 |
| Endpoint order and bounds | 27 | 0 | 0 |
| Endpoint alignment | 27 | 0 | 0 |
| Endpoint header size | 27 | 0 | 0 |
| Endpoint current extent | 27 | 0 | 0 |
| Total check outcomes | 135 | 0 | 0 |

All rows conserve the 27-candidate denominator. The report's 1,728
metadata bytes examined equals 27 × 64, the planned maximum per file;
maxMetadataBytesPerFile=64. The aggregate summary is checks=PASS,
readOnly=1, decoderConfirmed=0. These 135 outcomes are five correlated
observations on 27 files, not 135 independent inputs.

The results support the specific outer-endpoint claims derived from
[MultimediaWiki FVF](https://wiki.multimedia.cx/index.php/FVF)
on this tested corpus. They do not validate all block chains, frame
boundaries, header fields, media formats, rendering or playback. No
original frame, audio, video or compressed payload was processed by the
diagnostic, and none is included in this review. Do not call this a
completed FVF implementation or decoder.

**Disposition:** M527 operator result accepted for the scoped comparison;
M528 review complete. Stop FVF scope/endpoint work here. Further
container investigation requires a separate evidenced need rather
than another variation of the same checks.

## 4. Next priority — M529: astrogation database structural metadata

SPR/SPT remain the highest unresolved image-format issue. The M524
third-party project describes sprite support, but a separately validated
payload specification has not been established. Do not resume speculative
payload alignment, recreate original assets, or promote the synthetic
reader to an original-game parser. A separately attributable, authorized
metadata specification would be a useful lead; no author contact or
third-party implementation inspection occurred here.

The next actionable distinct resource family is structured database
metadata, not more launcher or FVF work.

- Source: [pinned ASTRO.md](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/ASTRO.md),
  blob `1dfd75d54afa1fb47a6dd460e4c921cfc62a0c5d`. Re-read the
  documentation's file-format section in M528. It distinguishes
  astro.db and astromap.db and describes offset-table/record-size
  hypotheses, including explicitly uncertain offsets. It is community
  documentation, not a verified complete specification. The repo has
  substantial COMPUTER.DB index work and historical ASTRO.DB archive
  integrity observations, but no distinct astrogation-named parser
  or test path appeared in the current tree. Earlier M1–M242 coverage
  remains incomplete.
- M529: first review previous astro-related evidence and select a
  **single bounded metadata question** that does not repeat archive
  identity checks. Prefer generic file-header/offset-table span,
  cardinality and bounds invariants supported by the external document.
  Freeze exact predictions and negative/unsupported cases before
  measuring. Test only read-only aggregate metadata and independently
  authored fixtures; no original names, map coordinates, world
  layout, story, save-state content or gameplay behaviour are reconstructed
  or exported. No third-party implementation is copied or inspected.
- If the available documentation or prior evidence does not support
  a distinct falsifiable question, mark it blocked and stop rather
  than repeat structure guesses. Record a pass/reject/unavailable
  outcome and a direct reason to continue or close the question.

Preserve existing launcher, resource lookup and regression infrastructure.
This phase review changes documentation and aggregate evidence only;
no engine code, CTest registrations or CI configuration changed.
