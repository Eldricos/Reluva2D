# STAFU M522 — runtime validation and delivery phase acceptance

**Review date:** 2026-12-30 (Toronto). **Branch:** `feature/stafu-engine`.
**Reviewed baseline:** `b91a2398e7d9068c70a3c070bfb2e5fa40f6b975` (M521).
This is the documentation-only decision gate proposed in
[M517](stafu-m517-development-phase-closeout.md). It closes the
M518–M521 implementation phase at automated acceptance, not native user
acceptance, game compatibility or a production-release gate.

**M523 follow-up:** The operator reports that all added launcher features seem
 to work correctly; this is general manual acceptance, not a case-by-case A–F
 transcript. [M522 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52900520382)
 completed successfully. [M523](stafu-m523-research-reassessment.md) supersedes
 the proposed next phase in section 5 and puts launcher work into maintenance.
 The historical checklist and proposal below are retained for reference.

## 1. Automated acceptance record

| Milestone | Disposition | Remaining qualification |
|---|---|---|
| [M518 — Disposable profiles](stafu-m518-disposable-configuration-profiles.md) | Accepted: explicit settings path, independent persistence, no default fallback; 134 local headless checks | Settings isolation is not installation isolation; interactive configuration checks remain open. |
| [M519 — Asynchronous ownership](stafu-m519-launcher-async-ownership.md) | Accepted: tokenized callback lifetime, cancellation, stale/duplicate results, captured purpose; 343 local headless checks | Native dialog and shutdown interaction remain open; installation worker still joins, not forcibly cancelled. |
| [M520 — SDL integration](stafu-m520-sdl-backend-smoke.md) | Accepted: actual SDL dummy video/audio, software rendering, pixel readback, event and Testbed dispatch | Test selector is not the ImGui launcher; physical display/audio, native input and dialogs remain open. |
| [M521 — Windows development packaging](stafu-m521-windows-development-package.md) | Accepted: x64 Release static dependency build, exact ZIP allowlist and hashes, clean extraction and executable smoke | Verified on Windows CI, not on a user's separate machine or all Windows variants; not an official release. |

CI job conclusions and CTest output were re-read for all four implementation
runs. The total counts represent executions, not distinct registered tests.

| CI run | Full Windows | Windows common | Linux synthetic | Linux import | Linux common | Linux host | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| [M518](https://github.com/Eldricos/Reluva2D/actions/runs/52857926533) | 111/111 | 1/1 | 3/3 | 1/1 | 1/1 | 1/1 | 118/118 |
| [M519](https://github.com/Eldricos/Reluva2D/actions/runs/52862376036) | 111/111 | 1/1 | 3/3 | 1/1 | 1/1 | 1/1 | 118/118 |
| [M520](https://github.com/Eldricos/Reluva2D/actions/runs/52864665685) | 112/112 | 1/1 | 3/3 | 1/1 | 1/1 | 1/1 | 119/119 |
| [M521](https://github.com/Eldricos/Reluva2D/actions/runs/52888191543) | 112/112 | 1/1 | 3/3 | 1/1 | 1/1 | 1/1 | **119/119** |

All three jobs passed in each run. The new SDL smoke passed in 0.67 seconds
on M520 and 0.82 seconds on M521 in the Debug full Windows suite. The M521
packager separately passed 8/8 Python unit tests and the extracted Release SDL
smoke reported `checks=97 failures=0 realSDL=1 dummyDevices=1`. The 737
local headless host assertions (M516: 260, M518: 134, M519: 343) are
regression-check counts, not additional CTest registrations.

## 2. Verified development artifact

- [M521 Windows development artifact](https://github.com/Eldricos/Reluva2D/actions/runs/52888191543/artifacts/18299185725),
  Actions artifact ID **18299185725**, name `reluva-windows-x64-dev`.
- Uploaded artifact size: 4,086,492 bytes (about 3.90 MiB); the size is
  the Actions wrapper, not the inner ZIP. The artifact was not expired at
  review time; the connector reports expiry 2027-03-31 02:41:32 UTC.
- Inner ZIP: `reluva-windows-x64-dev.zip`; CI packager reported 9 entries
  and `verified=1`. SHA-256 of the inner ZIP reported by CI:

  ```text
  7deb15d0f45a924cc61c2baac0c84be45b18e5306d436b075bf797e2914a2574
  ```

- `reluva.exe` and `reluva_sdl_smoke.exe` direct imports:
  advapi32.dll, gdi32.dll, imm32.dll, kernel32.dll, ole32.dll, oleaut32.dll,
  setupapi.dll, shell32.dll, user32.dll, version.dll, winmm.dll.
  `reluva-tool.exe` direct import: kernel32.dll. No separate Visual C++
  runtime DLL was reported. This is a direct import audit and execution
  check, not a guarantee about every dynamic system-library path.
- CI unpacked into a clean temporary directory, verified manifest and member
  hashes before extraction, ran the packaged hash and hexdump commands on
  authored bytes, validated bounded unknown-target failure with an explicit
  temporary profile, and ran the actual extracted SDL smoke. The package
  was published only after success.

The logs and artifact metadata were re-read; the inner ZIP was not separately
downloaded or rehashed in M522. Reproduce the package with the [M521 build
instructions](stafu-m521-windows-development-package.md) if the Actions
artifact expires. The archive contains three executables, four license
notices, a package readme and a manifest; these are development binaries,
not a distribution of game data or an official release.

## 3. Source and research preservation

Compared complete, non-truncated recursive Git trees at M510, M517 and M521:
all 345 tracked research blobs under `docs/stafu/research/` have the same
paths and Git blob IDs as M510. No research files were added, removed or
changed. The M517–M521 tree comparison shows 20 added/modified files
(implementation, regression tests, documentation and build/CI configuration),
no deleted blobs and no added original game data, archived dumps or binaries.
M510's original evidence availability qualifications still apply; this is a
Git tree comparison, not a fresh raw-source archive audit.

Historical static analysis and structural observations remain observations,
not verified original codec semantics. Synthetic reader contracts test
authored inputs only. No additional protected content or original-game
specific mechanics are scheduled in this phase review.

## 4. Consolidated operator acceptance

The M509 launcher was reported working by the operator at that earlier
baseline. No new manual acceptance results for M512–M521 were supplied.
The statuses below start at **NOT RUN / not reported**, not FAIL. A successful
CI job cannot replace the user-facing native verification.

Use the M521 package above, extract the inner ZIP into a new directory, and
run the following PowerShell commands from that directory. Verify the
downloaded inner ZIP against the SHA-256 in section 2 before extraction if
using that artifact. Use a new temporary settings directory; keep original
resources read-only and do not invoke managed installation for these checks.

```powershell
$exe = (Resolve-Path '.\reluva.exe').Path
$work = Join-Path $env:TEMP ("reluva-m522-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
$profile = Join-Path $work 'operator test.ini'
$second = Join-Path $work 'second profile.ini'
$default = Join-Path $env:APPDATA 'reluva\reluva\reluva.ini'
$before = if (Test-Path -LiteralPath $default -PathType Leaf) {
    (Get-FileHash -LiteralPath $default).Hash
} else { 'MISSING' }
& $exe --config $profile
```

| Check | Required native result | Status |
|---|---|---|
| A — Package and normal launcher | Extracted app opens normally with new settings; no unexpected local sources; quit/restart works. | NOT RUN |
| B — M516/M520 native Testbed | Visible pattern/crosshair; mouse moves; Space toggles built-in tone when device available; Escape returns, Ctrl+F5 returns, repeat; no residual graphics/audio; direct Testbed exits; close/quit works. | NOT RUN |
| C — M512/M518 profiles | Run Testbed to persist last target; second profile starts independently. Check retained profile on restart, staging collision warning and exact old bytes, retry; invalid parent/unreadable profile fails, default remains unchanged. | NOT RUN |
| D — M519 native folder callback | Add Game / Install from Source cancel; select an empty temporary folder, see validation diagnostic; repeat. If OS permits, close with picker outstanding and restart. No installation. | NOT RUN |
| E — M515 selected-source checks (conditional) | Only with pre-existing authorized local source: separate profile, valid browser/source, invalid temporary selection gives a diagnostic; verify explicit override precedence and correct target on CD picker. Do not modify original bytes. | NOT RUN |
| F — Packaged CLI | Run the developer tool with an authored fixture, confirm output; unknown-target direct launch terminates nonzero. | NOT RUN |

For the detailed stage collision and error-path procedures use
[M518](stafu-m518-disposable-configuration-profiles.md), for native dialog
checks use [M519](stafu-m519-launcher-async-ownership.md), and for physical
SDL behavior use [M520](stafu-m520-sdl-backend-smoke.md). M517 retains the
M512/M515/M516 checklist. Mark platform-modal limitations or missing
hardware/source prerequisites NOT RUN with a reason.

After closing the test instances:

```powershell
$after = if (Test-Path -LiteralPath $default -PathType Leaf) {
    (Get-FileHash -LiteralPath $default).Hash
} else { 'MISSING' }
$before -eq $after
```

Expected True. Record commit, Windows version, A–F PASS/FAIL/NOT RUN, the
default-profile comparison and concise error details. Do not attach private
paths or original data. Only remove the uniquely created disposable folder
if desired. Native failures should be triaged before more GUI development;
no manual acceptance is inferred from this document.

## 5. Next-phase decision and priorities

The framework now has a verified Windows development artifact, real SDL
device-simulation regression test, isolated common/host lanes and safe
settings selection. The observed remaining gap is the actual packaged
launcher: M520 uses a test-double target selector and M521 verifies actual
application startup only as far as bounded unknown-target dispatch. There is
no automated rendered ImGui launcher entry/exit test. Native picker and
physical-device checks still require an operator.

Recommend a small, independently useful framework validation/interaction phase,
not more speculative format surveys. M523 is the immediate decision; the
original sample feature in later milestones is a proposal conditional on user
approval and whether that feature would serve the user's actual needs.

| Proposed milestone | Scope and gate |
|---|---|
| **M523 — Packaged launcher acceptance (P0)** | Request/record A–F operator results using the verified package; triage any actual failures first. Complement with a bounded opt-in full-launcher smoke in the existing Windows lane: actual Launcher construction, at least one rendered ImGui frame, clean quit, temporary INI, no original sources or native picker automation. Preserve ordinary command behavior. A dummy run is explicitly not the native manual gate. |
| **M524 — Independent stateful runtime sample (P1, conditional)** | If approved, extend the project-owned Testbed or add a separate original sample target exercising a simple original interactive state, keyboard/pointer input, frame refresh, pause/return, and repeat launch. Use procedurally authored visual fixtures and original signals only; no particular existing game screens, characters, assets or mechanics. Specify a small runnable deliverable before implementation; deterministic state-machine tests and actual SDL smoke are required. |
| **M525 — Generic session-state persistence (P1, conditional)** | If M524 establishes a real need, design a versioned independently authored sample-state envelope, bounded validation and checked save/restore. Separate session state from launcher preferences; operate on disposable files. Test invalid/corrupt input, rollback, retry, version mismatch and round-trip. No original save-file format compatibility or reconstruction. |
| **M526 — Package and phase review (P1, conditional)** | Re-run existing Debug/isolated suites and verified Release packaging, verify new original sample if implemented, publish CI evidence, record native results/remaining limits and decide next scope. Do not certify a release without user acceptance. |

The roadmap is proposed, not implementation authorization for M524–M526.
Keep one focused commit per approved milestone where practical and preserve
the existing 119 CTest executions plus M521 packaging gate; any new counts
must come from actual registrations and CI. Full Linux graphical runtime,
source variants, physical disc/ISO ingestion, physical-device behavior,
missing historical evidence and original-game completeness remain explicit
hold items. Do not re-open M448–M500 without a distinct approved
non-reconstructive research question.

M522 contains no production or test-source changes. Expected M522 CI remains
119 CTest executions, eight packager unit tests and the verified Release
package gate. M521's completed CI does not pre-certify M522. No local build
or new native session was performed for this review.
