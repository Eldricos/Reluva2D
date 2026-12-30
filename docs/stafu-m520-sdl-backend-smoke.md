# STAFU M520 — bounded SDL backend and Testbed integration

**Baseline:** `feature/stafu-engine`, `280fd1211d44c21c1119bba8122ac6e12fc2323f` (M519).
[CI run 52862376036](https://github.com/Eldricos/Reluva2D/actions/runs/52862376036)
completed successfully: 118/118 executed CTests. Native operator checks from
previous milestones remain outstanding.

## Scope

The new `reluva_sdl_smoke` executable runs the real SDL3 backend and original
repository-authored Testbed through the existing host dispatcher without an
installation or any game resources. It is a separate, finite development
test, not a new game, gameplay change, or a silent change to normal Testbed
behavior. It requires SDL's dummy video and audio drivers and software
renderer, setting the hints before initialization and checking the selected
drivers. It fails rather than falling back to physical devices or skipping
the test if those drivers are unavailable.

The smoke uses the documented SDL3
[render readback](https://wiki.libsdl.org/SDL3/SDL_RenderReadPixels) rule (read
the backbuffer before presentation) and
[audio device resume](https://wiki.libsdl.org/SDL3/SDL_ResumeAudioStreamDevice)
return contract. The pinned SDL release is 3.4.14.

## Backend changes

- The concrete SDL backend exposes a checked `drawFrame` upload/draw operation
  without presentation. Normal `updateScreen` shares this exact implementation
  and presents as before; it logs failures because the existing System
  interface returns void. No new method is required on other backends or
  engines.
- Invalid dimensions, mismatched framebuffer format/size and incomplete
  pixel storage are rejected. Texture scale and logical-presentation setup,
  upload, render clear/draw and presentation errors are no longer silently
  ignored in these paths. The previous texture is released on reinitialization;
  a graphics-setup failure does not retain a failed texture.
- Audio start rejects a missing callback and reports failed device-stream
  open/resume. A failed resume stops and releases the stream; stop remains
  idempotent. The existing callback lifetime and host audio-stop ordering
  remain unchanged.

## Integration assertions

- Indexed framebuffer with two authored color regions, actual renderer
  readback, palette changes without pixel changes, malformed/truncated
  framebuffer rejection.
- RGBA32 framebuffer, incompatible-format rejection, texture reinitialization,
  exact RGB samples at two interior points, presentation.
- Repeated reset to launcher state: reject use of old game framebuffer,
  disable logical presentation, restore window title, render/read/present
  a native RGB clear, then initialize graphics again.
- Two bounded silent SDL audio callback cycles, first using stop and second
  using reset, each proving actual callback delivery and checking that the
  counter remains stable after stop. Waiting for a callback is limited to
  two seconds per cycle. This is not physical speaker output or audio quality
  verification.
- Synthetic SDL keyboard and mouse events, translated ordinary input,
  Ctrl+F5 return event, and mouse coordinates after reset.
- Actual Testbed direct launch, Escape return, then three interactive dispatch
  selections driven by a test double: Escape, Ctrl+F5 and SDL quit. Assert
  two successful returns, sticky quit, and no re-entry after quit. Reset
  uses the actual backend, but the selector is not the actual ImGui launcher.
- Backend destruction completes SDL subsystem shutdown.

The executable prints driver identity and an assertion summary with nonzero
exit on failures. Testbed exits are driven by injected SDL events; CTest adds
a 30-second process timeout to cover unexpected stalls. The normal executable,
normal Testbed source and existing host registration are not changed by the
smoke harness. No real game data is loaded and no config file is read or saved.

## Verification and CI

Local GCC C++20 strict-warning syntax verification of the backend, smoke
translation unit and unchanged Testbed passed against the exact public SDL
3.4.14 headers (headers kept outside repository changes). The existing
headless host suite also passed all 737 checks (M516 260, M518 134, M519 343).
Local CMake/CTest, a linked SDL3 runtime and MSVC are unavailable, so the
new SDL executable has **not** run locally.

One additional CTest (`sdl_backend_smoke`) in the existing full Windows
build, no new runner or workflow modifications. The standalone common/host
and synthetic/import Linux lanes remain unchanged. Expected total:
112 full Windows + 1 isolated Windows common + 3 Linux synthetic reader +
1 Linux managed import + 1 Linux common + 1 Linux host = **119 executions**.
The new test must actually run in CI and pass; header compilation is not
runtime evidence. A system-built SDL without dummy support will fail the
smoke rather than report false success.

## Operator checks (after CI)

Run the specific new test from an existing full build:

```powershell
ctest --test-dir build-ci -C Debug -R "^sdl_backend_smoke$" --no-tests=error --output-on-failure -V
```

Or run the development executable directly, adjusting the path for the build:

```powershell
& .\build-ci\Debug\reluva_sdl_smoke.exe
$LASTEXITCODE
```

Expected: dummy video/audio and software renderer, a passing M520 summary,
exit code zero. No physical display or sound should be required. The direct
program relies on CTest for its outer timeout; use the CTest form for
unattended runs.

To validate the actual native launcher, use the disposable M518 profile,
run normal Testbed twice, check visible plasma/crosshair, input and return via
Escape and Ctrl+F5, toggle the built-in tone with Space if an audio device
is available, and quit. Verify no residual game surface, unexpected tone
or stuck input when returning to the launcher. Repeat direct Testbed launch
and exit. Record missing hardware or unsupported operations as NOT RUN.
These native/physical checks are separate from the dummy-device test;
M519 folder-picker checks remain separate as well.

**Next proposed:** M521 — Windows development packaging, after successful
CI and recording any remaining operator verification.
