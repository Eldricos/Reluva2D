# STAFU M526 — archive census results and research priorities

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Reviewed baseline:** `9c90443b4a7112598e1b13ba9e1edbd3d19c5d2d` (M525).
[M524 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52908253086)
and [M525 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52909216983)
both completed successfully. This is a result/provenance review, not a
new binary-format experiment.

**M527 follow-up:** [FVF scope and metadata](stafu-m527-fvf-scope-and-metadata.md)
implements the bounded census and endpoint-metadata tests. Actual loose-CD
source results remain pending in the historical M527 pre-run report.
**M528:** [Actual FVF results](stafu-m528-fvf-results-and-next-format.md) establish
27 loose CD-root FVF candidates and close the numerical census discrepancy.
No codec is established.

## 1. Operator evidence and verification

The operator returned `m525-archive-census.txt` after M525. The uploaded
UTF-16LE (BOM) report is 2,642 bytes; SHA-256
`d72f96f6141fd704558dd14a78b4b17f6bd90808f4294d56bbe01ab89b8775a5`.
Its [normalized UTF-8 aggregate report](stafu/research/results/m525-archive-census.txt)
has SHA-256
`8a4ec76bae9fafc0a2f0bb43dce75b0ae8f395e88459ba8eca2f0d34403def2e`
(1,318 bytes, LF line endings). No resource filenames, paths or payloads
were added. The operator's archive itself was not available here: these
checks validate the report's consistency and comparison arithmetic,
not a separate reread of the underlying game archive.

| Metric | Reported value |
|---|---:|
| Archive bytes | 476,462,541 |
| Central directory offset | 475,613,967 |
| Central directory bytes | 848,552 |
| Raw entries / file entries | 14,647 / 14,647 |
| Explicit directories | 0 |
| Extensionless | 2 |
| Uncommon extensions | 0 |
| Duplicate case-folded groups / excess | 0 / 0 |
| Independent metadata reader | MATCH |
| Historical entry count delta | 0 |

Reported central-directory SHA-256:
`ab9110bdcf5ad9d6e4c77f9f46f5f061bce094583ba44a01a87f00d181e18a3d`.
This is **not** the SHA-256 of the full archive. The reported directory
size and offset agree with the historical
[archive research](stafu/research/resource-archives.md).
The arithmetic reconciles: 14,645 extension-bearing entries + 2
extensionless = 14,647 file entries; + 0 directories = 14,647 raw
entries. The archive size minus the reported directory end is 22 bytes.
The reported census status is PASS (successful measurement), 4/5
prespecified family matches, read-only, decoderConfirmed=0.

## 2. External catalogue comparison

Re-read the independent [FILES.md catalogue](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/FILES.md)
at the original pinned revision used in
[M524](stafu-m524-independent-format-evidence.md); file blob ID
`15e3f1e995778b6d83fb45f1f44221463f89aac9`.
The same documented counting rule (57 numeric rows, 52 counted;
VAC subcategories not double-counted) totals 14,674 across 35
extension/extensionless categories. The five frozen M524 family
predictions are:

| Family | Published | Local main ZIP | Delta | Result |
|---|---:|---:|---:|---|
| SPR | 666 | 666 | 0 | MATCH |
| SPT | 9 | 9 | 0 | MATCH |
| RM | 5 | 5 | 0 | MATCH |
| SCR | 153 | 153 | 0 | MATCH |
| FVF | 27 | 0 | -27 | MISMATCH |
| Total (all categories) | 14,674 | 14,647 | -27 | MISMATCH |

As a separately labeled **post-hoc** comprehensive crosscheck, compare
the union of the published and local report categories, treating an
absent category as zero. All 34 non-FVF categories match, including
extensionless. No unexpected extension is reported. The only numerical
difference is FVF, accounting for all 27 entries of the total discrepancy.

This supports the catalogue's aggregate comparability substantially
more strongly than the earlier partial sample. It does **not** prove
that both inventories represent identical files, hashes, releases,
format semantics or compatible implementations. Nor does it prove that
27 FVF files exist outside the archive: that remains a scope hypothesis.
The historic CD detector requires `TITLE.FVF` as a separate file,
which is a concrete reason to distinguish CD-root and archive scope.

## 3. Implications and resource priorities

| Priority | Area | Rationale / next evidence |
|---|---|---|
| High, blocked | SPR/SPT | Census confirms 666/9 entries; earlier M448 five-resource sample covers only a small portion of that corpus. A public tool author reports support, but the investigation has no independently validated payload specification. Retain the structural findings; do not revive correlation sweeps or assert compression solved. |
| High, actionable | FVF source scope / outer metadata | Only discrepant category; independently published container documentation exists. Test the scoped source-presence and container metadata claims rather than decode or play original media. |
| High, subsequent | Structured data | BST (3,003), DB (3), and SCR (153) counts agree. Counts alone don't establish schemas or original behaviour. Separate public astrogation-format documentation is a potential basis for independent metadata questions after checking past coverage. |
| Medium | RM/IMG and palette | Existing candidate research and external catalogue claims remain partial; prioritize a genuinely independent structural specification rather than repeated visual/palette guesses. |
| Maintenance | Launcher, ZIP access, host | Accepted existing infrastructure; no new launcher milestone warranted. |

Audio-family counts are available in the aggregate report, but audio asset
extraction/playback or reconstruction is not part of this roadmap.
Original game behaviour, level content, dialogue, image/video decoding
and playable compatibility remain unestablished.

## 4. Next selected task — M527 (bounded FVF scope and metadata gate)

A concrete question now exists that is independent of the old SPR
correlation loop: **does the loose CD-source inventory explain the absent
FVF category, and is the separately documented FVF outer-container
metadata consistent with the tested local files?**

- Use only the operator-selected local CD source root, read-only.
  Distinguish root/recursive loose file scope from main archive.
  Count FVF candidates, separate duplicate or inaccessible paths,
  and reconcile to the externally reported 27. No extraction,
  installation, resource names or content in the report.
- The existing [FVF community documentation, revision 16090](https://wiki.multimedia.cx/index.php?title=FVF&oldid=16090)
  gives an independent lead about container block/frame organization.
  Before implementing any probe, examine currently available prior
  output/index evidence for overlapping FVF work (earlier original
  TITLE.FVF investigations existed; early coverage is incomplete).
  Freeze a distinct, bounded outer-metadata claim with explicit
  pass/fail/unsupported criteria; if no genuinely distinct claim,
  perform scope reconciliation only and stop.
- Validate any generic metadata reader on authored fixtures and report
  aggregate header/extent/consistency results only. No compressed
  payload processing, frame rendering, audio extraction, decoder,
  original game content or behaviour reconstruction. Do not count an
  unsupported header as a successful parse.
- Acceptance: scope explicitly recorded, 27 compared against observed
  count (match/mismatch/unavailable), conservation checked and any
  new prespecified structural checks are reported with coverage,
  counterexamples and limits. One bounded milestone, not a new
  sequence of variations; proceed to a different independently
  supported metadata question if blocked.

SPR remains the principal unresolved image-format question. The author
documentation lead from M524 is retained: a separately attributable
metadata/format specification could clarify the outstanding questions;
no third-party implementation or original artwork should be copied.
No author contact was made. The next actionable task does not claim
that FVF is a substitute for solving SPR compression.

## 5. Disposition

M525's local archive-census gate is accepted, with a real and explicitly
retained count mismatch. M526 completes the M523–M526 research reset phase:
the external catalogue is strongly corroborated at count level, and
FVF is the isolated scope discrepancy. M527 is the bounded next research
task; the [M523](stafu-m523-research-reassessment.md) stop rules and
launcher maintenance policy remain active. No code, CI configuration,
or regression registration is changed in M526.
