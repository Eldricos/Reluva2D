# STAFU M517 — development phase closeout and next-phase roadmap

**Review date:** 2026-12-30. **Branch:** `feature/stafu-engine`. **Reviewed baseline:** `44e75c51980d666449e51418c0ff000e0aca94ec` (M516). This is a documentation-only decision gate following [M511](stafu-m511-development-roadmap.md), not another decoder experiment, a gameplay implementation, or a release acceptance.

**Follow-up:** [M522](stafu-m522-phase-acceptance-review.md) records the actual M518–M521 automated acceptance, verified development package and open operator checks. The roadmap below remains the historical M517 plan.

## 1. Acceptance decision

Close M512–M516 as **automatically verified infrastructure implementation**. Keep interactive operator acceptance open for the changed behavior. The user previously confirmed that the M509 launcher worked; that observation applies to M509, not to subsequent changes. M516's completed CI was inspected directly, as were the four preceding implementation runs. No new local executable or interactive session was run in M517.

| Milestone | Accepted automated contract | Remaining qualification |
|---|---|---|
| [M512](stafu-m512-configuration-persistence.md) | Checked configuration loads and transactional saves; fault-injection regression in the common suite | GUI error and retry behavior still needs operator checks; not power-loss durability or concurrent-edit protection. |
| [M513](stafu-m513-isolated-common-build.md) | Dependency-free common configure/build/test on Windows and Linux | Not a full Linux graphical build. |
| [M514](stafu-m514-deterministic-resource-lookup.md) | Distinguish missing, ambiguous, unsupported and unreadable resources; deterministic flat lookup and fail-closed precedence | Stable source directory assumption; recognition is not full integrity validation. |
| [M515](stafu-m515-source-session-preflight.md) | Shared transactional preflight, requested reads and provenance; rollback/retry using independently authored fixtures | GUI source selection and browser entry remain manual gates; ready does not mean all resources are valid. |
| [M516](stafu-m516-host-dispatch-lifecycle.md) | Bounded direct dispatch, lifecycle and error propagation; audio-stop/destruction order with fake host; Linux headless lane | Fake host cannot establish actual SDL device/texture/dialog behavior; manual launch/return checks remain open. |

### CI evidence

All three runner jobs succeeded for each listed run. CTest counts below are **actual executions**, obtained from the jobs' output, not a count of unique tests. A dash denotes an isolated lane not yet introduced.

| Run | Full Windows | Windows common | Linux synthetic reader | Linux managed import | Linux common | Linux host | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| [M512](https://github.com/Eldricos/Reluva2D/actions/runs/52836682053) | 109/109 | — | 3/3 | 1/1 | — | — | 113/113 |
| [M513](https://github.com/Eldricos/Reluva2D/actions/runs/52839392067) | 109/109 | 1/1 | 3/3 | 1/1 | 1/1 | — | 115/115 |
| [M514](https://github.com/Eldricos/Reluva2D/actions/runs/52848381118) | 109/109 | 1/1 | 3/3 | 1/1 | 1/1 | — | 115/115 |
| [M515](https://github.com/Eldricos/Reluva2D/actions/runs/52850097886) | 110/110 | 1/1 | 3/3 | 1/1 | 1/1 | — | 116/116 |
| [M516](https://github.com/Eldricos/Reluva2D/actions/runs/52852592063) | 111/111 | 1/1 | 3/3 | 1/1 | 1/1 | 1/1 | **118/118** |

M517 changes neither source, CMake registrations nor workflow. Its expected CI baseline is the same six test executions/groups (118 passing registrations in total). M516's result is not a claim that M517 CI has already run.

## 2. Current readiness and evidence boundary

The repository has a reusable SDL3 host, a dependency-free common layer, an isolated dispatch layer, an existing independently authored Testbed, and bounded source/read and managed-import components. A graphical launcher and prototype diagnostic entry exist, but original-game playback or complete resource semantics are not established. The purpose of the next phase is to make the independently testable framework useful and safely operable, not to recreate a particular game or its assets.

Checked both recursive Git trees (neither truncated) at M510 `8af9af6bcb210600f0e8d4eae4fb3de263a90e2d` and M516: all **345 tracked blobs** under `docs/stafu/research/` have identical paths and Git blob IDs; no added, removed or changed files. This preserves the [M510 archive audit](stafu-m510-evidence-maintenance.md), including its 267-milestone coverage record and missing-evidence qualifications. It is not another hash audit of original local files or unavailable archives.

| Historical line | Disposition |
|---|---|
| M326–M447 | Static paths and candidate consumers; not a confirmed image decoder. |
| M448–M472 | Structural and bitstream observations, including rejected uniform-marker/dimension/size hypotheses; not codec semantics. |
| M473–M500 | Graph-method robustness work closed; no established original codec semantics. |
| M501–M505 | Synthetic reader/parser contracts; evidence for authored inputs only, not original format correctness. |
| M510 | Curated coverage and available-copy metadata preserved; missing source evidence remains missing. |

Do not repeat prior research or copy archival dumps into the repository. Any later independent research question needs a distinct approved scope and must respect the clean-room/content boundary. No original-code reuse, reconstructed assets, game-specific mechanics or new decoder work is scheduled here.

## 3. Outstanding work, ranked

| Priority | Observation at M516 | Consequence / response |
|---|---|---|
| P0 | `src/main.cpp` obtains one fixed SDL preferences path; manual M512/M515/M516 checks require a disposable profile or backup, but no explicit configuration-path argument is provided. | Make a separate settings file a first-class opt-in so ordinary settings need not be touched for testing. |
| P1 | `src/launcher/launcher.cpp` passes a raw launcher pointer to asynchronous folder-dialog callbacks. The destructor joins the install worker; callback completion/lifetime is not exercised by the fake host. | Establish an ownership and cancellation contract and test delayed result, cancellation, shutdown and repeated operations. This is a static review observation, not a demonstrated use-after-free. Verify the relevant SDL behavior before choosing an implementation. |
| P1 | M516 tests an abstract System; the actual SDL backend and Testbed remain interactive. | Add a bounded, original backend smoke scenario; verify real lifecycle behavior to the extent the environment supports it. |
| P1 | Root CMake builds the app and tools; no root install/CPack rules were found. The build guide describes developer builds rather than a tested distributable. | Specify a reproducible development package and verify it against an independent fixture, not original game data. |
| Hold | Full Linux GUI, real device behavior, source variants, physical disc/ISO ingestion and original-data completeness remain unverified or out of scope. | Do not treat isolated Linux lanes, synthetic fixtures or M509 as acceptance for these items. |

## 4. Proposed next phase: independent runtime validation and delivery

These are proposed milestones, subject to operator approval; they do not authorize immediate implementation. Prioritize a concrete usable improvement over further speculative research or repeated hardening of an already accepted boundary.

| Milestone | Deliverable and acceptance gate |
|---|---|
| **M518 — Disposable configuration profiles (P0)** | A documented opt-in configuration-path override, with argument handling testable outside SDL where practical. Default preferences and legacy launcher/direct/hash invocations retain behavior. An explicit invalid path fails without silently falling back or touching default settings; a missing valid profile can be created under the existing M512 contract. Verify exact separation of two profiles using authored temporary INIs, invalid/missing/duplicate options, paths containing spaces, direct and interactive dispatch. Provide a copyable Windows operator checklist. |
| **M519 — Launcher asynchronous operation ownership (P1)** | Review SDL folder-picker contract and isolate callback state from destroyed UI owners as needed. Test success, cancel, error, delayed/duplicate completion, shutdown, stale result and restart using an injected picker/operation adapter. Preserve Add/Remove/CD selection and managed-import error reporting; do not disable validation or change source data. Manual normal picker/close-window check after CI. |
| **M520 — Bounded SDL/Testbed integration (P1)** | Extend the existing project-owned Testbed with an opt-in finite smoke mode or dedicated integration executable, using original procedural patterns and independently authored input/audio signals. Exercise backend initialization, event handling, rendering, audio start/stop as supported, return and repeated launch; fail on unexpected errors with a bounded timeout. Distinguish genuine SDL integration from injected test doubles, headless dummy-driver limitations and physical-device tests. No new runner unless needed and approved. |
| **M521 — Windows development package and handoff (P1)** | Define an explicit build/package invocation and manifest of repository-owned binaries, runtime dependencies and existing license/notices, with deterministic inclusion rules. Exclude local settings, `games/`, original content, dumps and datasets. Verify clean extraction in a separate location, start launcher/Testbed using M518 profile isolation, check CLI/tool invocation, and document results and remaining prerequisites. Keep existing CTests and CI jobs. |
| **M522 — Acceptance review** | Inspect CI and operator results, record unresolved checks separately, confirm package/source hygiene, and decide whether an independently authored feature is justified by an actual user need. A framework validation gate is not a claim of original-game support. |

M518 can proceed independently; M519 and M520 may be refined based on M518's operator results. M521 depends on the preceding runtime checks. M522 is a decision gate rather than a promised release. Keep one focused commit per milestone where practical and preserve all existing tests; new registration totals must be derived from actual CMake/CI results. Follow the repository contribution and provenance conventions throughout.

## 5. Deferred manual acceptance checklist

Once M518 provides a disposable profile, or using an explicitly backed-up settings file beforehand, perform the following with a project-authored fixture or authorized local sources. Never modify original resource bytes to provoke failures; use temporary fixture directories and copies or test doubles. Record Windows build/commit, profile type, each outcome (PASS/FAIL/NOT RUN) and concise diagnostics without local private paths or original data.

- M512: add/remove target, restart, check persistence; deny a save using the documented safe staging fixture, confirm old profile bytes remain and an unsaved warning is visible; remove only the fixture and retry. Startup with an unreadable profile fails without creating empty settings.
- M515: open an already valid local browser/source, return normally, verify explicit source selection takes precedence, and use a disposable invalid/missing selection to check the visible error and retry. Do not infer completeness from successful preflight.
- M516: start the built-in Testbed twice, return to launcher each time, quit normally; direct Testbed returns/exits instead of looping; disposable unknown-engine and nonexistent target exit nonzero and show diagnostics. Check any previously working viewer/prototype with authorized sources without claiming additional content support.
- M519/M520: normal folder-picker behavior and actual SDL window/audio cleanup are independent future checks; record skip reasons rather than claiming success when the hardware or environment is unavailable.

## 6. Next decision

Recommend **M518** first. Profile isolation removes the immediate practical obstacle to safe interactive verification and makes later integration and packaging tests reproducible. M517 closes the implementation phase at automated acceptance, not the outstanding operator acceptance or broader application readiness.
