# STAFU M506 — research consolidation and project readiness review

**Review date:** 2026-12-30. **Baseline:** `feature/stafu-engine` at `90f83abe8b9a140ab14984808709560b21f0c6a9` (M505). This is a repository and evidence-status audit, not a new experiment on original game files. It does not establish a decoder or reproduce original content. The project plan remains historical context; this review supersedes its outdated immediate-task status.

## 1. Release and test baseline

[CI run 52791919065](https://github.com/Eldricos/Reluva2D/actions/runs/52791919065) was inspected, including both completed jobs and their CTest logs. Windows/MSVC full build and tests: **107/107 passed**, including the existing 104 root registrations and all three synthetic tests. Ubuntu isolated synthetic build: **3/3 passed**, not a full Linux engine build. The M505 contract is accepted. The graph-optimization phase (M500) and synthetic foundation phase (M501–M505) are closed. Leak detection is the outstanding sanitizer limitation; it was disabled locally because the environment could not run LeakSanitizer. No new runtime, clean-install, or original-resource test was performed during M506.

## 2. Readiness by subsystem

The statuses below distinguish **implemented plus regression-covered**, **implemented but partially verified**, **research-only**, and **not established**. They are not a percentage of game completion. Test names indicate registered checks, not proof of every use case. Source paths refer to project-owned code at the reviewed commit.

| Area | Current status | Evidence / remaining gap |
|---|---|---|
| Common platform / build | Implemented and regression-covered | CMake, `common`, `newworlds_cat`, Windows full CI, isolated Linux synthetic CI. Full Linux engine build and interactive platform behavior were not verified by this run. |
| Source detection / inventory | Implemented and regression-covered for tested cases | `source_detection.*`, `source_inventory.*`; `stafu_detection`, `stafu_inventory`. Recognition is not a guarantee of a complete playable installation; variants remain unverified. |
| Archive access / resource lookup | Implemented and regression-covered for tested cases | `zip_archive.*`, `resource_manager.*`; `stafu_zip`, `stafu_resources`. Historical archive inventory reports 14,647 entries; matches support file identification, not original installer behavior. |
| Managed import and validation | Implemented, partial verification | `src/tools/stafu_install_extract.cpp`, `stafu_install_validate.cpp`, `stafu_install_stage.cpp`, `stafu_install_from_cd.cpp`; stage-and-promote and failure handling are visible in current source. The reference-release-specific path is not evidence of general installer compatibility. No root CTest registration contains `install` in its name; this is a dedicated regression-coverage gap, not proof that no related behavior is tested indirectly. |
| Launcher and registration | Prototype implemented, partial verification | `src/launcher/launcher.cpp` exposes installation from a source folder with confirmation; `stafu_meta` checks registration. Source-variant handling, interrupted import recovery and interactive acceptance have not been revalidated in M506. Physical disc/ISO import is not established by a CD-folder path. |
| Structured data index and browsing | Implemented, regression-covered for tested index behavior | `computer_database_index.*`, `computer_string_index.*`, `computer_hierarchy_candidate.*`, `computer_navigation_index.*`; index/string/hierarchy/navigation/browser tests. Index/candidate tests are not confirmation of the original application's full behavior. |
| Interactive runtime | Prototype; not a playable-compatibility claim | `src/engines/stafu/stafu.cpp` checks installed source and launches the UI callback; `src/launcher/stafu_runtime_ui.cpp` explicitly labels itself a runtime prototype, has a placeholder screen, and states gameplay, save/load and original presentation are not implemented. `stafu_screen_manager` covers internal orchestration, not game completeness. |
| Image/animation and palette observations | Research-only / partial candidate tools | Existing research pages and candidate tests; format behavior and visual correctness are not established by structural or probe tests. Preserve historical observations without promoting candidates to production. |
| Generic bounded parsing | Accepted synthetic infrastructure | M501–M505, `scripts/stafu-m503-native-reader/`, all three CTests. Validated only for the independently authored SYN1 contract; no external format mapping. |

## 3. Research evidence and decision ledger

| Topic | Retained finding | Rejected or not established | Disposition |
|---|---|---|---|
| Early archives / detection | Historical archive/directory inventory agreed; installed/archive association used uncompressed length and CRC32; project lookup tested | Matching alone does not identify original installer copying behavior, all required files or release-variant compatibility | Preserve evidence; focus future tests on generic data handling, not inferred installer recreation |
| Earlier palette / rendering observations | Static observations and candidate tools exist | Exact display mapping and compositing are not confirmed by index usage or helper observations | Do not elevate candidate output to validated visual behavior |
| M278–M447 structural and executable research | Curated evidence for historical diagnostic families exists | A table candidate, raw caller match, generic I/O helper, logging function or graphical-state candidate is not a confirmed decoder or runtime call path | Preserve archival conclusions; stop repeating static helper searches without a distinct justified question |
| M448–M472 structural statistics | M448: 29 of 30 structural checks passed on five resources; M449 recorded mixed marker observations and overlapping payload-size ranges | Resource-wide marker uniformity, marker determined solely by dimensions, and disjoint payload-size ranges were rejected for that sample; observed alignments are not a proven format grammar or codec boundary | Archive as bounded observations; no decoding or reconstructed content |
| M473–M500 graph studies | M500: 70 reproduced profiles, 5,096 triple-omission trials, exact aggregate consistency checks | Single omission does not imply double; double does not imply triple; edge budget alone does not determine robustness; no tested reduced profile passes every triple. No proof of global infeasibility or codec structure | Closed. Retain M494 as historical reference and M500 as benchmark; no new pruning cycle |
| M501 | Original synthetic contract, exhaustive byte slices, known answers, logical-boundary/padding checks | Synthetic conformance is not external-format validity | Accepted baseline |
| M502 | Independent Python reader comparison: 206,808 reader operations, 44,598 container comparisons | Agreement does not independently validate a shared specification or all inputs | Accepted |
| M503–M504 | Native C++ reader and 315,358 matched protocol responses; CTest integration, 1,024-byte owned input cap | No production streaming/allocation guarantees; no external-format interpretation | Accepted. Keep isolated |
| M505 | 15,060 synthetic parser cases, 13,390 rejections with no partial records, structured errors and bounded inputs/outputs; same prior differential counters | Leak verification unavailable; caller allocations not globally bounded; no game-format correctness | Accepted and closed. No additional SYN1 optimization unless a concrete independent need arises |

## 4. Evidence preservation audit

This review checked repository directory listings, both manifests and index pages at the M505 commit. It did not re-read or re-hash the original historical TXT files. A manifest-preserved hash is not a verification of the original input in this turn.

| Archive scope | Listed source reports | Curated files located | Status |
|---|---:|---:|---|
| Earlier archive through M325 | 207 | 207 | All evidence paths resolve by listing. 83 distinct numbered milestones M243–M325, including all 48 M278–M325, plus 96 unnumbered reports. |
| M326–M447 | 122 | 122 | All 122 distinct milestones present; each manifest entry has a 64-character SHA256. |
| Combined | 329 | 329 | Curated evidence, not full raw TXT backups. Both manifests have SHA256-shaped values for every entry. |

- [Early inventory](stafu/research/results/EARLY-INDEX.md), [early manifest](stafu/research/results/early-archive-manifest.json), [later inventory](stafu/research/results/INDEX.md), [later manifest](stafu/research/results/archive-manifest.json).
- All 53 numbered script filenames M448–M500 were located. M500's aggregate report covers the graph phase; M448–M499 do not have a verified complete milestone-output inventory in the evidence-results index. M472 diagnostic metadata was available locally; no bulk original bytes or full report were added by this review. M501–M505 have dedicated summaries and scripts / native tests; M504 and M505 acceptance is supported by CI logs.
- Existing archive landing pages incorrectly still described the curated material as entirely pending. Correct those status pages without changing historical individual evidence or claiming that complete TXT files were archived. The raw-output retention and complete milestone cross-reference checklist remains open. Do not commit original game assets, executable dumps, or private diagnostic material merely to fill this gap.

## 5. Prioritized implementation-readiness roadmap

These recommendations concern generic project infrastructure and authored synthetic input only. They neither specify nor promise reproduction of the original game's code, content, presentation or behavior. Keep the user-facing status explicitly at prototype level. The following milestone numbering is proposed rather than pre-approved implementation scope.

| Priority | Proposed milestone | Purpose | Measurable acceptance |
|---|---|---|---|
| P0 | M507 — Managed import safety and regression coverage | Audit and exercise generic directory-copy/staging/validation behavior using only new temporary fixture files. Separate filesystem mechanics from any release-specific recipe. | Add at least one dedicated CTest registration. Cover successful copy/validation, disjoint source/destination, existing destination preservation, missing/unreadable input, failed validation/promotion, path/link rejection, and explicit recovery/retry behavior; compare source before/after and verify no unexpected destination is published. Portable fault injection where OS permissions differ. All existing 107 Windows tests and three isolated synthetic tests remain passing plus new checks. |
| P1 | M508 — Resource access failure handling | Use authored test archives and temporary folders to verify generic lookup policy, missing/corrupt input, and capacity limits without relying on original resources. | Explicit expected lookup results, error categories, and bounded read sizes; CI checks preserve existing ZIP/resource/common tests and do not require game assets. Avoid redundant tests already registered; inspect current tests before adding cases. |
| P1 | M509 — Prototype readiness and build/diagnostic UX | Provide truthful capabilities, actionable errors and a reproducible setup/diagnostic workflow using generic paths and test data. | Document verified versus unsupported functionality and platform scope; no false success for missing data; at least one reproducible generic smoke workflow and manual verification checklist; retain complete Windows CTest coverage. |
| P2 | M510 — Evidence maintenance checkpoint | Verify milestone-to-script-to-curated-report coverage, without importing raw game data. | Generate a sanitized status inventory, explicit missing-output entries, and validate paths/hashes for the source reports actually available; classify missing originals as unavailable rather than fabricate hashes. Combine documentation updates with a meaningful change to avoid unnecessary CI runs. |
| Gate | Future parser or other work | Decide whether any independent format or application use case actually needs the synthetic infrastructure. | A written contract, owned/original fixtures and measurable expected results or a distinct non-reconstructive research question must exist before implementation starts. No speculative codec mapping or repeating M448–M500 simply because a new milestone number is available. |

## 6. Stop / go rules

- GO: independently specified, reusable generic file handling, safe staging, integrity checks, diagnostics and original synthetic test infrastructure. Prefer testing gaps that affect users and existing project quality.
- HOLD: full raw historical archive recovery, source-variant coverage, full Linux engine support, and unverified original-format behavior. Evidence and permitted scope must be established before expanding any claim. Do not assign completion percentages to unavailable evidence.
- STOP: repeated graph selection and synthetic corpus refinement without a distinct measurable need; interpreting static matches or synthetic test success as proof of a decoder; promoting prototype screens to a playable status. Do not recreate the original game's content or specific gameplay.
- Each future milestone should name its source/fixture provenance, acceptance checks and stop condition; preserve all existing tests and report any untested platform limits. Consolidate commits where practical.

## 7. Review completion

M506 is a documentation-only readiness review. It reconciles archive metadata, records M505 cross-platform acceptance, and proposes M507 as the next concrete step. It does not modify runtime code, build configuration, or research scripts. No new local build or test run was necessary to inspect the baseline; the cited CI results apply to the reviewed M505 commit, not a subsequent documentation commit.
