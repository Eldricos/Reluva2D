# STAFU M516 — host dispatch and lifecycle contract

Baseline: M515 commit `3908dbb0cb21756a3f73b509900ce184e993d3c8` on `feature/stafu-engine`. [M515 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52850097886) passed all 116 registrations. M512/M515 manual launcher checks are still unreported. M513/M514 accepted. Scope: generic application host and fake engines; no original game assets, decoder or gameplay changes.

## Dispatch

- `configuredTarget` maps a configured nonempty, non-global section to the same GameTarget fields for launcher and CLI; `testbedTarget` provides the existing special built-in target. CLI name "testbed" retains priority over a configured section of that name. Host rejects missing identity/engine/game ID and reserved global target identifiers. Directory and game-specific validation remain engine responsibility. Default description behavior is unchanged.
- `runHost` uses the existing Engine, MetaEngine and System interfaces, with callbacks for registry lookup, launcher selection, application quit, start logging and status/error presentation. The SDL/ImGui adapter is in main; known direct launches still initialize the launcher-owned ImGui context that the existing runtime requires, while unknown/invalid targets do not initialize it. Hash command and configuration-load error handling are unchanged.
- Direct mode resolves the requested target, attempts at most one dispatch and exits with status 1 on an invalid/unknown target, unknown engine, failed factory or failed execution; successful run (including user-requested exit) returns 0. It never calls the launcher selection loop, fixing the previous repeated unknown-engine dispatch.
- Interactive mode asks the launcher for a new target after each recoverable success/failure and displays the appropriate return/error status. Unknown engines or invalid targets never construct an engine. Explicit quit or no selection ends the loop; a simultaneous quit and selection cannot launch an engine. A window-close during an engine run suppresses return-to-launcher status and terminates; direct mode still reports an engine failure and returns nonzero if the engine failed while quitting.
- Valid dispatch creates at most one instance and calls run at most once. Null factory result, failed Error return (including empty diagnostic), standard and unknown exceptions from factory/run fail the attempt. Backend audio stops before any fully constructed engine is destroyed, including on failure. A factory that fails during construction must still clean up its own partial objects; a backend's stopAudio and engine destructor must not throw. No exception recovery guarantee for platform hooks, out-of-memory or process-level faults. Existing launcher/backend graphics reset and final window teardown remain responsible for presentation resources. No retained engine/session pointer in host.
- SDL raw-event paths now set the backend's sticky quit flag directly rather than pushing a quit event back through the queue. The launcher stops before rendering/dispatching another frame following window-close; a UI quit also clears any pending selection. The prototype runtime records raw SDL quit without requeuing another event. Existing UI, Testbed/New Worlds and runtime parser implementations unchanged.

## Build and verification

New headless `reluva_host` target depends on common and engine interface headers only, not engine implementations, SDL3, ImGui, zlib or original resources. `host_dispatch` CTest uses fake System/MetaEngine/Engine and explicit trace checks, with a 30-second timeout so a regression cannot spin indefinitely in CI. It is also accessible via a new optional root CMake mode, returning before external dependency setup. Existing common-only mode and all other test registrations remain unchanged; the two isolated modes are mutually exclusive.

```bash
cmake -S . -B build-host -DRELUVA_HOST_ONLY=ON -DRELUVA_BUILD_TESTS=ON -DCMAKE_BUILD_TYPE=Release
cmake --build build-host --target reluva_host_tests --parallel 2
ctest --test-dir build-host -R "^host_dispatch$" --no-tests=error --output-on-failure
```

For Visual Studio 2022 use `-G "Visual Studio 17 2022" -A x64`, build with `--config Debug` and test with `-C Debug`. A full host-only build without the target filter builds common and host tests together.

Local Linux: GCC C++20 -O2 -Wall -Wextra -Wpedantic -Werror on the actual host and config sources. Mock checks cover exact factory/run/audio-stop/destruction order, built-in and configured target mapping including CD path, unknown/invalid target and engine, null/throwing factories, run errors/throws including empty messages, repeated launches after errors, graceful return, quit during selection and run, initial quit, and no selection. Native and UBSan runs both passed 260 assertions with zero failures. CI YAML parsed; original root registrations remain in order with one new registration. Local CMake, MSVC and SDL/ImGui development dependencies are not available; full Windows build and launcher behavior await CI/manual verification.

CI keeps the same three runner jobs and previous reports. Add independent Linux host-only configure/build/filtered CTest steps and report to the existing managed-import/Linux common job. Expected: 111 full Windows + 1 Windows isolated common + 3 Linux synthetic reader + 1 Linux managed import + 1 Linux isolated common + 1 Linux isolated host = 118 CTest executions. The host test is repeated across platforms, not two different unique registrations.

## Manual verification after CI

Use a disposable configuration; keep the original backed up. Start Testbed from the launcher and return, repeat, and exit with the window close or Quit button. Confirm direct `reluva testbed` exits after return/close. Configure a disposable target with an unknown engine ID and a nonempty game ID; direct launch should terminate with a nonzero status and diagnostic, and selecting it in the launcher should return with an error without false success. A nonexistent target should terminate nonzero. Smoke-check a previously working New Worlds game and the STAFU prototype using authorized local data; no changes to original content are needed.

## Phase exit

M516 is the last **implementation** milestone in the M512–M516 plan. Automated acceptance remains gated on successful CI; prior/manual launcher checks remain distinct. After acceptance, review these generic infrastructure contracts and outstanding manual verification, then select a separately specified independent feature if warranted. Original game playability, additional original-data format support and full Linux graphical runtime are not claimed by this phase.
