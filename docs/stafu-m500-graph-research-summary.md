# STAFU M500 — graph robustness benchmark and research consolidation

**Scope:** read-only aggregate graph analysis of existing M472 diagnostic metadata; not a format specification, decoder, or reconstruction of game content. This closes the graph-selection optimization phase. No original resource bytes or executable code are included.

## Evidence and progression

| Milestone | Observation |
|---|---|
| M448–449 | 29 of 30 structural checks passed; mixed direct markers invalidate resource-wide marker uniformity, and dimensions and payload length alone do not determine the marker. |
| M486 | Full refined graph: 118,022 direct edges and 178,452 closure relationships, across five nonempty marker/resource groups. Baseline is a graph from the available diagnostic metadata, not ground truth. |
| M487–488 | Single-omission checks initially passed 36/43 and 40/43 at the 90% and 95% thresholds. More conservative selections restored 43/43 at both targets (111,309 and 114,724 edges). |
| M489–492 | Greedy removal and local exchanges reduced edge counts while preserving single-omission constraints; M492 retained 73,520 / 85,281 edges. These are observed local solutions, not global minima. |
| M493–494 | The single-robust selection passed only 121/164 and 122/164 double omissions. Targeted repair increased edge counts to 86,188 / 96,937 and passed 164/164 double and 43/43 single omissions at their respective thresholds. |
| M495 | Repaired selections passed only 297/364 and 336/364 triple omissions; worst coverage was 36.7249% / 63.3321%. Lower-order robustness does not imply higher-order robustness. |
| M496–497 | Relative component/separator classification identified concentrated losses under a recurring triple omission. Counts refer to graph components and overlapping omission trials, not independent observations. |
| M498 | 60 exact-edge-budget controls failed to satisfy all lower-order constraints. Edge budget alone is insufficient to explain topology; these controls are not coverage-matched. |
| M499 | 60 alternative profiles, 70 total with the reference selection, were matched on lower-order thresholds. Minimum-edge per-group choices retained 82,898 / 94,209 edges. Some alternatives also reduced the focal triple loss, showing that concentration was not inevitable under those lower-order constraints. |

## M500 protocol

Seven fixed policies (M494 plus four deletion and two repair orders) are evaluated per active group at 90% and 95%. The full graph is the denominator separately for each omitted frame triple. Coverage is the number of surviving closure relationships divided by the full reference count for the same omission. The singleton group with no baseline relationships is excluded, not counted as passing. A target passes only when its exact rational coverage meets or exceeds the target; displayed percentages are rounded. The test checks complete, single and double constraints before evaluating triple omissions. All full-reference triple counts and selected adaptive complete/worst/first cases are independently traversed; remaining adaptive counts use the topology aggregation. The optional M499 output crosschecks each reproduced profile. Strategies were fixed before evaluating all triples; the three per-group picks are post-hoc comparisons, not validation on independent inputs.

The Pareto comparisons minimize the complete-graph edge count while maximizing both triple pass count and worst triple coverage. They are restricted to the seven tested policies, not claims about the full search space. Aggregate trials are overlapping omission sets; pass counts are descriptive, not statistical confidence estimates. Mean coverage weights each omission equally; weighted coverage weights by its full-reference relationship count.

## Completed M500 results

| Strategy | Target | Edges | Triple passes / trials | Worst triple | Mean triple | Weighted triple |
|---|---:|---:|---:|---:|---:|---:|
| M494 | 90% | 86,188 | 297/364 | 36.7249% | 93.9205% | 93.9118% |
| M494 | 95% | 96,937 | 336/364 | 63.3321% | 97.8535% | 97.9116% |
| prunemaxEdges | 90% | 88,687 | 270/364 | 75.6918% | 94.0450% | 93.2968% |
| prunemaxEdges | 95% | 100,845 | 316/364 | 61.1229% | 97.3999% | 97.2787% |
| pruneminLoss | 90% | 87,523 | 342/364 | 38.2922% | 95.6191% | 94.9021% |
| pruneminLoss | 95% | 96,142 | 338/364 | 72.4047% | 98.1115% | 97.9921% |
| pruneminWorstLoss | 90% | 84,370 | 322/364 | 37.8786% | 94.8122% | 93.5780% |
| pruneminWorstLoss | 95% | 95,985 | 338/364 | 82.5934% | 97.9961% | 97.8252% |
| pruneefficiency | 90% | 85,181 | 335/364 | 29.0398% | 94.8905% | 94.0657% |
| pruneefficiency | 95% | 94,898 | 339/364 | 72.4047% | 97.9380% | 97.7055% |
| repairmaxGain | 90% | 85,711 | 301/364 | 28.5085% | 94.3017% | 93.9950% |
| repairmaxGain | 95% | 96,443 | 324/364 | 63.3207% | 97.6242% | 97.8128% |
| repairminCost | 90% | 90,451 | 305/364 | 45.0742% | 94.3740% | 94.3133% |
| repairminCost | 95% | 102,258 | 326/364 | 62.9767% | 97.8687% | 98.0807% |
| bestEdges | 90% | 82,898 | 295/364 | 37.8786% | 93.2394% | 92.7979% |
| bestEdges | 95% | 94,209 | 330/364 | 61.1229% | 97.4341% | 97.4258% |
| bestWorst | 90% | 86,133 | 287/364 | 79.9893% | 93.8989% | 93.2211% |
| bestWorst | 95% | 101,985 | 315/364 | 88.5367% | 97.8013% | 97.5112% |
| bestPass | 90% | 87,725 | 345/364 | 38.2922% | 95.6236% | 94.9145% |
| bestPass | 95% | 102,161 | 346/364 | 72.4047% | 98.2247% | 98.2481% |

### All-triple feasibility within the tested policies

| Group | 90% feasible policies / 7 | 95% feasible policies / 7 |
|---|---:|---:|
| BRDGDATA.SPR / 0x0002000D | 0/7 | 0/7 |
| BRDGPICA.SPR / 0x0001000D | 0/7 | 0/7 |
| BRDGRIKR.SPR / 0x0001000D | 0/7 | 0/7 |
| BRDGTROI.SPR / 0x0001000D | 0/7 | 0/7 |
| BRDGWORF.SPR / 0x0002000D | 0/7 | 0/7 |

### Verification

```text
M500_SUMMARY checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0 activeGroups=5 certificateTrials=201 groups=6 independentAdaptiveChecks=210 independentFullChecks=364 m499ProfileChecks=70 profiles=70 tripleTrials=5096
```

The aggregate M494 results reproduce the M495 triple benchmark; the minimum-edge selections reproduce M499 edge totals. Each aggregate edge total, pass total and worst-case value was separately checked against its constituent profiles/picks. No original resource bytes were tested.

## Conclusions and disposition

- Minimum-edge picks save 3,290 / 2,728 edges versus M494 but reduce the number of passing triples to 295 / 330. More aggressive savings do not reliably improve omission robustness.
- Worst-coverage picks improve the aggregate floor to 79.9893% / 88.5367%, at 86,133 / 101,985 edges, but pass fewer triples than M494. In particular, the 90% pick uses 55 fewer edges than M494 while materially improving its floor, yet it passes ten fewer triples.
- Maximum-pass picks reach 345/364 and 346/364 while leaving worst-case coverage below the respective thresholds. These are complementary objectives rather than interchangeable measures.
- No tested reduced profile passes every triple in any of the ten group/threshold combinations. This is a result about the tested policies, not a proof of infeasibility for all possible reduced graphs. The full reference yields 100% relative coverage by construction.
- The fixed reference, coordinate traversals and reported graph metrics give internally checked observations, not independent source validation. Greedy searches, exact-budget comparisons, and the observed nondominated sets do not establish global optimality. A high relative coverage score or absence of a relative separator does not establish an underlying format, token boundary, or decoder.

**Phase status: closed (graph optimization).** Preserve M494 as the historical double-robust reference and M500 as the comparative benchmark. Do not promote any reduced profile to a triple-robust production contract; the empirical constraints do not support that. Further unbounded graph pruning is not a priority. A distinct future experiment could evaluate generic format-reading, bounds-checking and failure handling against original synthetic fixtures, independent of protected game resources. No claim of decoding, reconstruction, visual validation, or runtime compatibility is made here.

## Reproduction

From the repository checkout, with the existing private diagnostic reports available locally:

```sh
python scripts/stafu-m500-robustness-benchmark.py --selftest
python scripts/stafu-m500-robustness-benchmark.py /path/to/m472-bitstream-partition.txt --m499-report /path/to/m499-progress.txt
```

The benchmark is a research script, not a production-engine change. No engine build or CTest suite was run for this documentation/diagnostic-only milestone.
