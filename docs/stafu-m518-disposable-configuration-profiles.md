# STAFU M518 — disposable configuration profiles

**Baseline:** `feature/stafu-engine`, `b6c5ce08b79b66deccb220f04ce5c64909800387` (M517).
[CI run 52854697455](https://github.com/Eldricos/Reluva2D/actions/runs/52854697455) passed
111 full Windows, 1 isolated Windows common, 3 Linux synthetic reader,
1 Linux managed import, 1 Linux common and 1 Linux host CTest (118/118).
This milestone implements the first item of the [M517 roadmap](stafu-m517-development-phase-closeout.md).

## Contract

- `reluva` and `reluva <target>` still use SDL's default preferences file.
- `reluva --config <file>` opens the launcher with exactly the selected INI.
  `reluva --config <file> <target>` opens the named target from that INI.
  `reluva <target> --config <file>` is also supported. Quote paths containing spaces.
- A relative file path is resolved against the working directory at load time
  by the existing Config contract. An existing directory or an absent parent
  is an error, not a request to create directories. A missing file in an
  existing directory starts empty and is created only on a successful settings
  save. No file is automatically copied from the default profile.
- An explicit path never asks SDL for the default preferences path or falls
  back to it on error. On configuration failure the app logs/reports the
  diagnostic and exits nonzero, rather than using empty/default settings.
  The application continues to initialize SDL before the configuration load,
  so graphical initialization itself must succeed before the load check.
- The selected Config object is shared by launcher mutations (including
  last-target saves) and direct target resolution. The existing M512
  exclusive-stage and checked publication behavior remains unchanged.
- Missing/empty/duplicate options, unknown long options and multiple targets
  fail with a usage message and nonzero exit before SDL initialization.
  `--` ends option parsing and permits a literal option-shaped target;
  it must be followed by a target. The override takes a separate path
  argument, not `--config=...`. Prefix a relative filename beginning with
  `--` with `./` (or `.\` on Windows).
- A leading `--hash` remains the existing mode: all subsequent arguments
  are filenames, including option-shaped ones; no SDL or config load.
  It cannot be combined with the profile option. The previous hash output
  and exit behavior are unchanged.

This is **settings-file isolation only**, not a filesystem sandbox or a
separate installation. Choose a genuinely distinct file in a caller-controlled
directory; do not intentionally alias the real settings file. Game/resource
directories, managed installation destination, working directory, physical
devices and the M512 stable-directory threat model are unchanged. Do not
invoke managed installation as part of disposable settings testing.

## Automated verification

The new dependency-free host launch-options module is compiled into
`reluva_host`. It parses arguments before SDL initialization and chooses the
configuration through a lazily injected default-path provider. The existing
host test executable now additionally exercises:

- Legacy launcher, direct and hash mode; explicit override before/after
  target; spaces; option terminator; rejected missing, empty, duplicate,
  unknown and extra arguments; unchanged parsed state on error.
- Two authored temporary INIs with the same target ID but different source
  paths; parsed direct and interactive fake-host dispatch select the correct
  profile. Independent setting mutation, removal, persistence and reload
  leave the other profile and default fixture bytes unchanged.
- Lazy default lookup, missing-profile initialization and first publication,
  invalid directory/missing parent rejection, no fallback or creation on
  errors, previous config preservation, default path provider failure,
  staging collision preserving old profile bytes and successful retry.
- Relative-path persistence after a working-directory change.

Actual local Linux results using GCC C++20 with
`-Wall -Wextra -Wpedantic -Werror`: M516 260/260 checks; M518 134/134 checks;
the same results with UBSan; existing common suite passed. Tests use only
authored INI fixtures and fake engine/system components. No original resource
data was read. Local CMake, SDL3 dependencies and MSVC were unavailable;
real graphical launch, Windows integration and full CI remain pending.

No new CTest registration or workflow job: the existing `host_dispatch`
test covers M518 in the full Windows and isolated Linux host lanes. The
expected total remains **118 CTest executions**, not 118 unique tests.
The independent common build is unaffected.

## Windows operator checklist (after CI)

Use the built `reluva.exe` from your normal build, with a new disposable
directory. Replace the example executable path if your build differs.

```powershell
$exe = (Resolve-Path '.\build\Debug\reluva.exe').Path
$root = Join-Path $env:TEMP ("reluva-m518-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $root | Out-Null
$a = Join-Path $root 'profile A.ini'
$b = Join-Path $root 'profile B.ini'
$default = Join-Path $env:APPDATA 'reluva\reluva\reluva.ini'
$before = if (Test-Path -LiteralPath $default -PathType Leaf) {
    (Get-FileHash -LiteralPath $default).Hash
} else { 'MISSING' }
& $exe --config $a
```

1. Confirm the empty launcher opens. Click **Run Testbed**, return using
   Ctrl+F5, then Quit. Check that A now exists and contains
   `last_target=testbed`. Open A again; run Testbed, return and quit.
2. Repeat with B (`& $exe --config $b`). A and B are independent settings
   files. For a stronger check, add/remove a supported already-local target
   in just one profile using authorized data or an existing authored
   fixture; restart both and check the lists. Do not install anything.
3. Save the exact hash of A, then create its disposable staging collision
   and run A's Testbed again:

```powershell
$shaA = (Get-FileHash -LiteralPath $a).Hash
$stage = "$a.reluva-save.tmp"
New-Item -ItemType File -Path $stage -ErrorAction Stop | Out-Null
& $exe --config $a
(Get-FileHash -LiteralPath $a).Hash -eq $shaA
Remove-Item -LiteralPath $stage
& $exe --config $a
```

   Before removing the stage, the launch must report the unsaved last-target
   change, Testbed must still work, and A's hash must be unchanged. After
   retry, no staging warning should occur.

4. Verify the direct route and argument errors (return/close Testbed when
   it opens):

```powershell
& $exe --config $a testbed
$LASTEXITCODE
& $exe --config $a nonexistent-target
$LASTEXITCODE
& $exe --config
$LASTEXITCODE
& $exe --config $a --config $b
$LASTEXITCODE
& $exe --config (Join-Path $root 'absent-parent\bad.ini')
$LASTEXITCODE
& $exe --hash $a
$LASTEXITCODE
```

   Expected: Testbed and existing-file hash exit 0; the nonexistent target,
   missing option value, duplicate option and missing parent exit nonzero.
   The missing parent is not created. Dismiss the configuration error
   dialog if shown. Direct Testbed returns/exits instead of opening a
   launcher loop.

5. Compare the default settings before/after; the result should be True
   (also when the default was initially missing). Close all test instances
   before comparing:

```powershell
$after = if (Test-Path -LiteralPath $default -PathType Leaf) {
    (Get-FileHash -LiteralPath $default).Hash
} else { 'MISSING' }
$before -eq $after
```

Keep the profiles until verification is finished; remove only the uniquely
created temporary directory if desired. Do not remove or edit the default INI.
The other M512/M515/M516 operator checks are still tracked in M517; passing
this new checklist does not automatically certify those checks.

**Next proposed:** M519 — launcher asynchronous operation ownership, with
operator feedback and successful M518 CI as inputs.
