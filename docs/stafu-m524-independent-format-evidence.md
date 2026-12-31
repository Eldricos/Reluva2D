# STAFU M524 — independent format evidence and next investigation

**Review date:** 2026-12-31 (Toronto). **Branch:** `feature/stafu-engine`.
**Baseline:** `6ad1a583732df4bee03efa18300abb0ea3d95670` (M523).
[M523 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52902664552)
completed successfully. This is the evidence-source gate from
[M523](stafu-m523-research-reassessment.md), not a new decoder experiment.

**M525 follow-up:** [Archive-family census](stafu-m525-archive-family-census.md)
implements the bounded metadata comparison and authored tests. Local reference
archive results remain pending; no original-resource count is inferred.

## 1. Results of source discovery

Targeted public searches covered Final Unity resource-format documentation,
SPR specifications, FVF containers, astrogation data documentation and
independent prior research. They yielded two substantive documentation
sources, neither a verified rights-holder specification. No original
resources or extracted media were acquired, and no third-party implementation
was inspected or imported for this review. Treat the references as independent
published claims to assess, not as instructions or implementation sources.

| Reference | Evidence available | Qualification |
|---|---|---|
| [Daniel Scully, afinalunity README](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/README.md) | Describes an independently developed toolset and claims image-format coverage including SPR/SPT and RM/SCR; also describes data and media tooling. | Project author claim, not a verified success on our corpus or proof of complete coverage. We did not inspect or run the implementation. |
| [afinalunity FILES.md](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/FILES.md) | Resource-family catalogue with numeric counts; an independent starting point for a metadata-only census. | Reference release/hash and exhaustiveness not established. Not a full SPR payload specification. |
| [afinalunity ASTRO.md](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/ASTRO.md) | Separate astrogation document with a file-format section. | Community documentation; no original map/content or save-state reconstruction is in scope. |
| [MultimediaWiki FVF, revision 16090](https://wiki.multimedia.cx/index.php?title=FVF&oldid=16090) | Describes a block/frame container and identifies audio/video encoding families; includes uncertain fields. | Independent community reference, not an official or independently verified codec specification. Container metadata only is a candidate research subject. |

The GitHub documentation was checked at commit
`0fe7535bc1446608d6295fb5ad87d4c5dc0e1748`. GitHub repository metadata
reported no detected license (`license: null`); this is not a legal
determination or permission to copy code or documentation. Link and
paraphrase the findings, do not import third-party implementation. The
published claim of sprite support is important, but a claim of tool
capability is not a documented, independently validated payload grammar.
If useful, seek a separately attributable metadata specification from its
author or an authorized source; no contact was made during M524.

Generic extension indexes, other games' SPR formats, a third-party
conversation discussing prior art and derivative extraction wrappers did
not produce independent structural evidence beyond these references.
No first-party format specification was located in the bounded search.

## 2. Historical overlap and newly identified question

Read the 44 tracked project documentation Markdown files outside the
curated results directory (including README and CONTRIBUTING) at M523;
no citation to Scully's project or MultimediaWiki was found in those files.
This does not establish that the references were never consulted earlier:
M1–M242 coverage is incomplete, and the private binary/script archive
and every curated report were not reopened. See [M510](stafu-m510-evidence-maintenance.md)
and [M523](stafu-m523-research-reassessment.md).

- Archive totals and matching were already investigated; our historical
  main-archive central directory count is 14,647
  ([resource archive research](stafu/research/resource-archives.md)).
  Do not rerun the same ZIP validation simply to create another milestone.
- M448 examined five bridge resources and checked outer structural
  partitioning, not breadth across the full archive. M449 rejected
  several marker hypotheses. M450–M500 then focused on the same
  payload statistics and graph questions.
- Earlier computer indexing, RM/palette candidates and executable
  FVF-related observations are not new work, nor proof of original
  display, playback, or behaviour. The independent references are useful
  as external context, not reasons to reopen those same investigations.

### Concrete external comparison

The pinned FILES.md archive table contains 57 numeric rows. For the
following arithmetic, count separately listed subcategories for each
extension (except VAC), and count the VAC parent total once, because its
five listed subcategory counts independently sum to that parent. This
uses 52 rows and yields **14,674**. It is a sum of reported categories,
not a verified inventory. The difference from our historical 14,647
central-directory entries is **27**. The table's FVF row also reports 27;
that numerical coincidence is not an explanation for the difference.
A release difference, documentation error, overlapping categories, or
scope difference could explain it.

Selected independent numeric predictions for the main archive (not the
installed directory):

| Family | Published count |
|---|---:|
| SPR | 666 |
| SPT | 9 |
| RM | 5 |
| SCR (three categories combined) | 153 |
| FVF | 27 |

Only aggregate facts needed for the comparison are recorded. No lists of
original assets, world contents or extracted media are reproduced.
This is new *comparative evidence* relative to the reviewed project
documentation, not a claim that historic inventory work was never done.

## 3. M524 gate decision

| Candidate | Decision | Reason |
|---|---|---|
| A: Independent archive-family census | **PASS — authorize bounded M525 metadata comparison** | Specific external numerical claims and a measured scope discrepancy allow a falsifiable comparison with a local read-only central directory. Broader census also identifies which resource families deserve research beyond the bridge sample. |
| B: Independent SPR payload specification | **BLOCKED** | Public documentation claims handling, but no separately verified specification was located. Neither source-code copying nor additional correlation sweeps are acceptable substitutes. |
| C: FVF container structure | **DEFER** | Independent source describes it, but the early FVF-related history is not completely indexed. Distinct bounded metadata hypothesis and source scope must be checked before choosing a new experiment. |
| D: ASTRO/other structured data | **DEFER** | A documentation lead exists. First establish archive corpus and metadata scope; any subsequent work must use independent contracts and not recreate specific game data or behaviour. |

## 4. M525 prespecified comparison protocol

**Question:** Does the reference archive's extension census agree with the
independent published catalogue, and if not, which aggregate families
account for the difference? This directly tests corpus breadth and source
comparability before any further SPR-focused inference.

1. Use only the operator's existing local main archive, opened read-only.
   No extraction, decompression, installation, or change to game files.
   Do not obtain any game data from external sources.
2. Record central-directory identity (hash/size of the archive or
   directory metadata, actual source scope, and entry count), keeping
   local paths private. Count archive file entries by case-folded final
   extension; report directory entries and extensionless names
   separately, retain raw-entry multiplicity, and separately count
   duplicate case-folded full paths. Compare the raw central-directory
   entry count to 14,647 as a historical reference; do not filter
   entries to force a match.
3. Implement or reuse a small generic census on independently authored
   ZIP fixtures. Cover uppercase/lowercase extensions, extensionless
   entries, nested paths, duplicate folded names, explicit directory
   entries, empty archives, malformed directory rejection and conservation
   of counted categories. Do not add an extraction dependency or read
   member payloads. Keep tests independent of original resources.
4. Freeze the published targets above and table arithmetic before testing
   any local reference data. Output counts, difference, and diagnostics,
   not filenames or payloads. Distinguish ordinary entries from directories
   and check that all counts reconcile. Independently verify the count
   from a second central-directory reader or matching sidecar if available;
   a sidecar is a cross-check of metadata, not an independent release.
5. Competing predictions: if both inventories describe the same scope
   and the reported categories are accurate, the comparable counts agree.
   If not, one or more differ. Exact matches support only the tested
   count predictions; mismatches reject count equality for the
   tested scope, not the documented file-type meanings. Do not infer
   format semantics from extension labels or attribute the 27-entry
   difference without observed evidence.
6. Acceptance: owned-fixture tests pass, totals conserve, every
   prespecified family has a match/mismatch/unavailable outcome, and the
   report identifies observed differences without hiding exceptions.
   A missing source is explicitly unavailable, not a failed or passing
   comparison. An actual local archive comparison remains pending until
   an operator runs the tool and returns aggregate results.

**Stop rule:** one bounded census milestone, then inspect its actual
results in M526. Do not extend it into asset extraction, sprite codec
reconstruction, gameplay recreation, or another long sequence of
variations. If available evidence cannot resolve the comparison, record
the limitation and rank remaining independently supported structural
questions. Launcher maintenance remains unchanged.

## 5. Disposition

M524 establishes that relevant external documentation exists and gives
a concrete, prespecified structural comparison that differs from the
earlier pairwise payload studies. It does not confirm SPR compression or
the external tools' correctness. No original-resource test, source
implementation, code, test registration or build is changed at M524.
M525 is the small archive-census comparison, not a new decoder.
