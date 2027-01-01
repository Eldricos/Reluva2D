# STAFU M532 — ASTROMAP range counterexample classified

**Review date:** 2027-01-01 (Toronto). **Branch:** `feature/stafu-engine`.
**Baseline:** `ca2a424c8d933384083b0b539615da01da38c5a7` (M531).

[M530 CI](https://github.com/Eldricos/Reluva2D/actions/runs/53022355706)
and [M531 CI](https://github.com/Eldricos/Reluva2D/actions/runs/53090119296)
both report success. M531's 75/75 local authored fixture tests are
recorded in [M531](stafu-m531-astromap-range-classification.md);
this review does not claim a new build or independently reread CI logs.

## 1. Operator evidence

The supplied `m531-astromap-range.txt` is 1,112 bytes, UTF-16LE with BOM,
SHA-256 `b035366d0a66f5cca806e7a30947efc6e2da3652174896ce8bf647834a44b755`.
The [normalized UTF-8 aggregate report](stafu/research/results/m531-astromap-range.txt) is
553 bytes with LF endings, SHA-256
`3452c565d0675fa3ee68466d9d345a759665d7af66ec7c8d7f37fe1559f295ca`.
Only aggregate counters and provenance are preserved, not original
database content, individual offset values, or world data.

The original ZIP/member was not available here. The reported central
SHA-256 `ab9110bdcf5ad9d6e4c77f9f46f5f061bce094583ba44a01a87f00d181e18a3d`
and member length 256,512 agree with the archived
[M529 report](stafu/research/results/m529-astro-metadata.txt).
This confirms consistency of reported metadata identity and size,
not independent verification of full source/member bytes.

## 2. Frozen classification results

| M531 bucket | Count |
|---|---:|
| Within offset table | 0 |
| Between table end and proposed data start | 29 |
| Within proposed range | 483 |
| Beyond physical upper bound | 0 |
| Total | 512 |

The four buckets sum to 512; 483 satisfy the M529 combined predicate,
and the other 29 account for every M529 rejection. The source declares
2,048 metadata bytes examined, `checks=PASS`, historical comparison
MATCH, readOnly=1 and decoderConfirmed=0. Report arithmetic and
comparison against the archived M529 aggregate were independently
recomputed and agree.

The results distinguish the causes: **all 29 rejected values lie
before the published lower-bound hypothesis but after the table**.
None fails the physical upper bound for the proposed 36-byte span.
Consequently, under the table-as-offset hypothesis, the proposed
0x4000 lower bound is not universal for the tested 512 values; all 512 values are physically span-contained
under the tested interpretation. This does not establish that these
values actually point to records, the correct data start, actual
record spans, non-overlap, complete database grammar or gameplay
semantics. Do not infer corruption from the original rejected count.

## 3. Disposition

M529's eight ASTRO.DB passes and ASTROMAP.DB counterexamples remain
recorded in [M530](stafu-m530-astro-results-and-counterexample.md).
M531's classification explains the precise range-rejection cause,
not the full ASTROMAP format. The original disjoint-header predicate
remains unavailable in its historical calculation. No replacement
boundary is guessed or promoted to production.

**Close the bounded M529–M532 question.** No more repeated range
probes, speculative record layouts or extraction. The FVF census
and endpoint questions were similarly closed at M528. Maintain
all regression and infrastructure coverage. No engine code,
CI configuration or test registration is changed in M532.

## 4. Next priority — M533: address the SPR evidence blocker

The archive census confirmed 666 SPR and 9 SPT entries, but
neither the census nor the database/FVF findings establish SPR
payload semantics. The principal graphics-format problem is still
blocked. M524 located the independent
[afinalunity documentation](https://github.com/discully/afinalunity/blob/0fe7535bc1446608d6295fb5ad87d4c5dc0e1748/FILES.md)
and an author claim of sprite handling, but not a separately
verified SPR format specification. Repeating correlation studies
or new launcher features will not resolve that gap.

M533 should prepare a concise, reviewable documentation inquiry
for the external project author or another appropriate independent
source: request separately attributable, shareable descriptions of
outer SPR metadata, record/reference relationships, field meaning
and known unsupported variants, with scope and evidence qualifiers.
Maintain clean-room provenance; no third-party implementation
inspection, original asset copying, or recreation of specific
game content. Do not send the inquiry automatically; user review
and approval come first. A source need not exist or respond.

If no independently supportable new specification or documented
structural question is obtained, record the blocker explicitly and
select a different reusable, independently specified requirement
rather than invent another SPR diagnostic. The M523 evidence gate
and launcher maintenance policy remain active. This is a proposed
next step, not confirmation of original sprite decoding or playable
compatibility.
