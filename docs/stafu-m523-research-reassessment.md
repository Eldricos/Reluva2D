# STAFU M523 — resource-format research reassessment and roadmap reset

**Review date:** 2026-12-30 (Toronto). **Branch:** `feature/stafu-engine`.
**Reviewed baseline:** `cac81386f7b4d0c00d932bf2d4342a17a71e1c1f` (M522).

## Decision

The operator correctly identified a mismatch between the project goal and the
recent work: launching and reliably accessing files does not establish how to
interpret their contents. Accept the launcher as a usable development tool and
move it to maintenance mode. Prioritize independent, non-reconstructive
resource-format investigation and knowledge gaps over additional launcher UX,
synthetic demos, or hypothetical save/state features.

[M522 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52900520382) is
completed successfully; all three jobs report success. M521 is the last
baseline for which the review cites exact CTest and packaging counts (119/119
CTest executions, eight packager tests, and extracted SDL smoke). M522 job
logs were not available to this review, so its counts are not independently
restated. The operator reports “All added launcher features seem to work
correctly.” Record this as general manual acceptance, not individual A–F
results or verification of a particular artifact hash/Windows version.
Keep all existing regression tests; address actual regressions or a concrete
research blocker, not new launcher feature work for its own sake.

This roadmap supersedes the proposed M523–M526 launcher/sample phase in
[M522](stafu-m522-phase-acceptance-review.md). It does not assert playable
compatibility or schedule reconstruction of proprietary game content.

**M524 follow-up:** [Independent format evidence](stafu-m524-independent-format-evidence.md)
identifies two public documentation leads and a prespecified aggregate archive
census comparison for M525. No SPR codec specification was established. The
M524 gate is complete; M525's scope is bounded by the new report.

**M526 follow-up:** [Census results and priorities](stafu-m526-census-results-and-priorities.md)
closes this phase with the operator's actual aggregate counts. M527 is the
next bounded FVF source-scope/metadata gate; the SPR payload question remains
blocked and launcher maintenance remains unchanged.

## 1. Scope and source limitations

This is a cross-phase reassessment of available evidence from the early work
through M505, plus the subsequent evidence and infrastructure reviews.
It uses the pinned Git tree, the subsystem pages, early and later archive
indices, representative early curated reports (SPR milestones 31, 35, 40,
45, 50, 54, 57, 59; M243, M260, M278, M281, M300, M319, M325), the recorded
M448–M461 inline diagnostics, [M500](stafu-m500-graph-research-summary.md),
[M505](stafu-m505-parser-contract.md), and
[M506](stafu-m506-readiness-review.md)/[M510](stafu-m510-evidence-maintenance.md).
It is a thematic audit, not a claimed line-by-line revalidation of every
historical report or experiment.

- M510 records 207 early curated reports and 122 from M326–M447; its coverage
  index spans M243–M509, with explicit gaps. All 209 members of the then
  accessible early curated ZIP matched Git blobs in that audit; 24 available
  report copies had hashes recorded. These figures are historical checks, not
  a new raw-source archival verification.
- Before M243, the early index includes legacy SPR milestone reports and
  unnumbered sets, and the repository has numbered scripts for 24 distinct
  milestones, M183 and M184, M186–M207. Continuous M1–M242 coverage
  is **not established**. Absence of an indexed report is not evidence that
  the experiment was never attempted. Legacy report labels are not silently
  mapped onto a different milestone numbering system.
- M448–M472 contain a mix of inline, hashed pasted copies, and attachment-only
  records. M473–M498 have script paths and the later aggregate context but
  incomplete raw output access; M499–M505 have the documented summaries and
  copy metadata. See the [coverage index](stafu/research/results/MILESTONE-COVERAGE.md).
- The earlier private raw-script/binary archive and original game files
  were not reopened in M523. No raw asset data, executable excerpts,
  unverified raw archive hashes, or recreated content are added. No new
  experiment or build was performed.

## 2. Evidence ledger: what is actually known

| Stage / source | Retained observation | What remains unknown or was rejected | Decision |
|---|---|---|---|
| Early source, ZIP and inventory ([archive research](stafu/research/resource-archives.md)) | 14,647 entries reported in the main archive and directory; historical size/CRC matching and sample read checks. | Required files for runtime, complete install behavior, all release variants. Archive decompression is not image decompression. | Keep source access infrastructure and tests. |
| Earlier SPR container, event/reference, candidate image and GIF investigations ([early index](stafu/research/results/EARLY-INDEX.md)) | Container traversal, image/event/reference records and candidate payload/bit-reader tools exist in the repository. Early work includes encoding, resolving, spacing, substitution, periodicity, structure and validation surveys. | Tags, field semantics, reference behavior and candidate transforms are not a validated general format specification. An internal candidate or GIF-related helper is not proof that the format is GIF. | Retain observations, do not repeat broad candidate sweeps. |
| Earlier RM/IMG and executable observations ([palette](stafu/research/palette-and-rendering.md), [layout](stafu/research/executable-layout.md)) | Palette-sized tables and index distributions observed; executable layout and static helper candidates documented. | Exact palette/display mapping, compositing, whether the candidate helper processes SPR payloads. | Treat as separate bounded research areas, not decoder evidence. |
| M243–M325 ([early evidence](stafu/research/results/EARLY-INDEX.md)) | Shared-region, anchor, gap, suffix, control, boundary and transition comparisons; M278 reports 39 pairs across 5 resources. M325 structural observations distinguish records, chunks and direct/reference entries. | Pairwise similarity and candidate boundaries do not specify token or image semantics. | Retire unchanged alignment/field-guessing variations. |
| M326–M447 ([later index](stafu/research/results/INDEX.md), [resource management](stafu/research/resource-management.md), [I/O](stafu/research/stream-and-file-io.md)) | Static loader/object tables, address mapping, relocation and caller searches; generic stream, allocation, logging and graphical-state candidates classified. | No verified SPR-specific semantic contract or decoder. A raw call pattern is not an executed runtime path; a generic stream helper is not a codec. | Do not reopen speculative static control-flow searches without independently justified evidence. |
| M448–M449 ([M500](stafu-m500-graph-research-summary.md), [M510](stafu-m510-evidence-maintenance.md)) | Five tested resources; 29/30 checks passed. 44 direct observations and five references reported. Both observed markers occur in one resource. | Resource-wide marker uniformity, marker determined by dimensions alone, and disjoint payload-size ranges were rejected for this sample. | Preserve counterexamples; do not assume a marker's meaning. |
| M450–M472 (inline diagnostics, scripts, [M510 coverage](stafu/research/results/MILESTONE-COVERAGE.md)) | Same-marker pairs can share long identical prefixes/suffixes; mixed-marker comparisons can differ sharply. Ordered matching reveals variable-length unmatched intervals and shifted long matches. M461 reports some short local matches and explicitly qualifies edit alignment. Terminal padding and bit partition studies followed. | None establishes a codec grammar, actual field boundaries, marker semantics or terminal padding semantics in general. Shared bytes or edit operations can admit different explanations; sample correlations are not a semantic oracle. | Stop incremental bit-phase, n-gram, prefix/suffix and padding searches on the same corpus. |
| M473–M500 ([M500](stafu-m500-graph-research-summary.md)) | 70 profiles, 5,096 triple-omission trials; lower-order robustness did not imply higher-order robustness; no tested reduced profile passed every triple. | Relative graph coverage is not ground truth, a format grammar, or a global optimality proof. | Closed; no more graph tuning or new thresholds without a distinct question. |
| M501–M505 ([M505](stafu-m505-parser-contract.md)) | Authored SYN1 bounded reader/parser contract; 315,358 matching differential responses and 15,060 contract cases reported. | Synthetic agreement establishes the synthetic contract only, not external format compatibility. | Closed; reuse generic infrastructure only when an independently specified need exists. |

The observed threshold from this history is structural rather than semantic.
M325/M448 matter because they constrain the outer format in the tested sample.
A safe container reader is not an image decoder. Neither a high match count,
a passing CTest suite, nor a larger milestone number changes that.

## 3. Whole-project technical dependency map

Repository inspection confirms the following areas. This is not a percentage
of gameplay completed.

| Area | Status | Next evidence needed |
|---|---|---|
| Source detection/import/ZIP access | Implemented, regression-covered, general manual launcher confirmation | Only concrete operational gaps or newly encountered source failures. |
| SPR container and metadata | Structural parser exists ([header](../src/engines/stafu/spr_container.h)); image-payload and reference candidate helpers and tests present | Independently qualified structural specification or held-out metadata showing which outer invariants generalize, and which fail. |
| SPR payload semantics | Unresolved | Independent authoritative format documentation or an authorized, independently supplied specification; no inference of protected content from statistical resemblance. |
| RM/IMG and palette | Partial candidate tools; not confirmed visual behavior | Independent structural format evidence and supported metadata semantics; keep distinct from SPR and from original appearance. |
| COMPUTER DB / other data | Index, string/hierarchy/navigation candidates implemented and regression-covered for tested index behavior | Independent format description or schema; do not confuse indexed data with actual gameplay or reproduce original text. |
| ASTRO and other archive resource families | Archive lookup and some file identities known; full data requirements not established | Prioritize an inventory of families by extension/type/count and existing evidence, without exporting content or guessing semantics. |
| Timing, animation/state, audio/video, dialogue, scripting, navigation and persistence | Original runtime semantics not established; selected static candidates and generic host support only | Define independent interface/format requirements before implementation. Do not infer proprietary behavior or reproduce assets or game-specific sequences. |
| Runtime | Diagnostic prototype; [UI](../src/launcher/stafu_runtime_ui.cpp) explicitly labels placeholder and unimplemented gameplay, save/load and original presentation | No claim of playable compatibility; independent reusable runtime requirements only. |

## 4. New research policy (start gate for M524)

For every new investigation provide: (a) the exact open question, (b) prior
milestones checked, (c) what new independent evidence is available, (d)
competing predictions and a falsification rule, (e) limits of the inference
and the deliverable, and (f) one time-boxed decision to accept, reject or
defer. A new parameter, window length or graph metric applied to the same
inputs does not meet the new-evidence requirement.

Prioritize independently published, properly attributable documentation of
file formats/metadata or a specification from the format rights holder or
other authorized source. Record provenance, availability, scope, version,
license/permission where applicable, and contradictions; do not assume a
reference exists or search for unauthorized code or copies of original
content. A source can clarify a structural assertion without resolving
payload semantics. If a source is available, define a bounded structural
validation question and independent authored fixture or disjoint aggregate
metadata check before testing; do not output original imagery, audio,
dialogue, executable bytes or reconstructed payloads. Hold-out cases must
not be used to fit the hypothesis, and synthetic tests cannot establish a
proprietary format.

If no genuinely new source or justified independently testable question is
identified, explicitly mark the question **blocked** and move to a
higher-value resource-family evidence inventory instead of another series of
repetitive SPR diagnostics.

## 5. Active roadmap

| Milestone | Work | Acceptance / stop gate |
|---|---|---|
| **M523 — reassessment (this document)** | Consolidate earlier work and close low-yield approaches. Move launcher to maintenance. | Evidence ledger, bounded scope, explicit unknowns, active plan updated. |
| **M524 — evidence-source and hypothesis gate (next)** | Identify independently available, attributable format descriptions/specifications and new structural evidence. Check against earlier indexed experiments; inventory candidate evidence for SPR and other resource families where practical. | Report actual sources and scope, or explicitly report none located. For any proposed experiment, state competing predictions, disjoint controls, measurable success/failure and non-reconstructive outputs. If no qualifying source, do not invent an M525 SPR experiment. |
| **M525 — bounded evaluation (conditional)** | Test only a qualifying new structural hypothesis defined by M524. Independent authored fixtures and/or authorized aggregate metadata only. | Report observed pass/fail with provenance and coverage; preserve counterexamples; no decoder claim. If source gate failed, instead consolidate resource-family metadata and rank unresolved independent format questions; no repetitive SPR probe. |
| **M526 — dependency and results review** | Assess the remaining format requirements and choose the next highest-value independently supported task. | Update the evidence table, note blockers and explicit limits; only schedule implementation when there is an independently specified reusable contract. |

**Maintenance rule:** launcher/packaging and common platform work remains
supported, but is not its own active milestone stream unless a regression
or concrete blocker is reported. Preserve CI and combine logically related
documentation changes in one commit. Do not spend another long sequence of
milestones on infrastructure or self-referential statistical refinement
without measurable progress on the research question.

## 6. Disposition

M523 is a documentation and decision milestone only; it does not establish
a decoder or original-game compatibility. The research reports and existing
code remain intact. The next step is M524's evidence gate, not another
launcher or graph milestone.
