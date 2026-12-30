# STAFU M513 — isolated common-library regression build

Baseline: M512 commit `13836aa2c3d02094362bb4717215926fa618373e` on `feature/stafu-engine`. [M512 CI](https://github.com/Eldricos/Reluva2D/actions/runs/52836682053) passed Windows 109/109, Linux synthetic reader 3/3 and Linux managed import 1/1. M512 automated acceptance is complete; manual launcher persistence verification remains outstanding.

## Build contract

The root CMake entry point now accepts `RELUVA_COMMON_ONLY=ON` (default OFF). This mode configures only C++20, the existing `reluva_warnings` interface and `reluva_common` static library. With the existing default `RELUVA_BUILD_TESTS=ON`, it builds `reluva_tests` and registers CTest `common`. The same declarations, production sources, include paths, compiler warnings and test source are used in both modes. There is no second implementation or copied fixture suite. With tests off it builds only the common library.

The isolated configure returns before FetchContent, SDL3 discovery, Dear ImGui, managed-import, engine, tool, backend, Python and synthetic reader setup. No game resources, dependency download or dependency cache is needed. CMake 3.24+ and a C++20 compiler/build tool are required. Use a separate fresh binary directory; do not reuse a full build cache. The default build still enables both C and C++, uses the original dependencies and includes every original target/test. No production code changes.

## Local use

Windows (Visual Studio 2022 developer environment):

```powershell
cmake -S . -B build-common -G "Visual Studio 17 2022" -A x64 -DRELUVA_COMMON_ONLY=ON -DRELUVA_BUILD_TESTS=ON
cmake --build build-common --config Debug --parallel 4
ctest --test-dir build-common -C Debug --no-tests=error --output-on-failure
```

Linux:

```bash
cmake -S . -B build-common -DCMAKE_BUILD_TYPE=Release -DRELUVA_COMMON_ONLY=ON -DRELUVA_BUILD_TESTS=ON
cmake --build build-common --parallel 2
ctest --test-dir build-common --no-tests=error --output-on-failure
```

The expected CTest result is 1/1; the single common test executes the existing MD5, filesystem/detection, text, configuration and M512 persistence/fault-injection regression checks. For library-only use, configure a new directory with `-DRELUVA_BUILD_TESTS=OFF`.

## CI and coverage

Keep the existing three jobs and their test reports. Append an independent common configure/build/test to the full Windows job and to the Linux managed-import job, each using a separate fresh build directory and JUnit artifact. These run after the respective existing tests (a preceding failure already fails that job). No new runner job, checkout, Python setup or full dependency build. The synthetic reader job is unchanged. Each isolated CTest fails if no tests are registered. Expect:

| CI suite | Expected registrations |
|---|---:|
| Full Windows | 109 |
| Windows isolated common | 1 |
| Linux isolated synthetic reader | 3 |
| Linux isolated managed import | 1 |
| Linux isolated common | 1 |
| Total executed CTest registrations | 115 |

The two additional executions exercise the same common suite, not two new unique tests. New timing and actual counts will be recorded from CI rather than estimated. M513 does not establish a full Linux runtime build.

## Verification and gate

Local Linux: compiled the actual five common sources plus `tests/test_common.cpp` using g++ C++20, -O2 -Wall -Wextra -Wpedantic -Werror; executable reported "All tests passed" (including the M512 tests). Static comparison confirmed all 105 root test names retain their order and all root library/executable target names are preserved; the original two standalone subdirectories remain. CI workflow parsed successfully and still has exactly three jobs. CMake/CTest and MSVC are unavailable in the local execution environment, so the actual isolated CMake configure/build/CTest on both platforms and unchanged full Windows baseline are pending CI, not claimed as locally verified. Acceptance requires all five suites to pass, with separate isolated common test reports.

Next: M514 — deterministic flat-file resource lookup policy, focused on generic deterministic resolution, distinct lookup outcomes and synthetic fixtures (no new game content/format implementation).
