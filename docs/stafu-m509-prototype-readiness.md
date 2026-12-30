# STAFU M509 — prototype readiness and diagnostic UX

## Baseline and scope

M508 is accepted at `f8efe2b530c3e7fbd2bc00852e0ea57ecf3770df`. [CI run 52806843162](https://github.com/Eldricos/Reluva2D/actions/runs/52806843162) passed 108/108 Windows CTests, 3/3 isolated synthetic-reader Linux tests and 1/1 isolated managed-import Linux test. M509 improves existing project-owned source recognition messages and launcher status reporting. It adds no game content, rendering behavior, game-specific format interpretation or gameplay.

## What readiness means

| Area | Current limit |
|---|---|
| Source recognition | Four nonempty marker files; a candidate only, not integrity, variant or playability validation. |
| Managed import | Existing reference-release-specific workflow; M507 generic staging tests are not proof of other releases or successful actual installations. |
| Resource access | ZIP and flat lookup tests with authored fixtures, including M508 failure handling. |
| Launcher | Existing registration, source selection and prototype entry points. |
| Runtime | Prototype; gameplay and save/load are not implemented. |
| CD/ISO | Folder selection only; no ISO mounting or physical-disc installation promised. |
| Platforms | Windows full-build CI; isolated Linux synthetic and managed-import CI, not full Linux runtime validation. |

## Changes

- Shared source diagnostic text reports installed/CD source kind, recognition status, found marker count, missing or invalid marker names, inspection errors and relevant folder guidance. A recognized candidate explicitly says integrity and playability are not verified. The existing detection criteria and exit codes remain unchanged.
- The standalone detection CLI keeps its previous status and individual FOUND/MISSING/ERROR lines and appends the shared summary. Runtime startup and launcher CD selection/installation use the same diagnostic explanation.
- The launcher offers a CD-source hint when Add Game receives a recognized CD folder; on partly recognized input it explains missing markers instead of only reporting no supported game. The STAFU Start label is Open Prototype; a persistent notice for the selected target identifies missing gameplay/save-load. The status area is wrapped and scrollable. Installation confirmation distinguishes candidate recognition from release compatibility.
- A failed launcher configuration save is no longer overwritten by an install-and-register success message. The in-memory registration or CD setting remains, with a clear failure-to-save message. Existing import failure messages mention retained working paths and inspection before retry rather than suggesting deletion.
- Existing detection unit test extended; one new optional Python-driven CTest invokes the actual CLI against temporary synthetic marker files, checks statuses and exit codes, and snapshots inputs before and after each invocation.

## Build and reproducible diagnostic workflow

Use the branch `feature/stafu-engine` of `Eldricos/Reluva2D`. From an x64 Visual Studio 2022 developer prompt at repository root (Python 3 available), the same configure as Windows CI is:

```bat
cmake -S . -B build-ci -G "Visual Studio 17 2022" -A x64 -DRELUVA_BUILD_TESTS=ON -DRELUVA_STAFU_SYNTHETIC_DIFFERENTIAL=ON
cmake --build build-ci --config Debug --parallel 4
ctest --test-dir build-ci -C Debug --output-on-failure
ctest --test-dir build-ci -C Debug -R "^stafu_detection(_smoke)?$" --output-on-failure
python scripts/stafu-detection-smoke.py build-ci/Debug/reluva-stafu-detect.exe
```

The smoke script uses a private temporary directory, deliberately fake nonempty markers, and no original game files. It checks CLI usage errors (exit 2), missing/invalid/incomplete sources (exit 1), recognized candidates (exit 0), and input preservation. Zero means recognition only, even when an archive-named marker is not a valid archive. It does not invoke an installer or runtime.

For a read-only check on an existing folder that the operator already owns:

```bat
build-ci\Debug\reluva-stafu-detect.exe installed "games\STTNG"
build-ci\Debug\reluva-stafu-detect.exe cd "games\STAFU-CD"
```

If detection fails, inspect the listed names and correct the folder selection. For a recognized result, do not interpret the marker check as a content-validation or game-compatibility pass.

## Local results

GCC C++17 direct build with strict warnings (`-O2 -Wall -Wextra -Wpedantic -Werror`) for the detection unit test and actual detection executable; Python smoke ran against the latter.

```text
M509_SUMMARY suite=detection checks=22 failures=0 syntheticOnly=1
M509_SUMMARY suite=cli cases=11 failures=0 syntheticOnly=1
```

There is no local MSVC, CMake/CTest, or graphical launcher validation in this environment. Hosted CI should preserve the prior registrations and add one smoke test when Python is found: 109 Windows CTests, 3 isolated synthetic Linux, 1 isolated managed-import Linux. The standalone CLI check also runs without the SDL/ImGui launcher; no new Linux CI job is added.

## Original manual verification checklist

Perform these in a disposable test workspace/configuration, never against an existing managed destination. Do not install fake fixtures or change original files. The command-line smoke requires no interactive UI.

- [x] Full CI passes, including the new detection smoke test.
- [ ] Open the launcher, verify other engine targets still show Start, and a selected STAFU target shows Open Prototype and a visible capability notice.
- [ ] Add Game on an empty folder gives no supported game; selecting an incomplete marker folder lists missing/invalid files. A recognized CD-marker folder directs the operator to Install from Source.
- [ ] Set CD Folder on an incomplete candidate shows actionable missing-marker text without changing the saved CD setting.
- [ ] Cancel folder selection and installation confirmation; no destination or registration is created.
- [ ] Inspect a candidate-only installation confirmation; verify the reference-release limitation and prototype notice. Do not initiate installation with synthetic marker files.
- [ ] Resize the launcher and test long diagnostic messages; footer remains legible, scrollable, and does not obscure controls.
- [ ] In a disposable configuration deliberately simulate a configuration save failure; registration is explicitly in memory only, not falsely reported as saved. Restore the configuration after the check.
- [ ] If an existing managed working path blocks import, review the console and retained paths without deleting them. Actual reference-release import and runtime are not acceptance requirements of this milestone.

## Disposition

Local detection diagnostics and smoke verification are complete; full Windows integrated compilation, CTest and interactive acceptance are pending. This is not a declaration of game readiness or playability. M510 should address the evidence-maintenance checkpoint after M509 CI acceptance.


## Acceptance follow-up (M511)

[CI run 52808916954](https://github.com/Eldricos/Reluva2D/actions/runs/52808916954) completed successfully: Windows 109/109, isolated Linux synthetic reader 3/3 and managed import 1/1. On 2026-12-30 the operator reported: “M509 Launcher works as mentioned above.” The launcher milestone is accepted on the basis of this overall manual confirmation and hosted CI. No separate per-item transcript was supplied; the remaining individual checklist boxes are preserved as originally recorded rather than retroactively asserting each exceptional-path test was performed. This acceptance does not establish actual installation or gameplay compatibility. See [M511](stafu-m511-development-roadmap.md).
