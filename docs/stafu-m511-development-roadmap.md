# STAFU M511 — development roadmap and phase closeout

**Review date:** 2026-12-30. **Reviewed branch:** `feature/stafu-engine`, `8af9af6bcb210600f0e8d4eae4fb3de263a90e2d` (M510). This checkpoint reviews current repository-owned code, tests and accepted results, then orders concrete independently testable work. It is not a gameplay-completion estimate or a commitment to recreate the original game, its content or specific mechanics.

**Follow-up:** [M517](stafu-m517-development-phase-closeout.md) records the actual M512–M516 automated acceptance, remaining operator checks and proposed next phase. The plan below is retained as the historical M511 baseline.

## 1. Accepted baseline

| Milestone | Disposition | Evidence |
|---|---|---|
| M506 | Accepted readiness review | [M506](stafu-m506-readiness-review.md) |
| M507 | Accepted managed import safety | [M507](stafu-m507-managed-import-safety.md); [successful follow-up CI](https://github.com/Eldricos/Reluva2D/actions/runs/52799233142): Windows 108/108, isolated Linux 3 + 1. |
| M508 | Accepted ZIP and resource failures | [M508](stafu-m508-resource-access-failures.md); [CI](https://github.com/Eldricos/Reluva2D/actions/runs/52806843162): Windows 108/108, isolated Linux 3 + 1. |
| M509 | Accepted prototype diagnostics and launcher | [M509](stafu-m509-prototype-readiness.md); [CI](https://github.com/Eldricos/Reluva2D/actions/runs/52808916954): Windows 109/109, including detection smoke, isolated Linux 3 + 1. Operator confirms launcher works as described. |
| M510 | Accepted evidence maintenance | [M510](stafu-m510-evidence-maintenance.md); [CI](https://github.com/Eldricos/Reluva2D/actions/runs/52831676159): Windows 109/109, isolated Linux 3 + 1. |

The M506–M510 readiness phase is closed. The current CI baseline is **109 Windows tests and four isolated Linux tests**, not a full Linux engine build. Inspection of M510 CI job logs confirmed all three jobs passed. M509 manual acceptance is the operator's overall confirmation, not a recorded individual checklist transcript. No new executable or actual source installation was performed for M511.

Preserve the M510 coverage index (267 milestones, 329 curated paths, 24 available report-copy hashes) as a historical snapshot. Missing source bytes remain unresolved archival items; they are not a development blocker for generic infrastructure.

## 2. Current technical gap assessment

Findings are from project source at the reviewed commit, not a newly reproduced runtime failure. Prior regression coverage is retained.

| Area | Observed repository behavior | Remaining risk / priority |
|---|---|---|
| Configuration | [Config::save](../src/common/config.cpp) opens the live INI with truncation and checks stream state before destruction; load treats any open failure as an empty successful configuration. [Common tests](../tests/test_common.cpp) cover ordinary round-trip only. | **P0:** existing registrations/settings may be lost on a failed save or unreadable load; close/flush and failure paths are not established. |
| Launcher persistence | [Launcher](../src/launcher/launcher.cpp) reports save errors for Add Game and Set CD Folder after M509, but Remove and last-target save do not check the result. [Main](../src/main.cpp) discards configuration-load errors. | **P0:** make persistence state and failure reporting consistent without undoing M509 UX. |
| Resource resolution | [ResourceManager](../src/engines/stafu/resource_manager.cpp) uses a case-insensitive scan which returns first matching loose filename; ZIP already rejects case-folded duplicates. Loose lookup is repeated between locate and read. Traversal failures can look like missing entries. | **P1:** ambiguity, provenance and access errors should not silently select another file or fall through to an archive. Requires a precise flat-name policy, not new format research. |
| Startup source policy | Engine [startup](../src/engines/stafu/stafu.cpp) and launcher [browser entry](../src/launcher/launcher.cpp) separately resolve explicit CD vs managed child and initialize resources; recognition and required reads differ. | **P1:** extract common resolution/preflight plumbing while keeping intentionally different requirements explicit. Do not change the content presented or required format interpretation. |
| Launcher/direct host lifecycle | [Main](../src/main.cpp) builds direct targets separately from launcher and loops on an unknown engine; with a direct target the loop can repeat indefinitely because the target does not change. | **P1:** test bounded launch dispatch, failure return, teardown and correct status reporting using fake targets/engines, not game data. |
| Build/test boundaries | [CMake](../CMakeLists.txt) configures SDL/ImGui before common/engine targets; independent reader and import subprojects exist. [System](../src/common/system.h) is backend-neutral. | **P1:** establish a small dependency-free common/host-test lane rather than asserting full Linux runtime support or duplicating entire build matrices. |
| Interactive content | Existing launcher and runtime are prototypes; historical image/format candidates have bounded structural evidence only. | **HOLD:** no approved independent original-content contract requiring a new decoder or game-specific feature. Do not promote candidates to runtime solely to advance the milestone sequence. |

## 3. Proposed next development phase (M512–M516)

Sequence is deliberate: persistence before host integration, independent test lane before broader resource/launch contracts. These are proposed milestones, not a frozen schedule; each starts with a baseline check and stops at its acceptance gate. If evidence contradicts a design, update the contract before implementing.

| Milestone | Goal / implementation boundary | Measurable acceptance |
|---|---|---|
| **M512 — Configuration persistence and error contract (P0, next)** | Extend existing shared Config, preserving INI syntax and ordinary settings, with non-destructive checked writes, explicit read-error handling and consistent launcher/CLI caller messages. | Existing valid configuration round-trips; missing and inaccessible/unreadable input distinguished; failed write/flush/close/publication preserves original bytes; success replaces only intended file; temporary collisions and invalid configuration paths handled without clobber; no claimed persistence on failure. Use deterministic fault injection on owned fixtures. Document same-filesystem/ownership assumptions and unsupported durability guarantees. All prior tests pass; add targeted CTest or extend common tests. |
| **M513 — Isolated common-library regression build (P1)** | Add a build entry point for shared common tests without SDL, ImGui, game data or external downloads; reuse actual sources and registrations rather than fork the implementation. | Clean isolated configure/build/test on Windows and Linux, including M512 regression cases; default full Windows build/test unchanged; no dependency fetch for isolated mode. Retain M507 and synthetic reader coverage. Review CI cost before adding a separate job; consolidate lightweight checks where practical. |
| **M514 — Deterministic flat resource lookup (P1)** | Define reusable flat-file resolution policy and typed lookup outcomes for found, absent, ambiguous, invalid, inaccessible/unsupported. Adopt it in existing archive/loose resource access at the appropriate boundary. Preserve installed/main/secondary precedence for unambiguous valid matches. | New temporary fixtures for case collision (platform capability explicit), missing versus probe failure, selected-file removal, links/reparse policy, no silent fallback on ambiguity or failed selected read, no stale outputs, stable selected provenance, exact and one-less limits. M508 tests unchanged in intent; no reconstruction of asset formats. |
| **M515 — Shared source-session preflight (P1)** | Unify duplicate explicit-source/managed-child selection and resource initialization into a headless, independently testable adapter. Separate candidate recognition, archive access and caller-owned required-resource checks. Preserve different existing prototype entry requirements; do not rewrite game-specific parsers. | Synthetic directory/ZIP combinations verify explicit source precedence, managed-child detection, absent optional source, invalid supplied source, corrupt archive, missing/empty required file, transactional failure and clean retry. Errors identify stage and source. No graphical backend or original resources required for tests. |
| **M516 — Host dispatch and lifecycle contract (P1)** | Exercise launcher/direct-launch routing and error/return paths independently from presentation using existing Engine, MetaEngine and System interfaces or narrowly scoped test doubles. Fix unknown-engine direct-loop behavior. | In a fake host, successful launch creates/runs/destroys exactly once, unknown engine and invalid target exit with nonzero status in direct mode (bounded, no retry loop), launcher-mode error returns to the launcher without false success, explicit quit terminates, repeated launches leave no retained session. Preserve Testbed/New Worlds and prototype launch UX; no recreation of a particular game's screens or mechanics. |

The milestone acceptance counts should be published after inspection of actual test registrations rather than invented now. Avoid splitting each small change into multiple CI-triggering commits. M512 is the recommended next task, subject to operator confirmation; M513–M516 depend on results of earlier steps.

## 4. Test and provenance requirements

- Every milestone records the branch baseline, changed contracts, original fixture/test-double provenance and exact executed checks.
- All existing Windows CTests and both isolated Linux suites remain in force; don't waive failures by disabling or weakening tests. Add tests when they cover a new failure or contract.
- Keep native core code independent of SDL/ImGui. Use existing interfaces unless a demonstrated need justifies a small extension.
- Exercise failure paths and successful recovery, and verify source bytes and previously saved state where applicable. Distinguish normal operation from adversarial concurrent mutation, device faults and crash durability; explicitly document unsupported cases.
- Use the repo's existing GPL contribution conventions. Do not commit original game assets, executable bytes, long dumps, historical raw reports, or copyrighted content. New test inputs are authored synthetic files or test doubles.
- Report actual CI results and local platform limits. A manual launcher check is separate from automated CTest acceptance.
- Keep a separate hold list instead of treating unverified original-data support as implemented. No further historical graph optimizations or speculative decoder research without a distinct approved non-reconstructive question.

## 5. First implementation brief: M512

Begin in `src/common/config.cpp` and `src/common/config.h`, inspect `tests/test_common.cpp` and every `Config::load/save` caller before editing.

1. Characterize existing successful INI behavior and missing-file handling with original fixtures; add reproducible failing tests for the error cases where possible.
2. Agree on the save transaction contract: serialize/validate, exclusive sibling temporary creation, checked write/flush/close, platform-appropriate replacement of an existing regular configuration file or no-clobber publication of a new one. Do not use remove-then-rename or silently discard an existing configuration; avoid claiming crash durability without a proven protocol. Define temporary-file retention/cleanup and stable-directory threat model explicitly.
3. Make read and save failure outcomes explicit, preserving the last successfully loaded or persisted state as appropriate. For malformed configuration, first document the compatible parsing policy; don't silently turn a failed read into a new empty file. Do not persist unrepresentable values without a defined encoding policy.
4. Propagate failures through application startup, Add/Remove, Set CD Folder and last-target handling. Maintain the M509 distinction between unsaved in-memory changes and persisted settings. No new settings schema or UI redesign.
5. Test ordinary round trips and deterministic failure injection; verify original bytes after failure and correct new bytes after success. Test other engines' existing config semantics using generic target names.
6. Commit a single focused change with test evidence and a short manual checklist. Accept only after the full CI baseline passes and the operator confirms any changed interactive behavior.

## 6. Phase exit / later gate

After M516, review the new generic infrastructure and choose a separately specified independent application feature only if it needs that infrastructure. There is no scheduled claim of original game playability, no new codec or content recreation in M512–M516, and no reason to repeat M448–M500 because a milestone number is available. Original-data compatibility, full Linux runtime, physical disc/ISO input, source variants and missing raw reports remain distinct unresolved items, not hidden assumptions.

M511 is documentation-only. The accepted M510 tests apply to the reviewed commit; M511 changes no production source or test registration. CI is expected to remain at 109 Windows and 4 isolated Linux tests.
