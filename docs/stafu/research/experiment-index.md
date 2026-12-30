# STAFU experiment index

This index records milestone coverage and **does not claim all historical TXT outputs are in GitHub**. M506 verified the curated archive manifests and file listings: [207 earlier reports](results/EARLY-INDEX.md) and [122 M326–M447 reports](results/INDEX.md) are present as curated evidence, not raw TXT backups. The [M510 coverage index](results/MILESTONE-COVERAGE.md) now lists explicit repository paths, available report-copy hashes and unavailable outputs for M243–M509.

| Milestones | Investigation | Key retained conclusion | Output archive status |
|---|---|---|---|
| Initial archive/inventory tests | ZIP, sidecar, installed/CD resources | 14,647 entries; matching central directories; resource loader verified | See early inventory; exact raw output not verified |
| RM_M183–M197 | Palette, dispatcher, Huffman helper | Static helper/call/fixup evidence, no proven SPR decoder | See early inventory; exact raw output not verified |
| M278–M325 | SPR record2 alignments/boundaries | Competing record hypotheses; no final decoder | Curated early archive; raw TXT not archived |
| M327–M348 | Resource-object reads/seeks | Resource infrastructure candidates | Curated M326–M447 archive; raw TXT not archived |
| M349–M384 | LE fixups | LE relocation/fixup structure examined | Curated M326–M447 archive; raw TXT not archived |
| M385–M419 | DOS4GW loader | Loader structure examined | Curated M326–M447 archive; raw TXT not archived |
| M420–M427 | SPR strings, object2 table, reference | Table candidate; logging function not decoder | Curated M326–M447 archive; raw TXT not archived |
| M428–M439 | Caller ranking, lifecycle, stream I/O | Generic object and file helpers | Curated M326–M447 archive; raw TXT not archived |
| M440 | DOS read caller provenance | 23 raw caller candidates | Curated M326–M447 archive; raw TXT not archived |
| M441 | Stream read consumers | 0x7E684 stream read paths | Curated M326–M447 archive; raw TXT not archived |
| M442 | Buffered reader consumers | 0x89924 generic buffered transfer | Curated M326–M447 archive; raw TXT not archived |
| M443 | Stream transfer provenance | Three direct 0x89924 callers | Curated M326–M447 archive; raw TXT not archived |
| M444 | Buffered control semantics | 0x89801, 0x89D94 and state getters | Curated M326–M447 archive; raw TXT not archived |
| M445 | Buffered byte consumers | No verified bit decoder; 0x89BF6 indexed getter | Curated M326–M447 archive; raw TXT not archived |
| M446 | Buffered transfer caller semantics | 0x7BF23, 0x7BFF5, 0x7C016 confirmed | Curated M326–M447 archive; raw TXT not archived |
| M447 | Buffered control helper classification | 0x8C536 graphical-state candidate; +0x44 and +0x38 getters | Curated M326–M447 archive; raw TXT not archived |

## Later milestones (M448–M510)

| Milestones | Scope | Retained outcome / evidence |
|---|---|---|
| M448–M472 | Structural statistics and alignment observations | Marker-uniformity/dimensions/size hypotheses rejected for the tested sample; no format grammar or decoder established. Scripts located; M510 distinguishes hashed copies, inline chat and attachment metadata. |
| M473–M500 | Graph robustness studies | [M500 comparative summary](../../stafu-m500-graph-research-summary.md); 70 profiles, 5,096 triple trials; graph optimization closed. Scripts located, raw reports not claimed archived. |
| M501–M503 | Synthetic parser/reader validation | [M501](../../stafu-m501-synthetic-format-validation.md), [M502](../../stafu-m502-synthetic-reader-differential.md), [M503](../../stafu-m503-native-reader-validation.md); accepted as original synthetic tests only. |
| M504–M505 | CTest integration and parser safety | [M504](../../stafu-m504-ctest-integration.md), [M505](../../stafu-m505-parser-contract.md); M505 CI Windows 107/107, Linux isolated 3/3; synthetic phase closed. |
| M506 | Readiness review | [Evidence audit and proposed priorities](../../stafu-m506-readiness-review.md). No new original-resource experiment. |
| M507–M509 | Generic filesystem, ZIP/resource failures, prototype diagnostics | [M507](../../stafu-m507-managed-import-safety.md), [M508](../../stafu-m508-resource-access-failures.md), [M509](../../stafu-m509-prototype-readiness.md); automated CI accepted (109 Windows, 3 + 1 isolated Linux at M509); manual launcher checks pending. |
| M510 | Evidence maintenance | [Audit](../../stafu-m510-evidence-maintenance.md), [coverage](results/MILESTONE-COVERAGE.md), [available-copy hashes](results/m510-available-output-hashes.json). No new format hypothesis or experiment. |

## Exact M440–M447 scripts and outputs

| Milestone | Script in repository | User-run TXT filename |
|---|---|---|
| M440 | `scripts/stafu-m440-dos-read-caller-provenance.py` | `m440-dos-read-caller-provenance.txt` |
| M441 | `scripts/stafu-m441-stream-read-consumers.py` | `m441-stream-read-consumers.txt` |
| M442 | `scripts/stafu-m442-buffered-reader-consumers.py` | `m442-buffered-reader-consumers.txt` |
| M443 | `scripts/stafu-m443-stream-transfer-provenance.py` | `m443-stream-transfer-provenance.txt` |
| M444 | `scripts/stafu-m444-buffered-control-semantics.py` | `m444-buffered-control-semantics.txt` |
| M445 | `scripts/stafu-m445-buffered-byte-consumers.py` | `m445-buffered-byte-consumers.txt` |
| M446 | `scripts/stafu-m446-buffered-transfer-caller-semantics.py` | `m446-buffered-transfer-caller-semantics.txt` |
| M447 | `scripts/stafu-m447-buffered-control-helper-classification.py` | `m447-buffered-control-helper-classification.txt` |

## Preservation checklist
- [x] Research page structure and curated findings
- [x] Explicit uncertainty/confidence policy
- [x] Recent script/output mapping
- [x] Curated evidence paths and both manifests verified in M506 (329 reports, not raw backups)
- [ ] Full permitted sanitized TXT preservation, where available and appropriate
- [x] M243–M447 numbered coverage and evidence paths checked (plus earlier unnumbered reports)
- [x] M448–M509 milestone-by-milestone status mapping, explicitly listing unavailable outputs
- [x] Automated repository-path and available output-copy hash audit (M510)
- [ ] Verify original input identities and original raw reports where available; copy hashes are not original-source validation
