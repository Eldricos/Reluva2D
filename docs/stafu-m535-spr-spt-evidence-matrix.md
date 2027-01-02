# STAFU M535 — SPR/SPT metadata evidence matrix and validation gate

**Baseline:** `94fa1b0f476e47a704679792e80f0259184e22a3` (M534). **Disposition:** consolidation completed; M536 experimental validation not authorized by the evidence.

## Scope and evidence levels

This is an index of bounded, previously measured metadata and published development claims, not a file specification. No new original-resource measurement, payload inspection, third-party implementation inspection or reproduction of game assets or behavior occurred. Source data were the repository's curated reports and synthesis documents, plus the operator's previously supplied M448–M472 aggregates as summarized in M523/M510. Exact raw report coverage varies; see [M510](stafu-m510-evidence-maintenance.md) and [milestone custody index](stafu/research/results/MILESTONE-COVERAGE.md). Earlier coverage remains incomplete, so absence in reviewed notes never proves absence from all historical work.

- **Observed:** reported structural fact on a particular corpus; not a general rule.
- **Rejected:** tested hypothesis has a counterexample in that corpus.
- **Claim:** external development history or authored statement, not a verified metadata contract.
- **Unknown:** no sufficient evidence for general field meanings.
- **Synthetic-only:** verified on independently authored test material; no original-format claim.

M534 documents source dependence: afinalunity acknowledges fuzzie and the FVF wiki. Preserve the pinned source links in [M534](stafu-m534-external-source-provenance.md); do not multiply correlated claims as corroboration. Do not copy original or third-party code.

## 1. Consolidated evidence

| ID | Topic | Prior observation or rejection | External claim and scope | Remaining uncertainty |
|---|---|---|---|---|
| E01 | Corpus | M526: 666 SPR and 9 SPT ZIP entries match catalogue counts. Earlier [bridge inventory](stafu/research/results/early/bridge-inventory-output.md) already records SPT entries and sizes. | FILES.md count agreement, not file-format proof. | Distinguish format variants, actual resource roles and release scope; no percentage of semantic coverage inferred from entry counts. |
| E02 | Outer partitions | M325 curated record/chunk observations; M448: all 5 resource partitions and all 5 record-2 chunk partitions PASS. | Historical length-check changes; no separate field contract. | Table/length interpretation, end conditions, malformed cases, applicability outside this sample. |
| E03 | Direct/reference candidates | M448: all 5 image-event bijections, 5 payload-containment and 5 summary-count checks PASS; 44 direct and 5 reference candidates, 49 total. | External block handling and placeholder work; no separately documented reference relationship. | Names are diagnostic classifications, not validated dereference semantics or proof of universal tag roles. |
| E04 | Marker variants | M448: 4/5 resources have uniform direct marker, one rejects. M449: both 0x0001000D and 0x0002000D occur in one resource; dimensions and disjoint payload-size ranges rejected. | Development history describes two sprite types; no mapping to marker values. | Marker field meaning, scope of type distinctions and unsupported variants. |
| E05 | Payload similarity | M450–M472: same-marker pairs can share long identical byte regions; mixed marker pairs may not; variable-length unmatched gaps and shifts observed. M473–M500 graph research closed. | Earlier failed compression attempts and subsequent reported sprite handling. | No grammar, token boundaries, padding semantics or decode oracle. No further correlation diagnostics. |
| E06 | SPT distinction | SPT present in early inventory and M526 census; no comparable validated SPT structural contract in sources reviewed. | Historical note of unusual SPT cases. | Is it a container variant, resource role or different format? What documented outer metadata distinguishes it? |
| E07 | Palette classification | Prior [palette work](stafu/research/palette-and-rendering.md) includes IMG/RM and static candidates. Earlier [M54 report](stafu/research/results/early/spr-milestone54.md) records candidate IMG handling, not SPR-embedded semantics. | Historical embedded-palette handling. | Is there an externally documented outer metadata discriminator, scope and optionality? Do not infer from palette-sized arrays. |
| E08 | Audio classification | I/O and archive studies: no SPR-specific embedded audio classification established in reviewed record. | Historical embedded-audio handling. | Is there an externally documented outer metadata discriminator and extent rule? No audio extraction or playback. |
| E09 | Other record roles | M325 observed structural tags and candidate image events. Earlier [M31](stafu/research/results/early/spr-milestone31.md) lists substantial payloads under a tag appearing on reference candidates in M325; a tag name alone is insufficient to generalize diagnostic roles across records. | Placeholder block handling and flag stub in historical messages. | Which outer classes are documented versus unknown, and how should unknown classes be reported? |
| E10 | Generic validation | M501–M505: independently authored SYN1 contract, 315,358 matching responses and 15,060 contract cases; [M505](stafu-m505-parser-contract.md) explicitly synthetic-only. | Not applicable. | Generic reader safety is covered; a new format-specific validation requires a distinct independently supported contract. |

M448 arithmetic: 25 structural passes across five sets of five checks, plus 4/5 marker-uniformity passes = 29/30. M449 reports 44 direct observations; M448 reports five references. The 49 observations are not 49 separate independently verified decoded images. The mixed-marker counterexample concerns the tested direct entries, not all SPR/SPT data. The 666/9 census is a count of entries, not a sample of known semantic cases.

## 2. Questions to take to the external documentation inquiry

These questions request shareable metadata descriptions, not implementation bodies or media.

| Question | Why it matters | Required evidence before any new test | Linked IDs |
|---|---|---|---|
| Q1 — container variants | Resolve whether SPR/SPT share an outer metadata contract and identify exceptions. | Documented variant scope and independently attributable outer boundary/length predicates, including known negative cases. | E01, E02, E06 |
| Q2 — record/reference classification | Distinguish observed diagnostic classes from actual field roles. | Shareable, bounded description of record categories, reference relationships at metadata level and unknown-class behavior. | E03, E09 |
| Q3 — marker meaning | Avoid inferring type mapping from similarity, dimensions or length. | Explicitly sourced description of outer type/flag field meanings, including mixed-type cases and qualifications. | E04, E05 |
| Q4 — embedded palettes | Differentiate prior IMG/RM work from potential SPR metadata. | Documented presence/absence discriminator and scope at container-metadata level, with examples described in words or original synthetic examples. | E07 |
| Q5 — embedded audio | Establish classification only, without media data. | Documented outer class and bounded extent rule, plus unsupported variants; no codec or media. | E08 |
| Q6 — provenance and limitations | Prevent source dependence and historical placeholders from being mistaken for verified support. | Source/date/revision, attribution and usage conditions, verification method, explicit known/unknown cases. | E01–E09 |

Priority: Q1–Q3 directly address the longstanding structural uncertainties; Q4–Q5 are potentially distinct classification questions, not claims of novelty across the entire research archive. Q6 applies to every answer.

## 3. M536 gate — no qualifying new test

A new generic metadata test needs a concrete attributable contract, explicit positive/negative cases, a scope independent of already closed work, and original synthetic fixture material. Neither fuzzie's commit messages, afinalunity's feature claims, the aggregate corpus counts, nor M448's limited observations supplies a newly documented field contract. Repeating M448, guessing a new marker layout, inspecting executable paths again, or adding more SYN1 cases would not satisfy this gate.

**M536 is conditional and skipped as an experiment (NOT RUN); no new synthetic or original-resource validation is planned on the current evidence.** This is a decision based on available sources, not a test failure or proof that a format is unknowable. If an appropriate documented requirement becomes available, revisit the gate with explicit tests and outcomes; if not, retain the blocker.

**M537 follow-up:** [Revised inquiry](stafu-m537-revised-spr-spt-inquiry.md) is drafted using Q1–Q6 and source dependence; no external outreach has occurred. Original next-step scope: refine the unsent M533 inquiry using Q1–Q6 and source dependence. Identify the possible maintainer(s) and ask for publicly shareable metadata notes and limitations; obtain operator approval before any outreach. If no useful source emerges, stop repeated SPR investigations and choose another independently specified reusable requirement. FVF endpoint checks, astrogation range checks, launcher maintenance and existing CI coverage are unchanged.

No production code, original assets, scripts, fixtures, test registration, or build configuration changed.
