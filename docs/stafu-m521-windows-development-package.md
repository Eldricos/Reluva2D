# STAFU M521 — Windows development packaging and handoff

**Baseline:** `feature/stafu-engine`, `04ed52167a6e7520ff7618cdc990910090f11076` (M520).
[CI run 52864665685](https://github.com/Eldricos/Reluva2D/actions/runs/52864665685)
passed 119/119 CTest executions, including the real SDL dummy-device smoke
(0.67 s). Native launcher and physical-device operator checks remain separate.

## Build

From a VS2022 x64 developer environment with Git, CMake 3.24+ and Python 3
(CI uses Python 3.12), configure a dedicated full build:

```powershell
cmake -S . -B build-package -G "Visual Studio 17 2022" -A x64 -DRELUVA_WINDOWS_DEV_PACKAGE=ON -DRELUVA_BUILD_TESTS=ON
cmake --build build-package --config Release --target reluva_windows_dev_package --parallel 4
```

The verified output is `build-package/packages/Release/reluva-windows-x64-dev.zip`.
The target is opt-in; the normal build and isolated common/host configurations
are unchanged. The package target rejects other configurations, non-Windows
hosts, and non-x64 PE executables. The full package configuration requires
bundled SDL3, ImGui and zlib (existing pinned FetchContent releases). Release
uses the static MSVC runtime (/MT); Debug keeps its normal /MDd runtime and
is not packaged. Only the three required executable targets are built in
Release, not the large research-tool/test executable set.

## Exact allowlist

| ZIP entry | Purpose |
|---|---|
| `reluva.exe` | Launcher and runtime |
| `reluva-tool.exe` | General developer CLI |
| `reluva_sdl_smoke.exe` | M520 SDL integration executable |
| `licenses/Reluva.txt` | Repository license |
| `licenses/SDL3.txt` | SDL3 license from bundled source |
| `licenses/ImGui.txt` | ImGui license from bundled source |
| `licenses/zlib.txt` | zlib license from bundled source |
| `PACKAGE-README.txt` | Usage and limitations |
| `manifest.json` | File sizes, SHA-256, direct imports, source provenance |

No directory glob or recursive copy from the build or source directory.
No original game resources, managed installations, user settings, private
paths, raw diagnostics, research archive, separate research executables,
PDBs, object libraries, or SDK headers are included. Static helper libraries
are linked, not copied into the package. The manifest records the actual
checked-out Git revisions and tracked-dirty flags of Reluva and dependencies;
it is not an attestation that untracked files or local overrides were absent.
These license texts and provenance are included for an internal development
handoff, not a public-release or redistribution-compliance determination.

## Dependency validation and reproducibility

The packager reads PE32+ x64 import and delay-import directories from each
built executable (bounded, file-backed section mapping). It rejects missing or
unsupported headers, invalid import names, VC runtime DLL imports, and
imports not present in Windows System32 (API-set contracts are permitted
except CRT contracts). It does not copy any System32 DLLs. Runtime libraries
are linked statically by the package build, and the import check is an actual
post-link gate, not an assumption that linker flags were honored.

This is a direct import audit plus an execution test on the CI host. It
does not prove that all dynamic-load paths work on every Windows version or
that an arbitrary System32 directory represents a pristine installation.

Archive entries are sorted with fixed ZIP timestamps and uncompressed file
bytes. The same inputs and provenance produce identical ZIP bytes; the
packager actually creates and compares two archives before publication.
This is not a claim of bit-identical compiler outputs across separate
builds. Every payload member has its size and SHA-256 in the manifest;
the manifest does not self-hash. The final ZIP hash is printed by the script.

## Clean-extraction smoke

The script extracts into a unique temporary directory outside the build
tree after confirming the archive has the exact expected members and each
payload matches its manifest. It uses a separate clean working directory,
a PATH containing only System32, SDL dummy video/audio and software renderer
hints, and a disposable synthetic fixture.

1. Run packaged `reluva --hash` and verify the fixture MD5 output.
2. Run packaged `reluva-tool hexdump` and verify known bytes.
3. Run packaged `reluva --config <missing temporary INI> m521-missing-target`.
   Require normal SDL initialization followed by the expected unknown-target
   diagnostic and nonzero status; the temporary settings file must not be
   created. This checks the real app startup and dispatch failure, not
   interactive ImGui.
4. Run packaged `reluva_sdl_smoke` and require successful M520 summary and
   exit status. Each subprocess has a 30-second timeout.
5. Publish the archive only after all checks pass; a failed build/smoke does
   not replace a previously verified ZIP. Temporary extraction files are
   removed.

The application smoke uses a genuinely distinct config and deliberately
does not launch an interactive session; actual GUI and physical audio
verification remain manual.

## Tests and CI

Locally, eight portable Python unit tests passed, using authored PE headers,
synthetic license/executable placeholder bytes and temporary ZIPs. They
exercise normal and delay imports, malformed PE rejection, dependency
policy, deterministic ZIP bytes, exact allowlist, duplicate/traversal
member rejection, and hash failure before extraction. Workflow YAML parsed:
the existing three runner jobs remain; the Windows job runs the existing
Debug full tests and isolated common tests before new packaging steps.

CMake/MSVC and a Windows runtime are unavailable locally; the Release
link, actual PE imports, built archive and clean executable launches are
pending Windows CI. No locally created synthetic ZIP is a deliverable.
No new CTest registration: expected **119 CTest executions**, plus eight
packager unit tests and the Release packaging/smoke gate. The existing
Windows job uploads `reluva-windows-x64-dev` only on success. GitHub may
wrap the ZIP as an Actions artifact; extract the inner verified ZIP.

## Operator handoff

After CI succeeds, download/extract the package into a new local directory.
From the extracted folder:

```powershell
Get-Content .\manifest.json
$profile = Join-Path $PWD 'operator test.ini'
& .\reluva.exe --config $profile
# Run Testbed, return, repeat, and quit.
& .\reluva.exe --config $profile testbed
# Return via Esc or Ctrl+F5, or close the window.
& .\reluva-tool.exe --help
```

The tool prints usage with exit code 2 when invoked without a supported
command; this is expected. Do not copy original data into the archive.
Use the M518/M519/M520 checklists for independent native verification.
A successful CI package is a development artifact, not an original-game
playability or production-release acceptance claim.

**Next proposed:** M522 — phase acceptance review, including actual
package CI, outstanding operator checks and next independently useful work.
