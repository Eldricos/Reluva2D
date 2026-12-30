# STAFU M510 — evidence maintenance and research consolidation

## Baseline

Reviewed `feature/stafu-engine` at `5cfb60329b77eaed1457cbdcdeb782c74b5cb62a` (M509). [CI run 52808916954](https://github.com/Eldricos/Reluva2D/actions/runs/52808916954) passed **109/109 Windows CTests**, including the detection smoke test, and **3/3 + 1/1 isolated Linux CTests**. Manual graphical launcher verification remains outstanding. M510 is a metadata and preservation audit: no original game resources, raw executable dumps, raw diagnostic contents, or new decoding/format implementation are added.

## Verified inventory

| Evidence type | Count | Verification |
|---|---:|---|
| Milestones M243–M509 | 267 | Explicit row for each, including unavailable evidence. |
| Early curated reports | 207 | All manifest paths and index links present; covers 83 numbered milestones plus unnumbered reports. |
| M326–M447 curated reports | 122 | All manifest paths and index links present. |
| Combined curated entries | 329 | Valid SHA256-shaped original-source metadata for every entry; original TXT bytes not rehashed. |
| Early curated ZIP members | 209 | Archive SHA256 and member CRCs checked; every member matched the reviewed Git blob hash exactly (207 evidence files, index, manifest). |
| Available diagnostic copies | 24 | SHA256 and byte size computed from exact available local files; verified by independent audit invocation. |
| Explicit numbered script paths M327–M503 | 177 milestones | Every number in this range has at least one script path; M326 has curated evidence but no matching numbered script path. |
| Numbered scripts before M243 | 24 distinct milestones | Listed separately; scope before M243 not established. |

The current source archive named in the early manifest, `ResearchArchive.zip`, was not accessible for raw-source verification. The accessible early ZIP is **curated**, not that source archive. The later archive reference could not be resolved to bytes (file ID mismatch). Its repository manifest and paths were checked, not its archive contents. No raw source hash was invented or copied as a newly verified result.

### M448+ output status

- M452–M453, M455–M460, M462–M468: 15 pasted text files identified by their actual report markers and hashed; those hashes identify the available pasted copies, not a presumed earlier encoding.
- M448–M451, M454, M461: inline conversation evidence; no source-file hash claimed.
- M469–M471: named attachment metadata only, bytes not materialized for this audit.
- M472: uploaded report available and hashed.
- M473–M498: individual outputs unavailable to this audit; scripts are located and M500 provides aggregate graph-phase context, not complete raw reports.
- M499–M505: available local report copies hashed. The M499 file is named a progress report. M504/M505 local differential reruns retain M503 protocol markers; they are not relabelled as independent protocol outputs.
- M506: documentation review, no new diagnostic experiment. M507: local summary hashed; later CI acceptance documented. M508/M509: committed summaries and accepted CI; no separate diagnostic TXT copy verified.

See [milestone coverage](stafu/research/results/MILESTONE-COVERAGE.md) and [available-copy hashes](stafu/research/results/m510-available-output-hashes.json). No historical evidence file or original-source manifest is rewritten.

## Consolidated evidence ledger

| Investigation | Retained conclusion | Rejected / not established |
|---|---|---|
| Archive and resource identification | Historical inventory agreement and size/CRC associations; generic resource reads regression-covered. | Does not establish general installer or gameplay compatibility. |
| Structural image observations (M448–M472) | Structural partitions and selected alignment observations on the tested sample. | Uniform direct marker, marker determined solely by dimensions, disjoint marker payload-size ranges; no proven codec grammar or decoder. |
| Earlier static executable and I/O research | Curated static observations and candidate infrastructure. | A raw caller match, generic I/O helper, table candidate or static branch is not a confirmed runtime decoder path. |
| Graph robustness (M473–M500) | M500: 70 reproduced profiles and 5,096 triple-omission trials, as recorded in the aggregate report. | Lower-order robustness does not imply higher-order robustness; no tested reduced profile satisfied every triple; no global optimality or format semantics established. Closed. |
| Synthetic parsers (M501–M505) | Independently specified synthetic contract and accepted regression infrastructure. | Agreement within the synthetic contract does not validate an external format. Closed unless a distinct owned use case arises. |
| Generic quality improvements (M507–M509) | Managed directory import, resource failures and source diagnostic coverage accepted by hosted CI. | No actual reference-release install, full Linux build or interactive acceptance established by the current test results. |

**Stop condition:** do not rerun historical diagnostics to fill a missing-output cell. Missing raw evidence is an archival issue, not a reason to repeat unchanged experiments. Any new milestone should identify a distinct independently specified testable question, provenance and acceptance criteria before work begins. Keep prototype status explicit.

## Reproducible audit

In a normal repository checkout containing the reviewed baseline commit and the M510 changes:

```sh
python scripts/stafu-m510-evidence-audit.py --check
```

It checks the committed manifests, index links, recorded copy metadata and generated coverage against the pinned Git tree. This does not rehash unavailable raw copies. Optional `--input` arguments supply every listed available copy (file or directory, repeatable) to rehash them; `--curated-zip` verifies the early curated archive against the pinned tree. The offline `--tree-json` option was used locally with the complete GitHub tree listing, rather than a local checkout. It does not retrieve files or execute historical research scripts.

Local results (including all available copies and the curated ZIP):

```text
M510_SUMMARY milestones=267 curatedPaths=329 numberedCurated=205 listedReportCopies=24 verifiedReportCopies=24 verifiedCuratedMembers=209 checks=PASS
M510_NEGATIVE missingPath=PASS mismatchedBlob=PASS
```

The negative checks deliberately removed one evidence path and changed one curated blob hash in temporary tree metadata; both were rejected. Local repository equipment does not include CMake/MSVC; no production source or CTest registration changed. The audit does not claim verification of original-source bytes, inaccessible attachments or the substantive correctness of every historical observation.

## Next gate

M510 completes the bounded evidence-maintenance checkpoint. M506's roadmap is exhausted through M510; do not invent M511 as another historical research sweep. Prioritize the remaining M509 manual launcher checks, then select a distinct generic project infrastructure or independently authored application requirement with measurable acceptance. Unavailable historical outputs may be supplied later and their exact bytes verified without revising prior observations.


## Acceptance follow-up (M511)

[CI run 52831676159](https://github.com/Eldricos/Reluva2D/actions/runs/52831676159) for `8af9af6bcb210600f0e8d4eae4fb3de263a90e2d` completed successfully: Windows 109/109, isolated Linux synthetic reader 3/3 and managed import 1/1. The operator also confirmed M509 launcher behavior. M510 and the M506–M510 phase are accepted. The unavailable original-output/archive items remain unavailable, not resolved by CI. The next [M511 development roadmap](stafu-m511-development-roadmap.md) supersedes the historical next gate above.
