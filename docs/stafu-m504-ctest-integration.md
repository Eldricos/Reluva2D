# STAFU M504 — Cross-platform build and CTest integration

## Scope

This milestone integrates M503's generic reader and originally authored SYN1 corpus into the repository's regular test infrastructure without introducing a production decoder or consuming game resources. It supersedes M503's allocation-policy limitation while retaining the same test contract for inputs inside the cap.

## Build integration

- The root `CMakeLists.txt` adds one subdirectory inside the existing `RELUVA_BUILD_TESTS` guard. All 104 pre-existing `add_test` registrations are unchanged. No engine or tool target, dependency, test command, or runtime implementation was removed or replaced.
- `scripts/stafu-m503-native-reader/CMakeLists.txt` can be used as either a subdirectory or a standalone CMake 3.24+ project. It builds `reluva_stafu_synthetic_reader_tests` with C++17, no extensions, and compiler-appropriate warnings. It has no SDL, ImGui, zlib, or engine dependency. In standalone mode `BUILD_TESTING=OFF` omits it.
- `stafu_synthetic_reader_native` always registers when enabled; `stafu_synthetic_reader_differential` uses Python 3.9+ and the exact target executable path for multi-configuration builds. Both tests carry `stafu` and `synthetic` labels and have timeouts. No fixtures are persisted in the repository; the differential script generates them in a temporary folder.
- Cache setting `RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL` defaults to `AUTO` (omit differential test, with a configure message, if Python is not found). `ON` requires a suitable Python interpreter and fails configuration if missing; `OFF` registers only the native test. Therefore a full configure has 106 tests when Python testing is enabled, or 105 when disabled/unavailable. The prior 104 tests remain in either case.

## CI integration

The existing Windows 2022 job retains its full build, CTest command, report upload and triggers. Python 3.12 is installed explicitly and the new differential mode is set to `ON`. A separate Ubuntu job builds the dependency-free subproject and tests only the synthetic reader with Python explicitly required, uploading its own JUnit report. This Linux job is not a substitute for full engine testing on Windows. Static YAML parsing and comparison of the existing Windows build/test/upload steps passed; actual GitHub-hosted builds are the verification gate.

## Allocation policy

The test reader now has an explicit `max_storage_bytes` of 1,024 bytes (8,192 physical bits). Its constructor takes a const reference to the caller's byte vector, validates the order, storage size, and logical bound before copying to owned storage, and rejects oversize input with `storage_limit`. This is a cap on the reader's owned input length, not a guarantee about caller-side allocation, allocator overhead or total process memory. No use of `size * 8` is needed to validate the logical bound. The SYN1 container continues to limit records to 32 and payloads to 576 bits, smaller than the generic reader cap. The private test protocol retains its matching hex-length cap. Neither the Python contract nor the M503 comparison corpus is changed.

New native-only regressions exercise the exact cap in both orders, ownership after caller mutation, consumption to the exact last bit, cursor preservation on a further read, logical length one above the cap, rejection of over-cap input even with zero logical bits, and invalid-order precedence. These tests do not claim that the generic reader is suitable for production memory management or streaming.

## Local verification

GCC 14.2.0, Python 3.12.16, Linux, strict C++17 warnings treated as errors:

```text
M503_NATIVE_SELFTEST checks=32 status=PASS
M503_COUNT kind=constructorRejects count=3
M503_COUNT kind=containers count=44663
M503_COUNT kind=readerOperations count=206808
M503_COUNT kind=readerStarts count=63884
M503_COUNT kind=atomicFailures count=46147
M503_COUNT kind=containerAccepted count=8129
M503_COUNT kind=containerRejected count=36534
M503_COUNT kind=literalRegressions count=5
M503_COUNT kind=logicalTruncations count=60
M503_SUMMARY corpusTests=8 matchedResponses=315358 mismatches=0 checks=PASS syntheticOnly=1 decoderConfirmed=0
```

The native checks increased from 21 to 32. The full 315,358-response differential corpus retained exactly the M503 counts, errors and PASS result, and all eight Python corpus methods passed. The native self-test also passed with AddressSanitizer/UndefinedBehaviorSanitizer enabled; leak detection remains disabled because of the environment limitation documented in M503. Python bytecode compilation passed. No CMake/CTest executable or MSVC toolchain is available in the local research environment. Thus the full Windows test run, actual CMake registration, and isolated Linux CTest execution are pending hosted CI verification, not reported as local passes.

## Reproduction and expected tests

Standalone, dependency-free Linux:

```sh
cmake -S scripts/stafu-m503-native-reader -B build-synthetic -DCMAKE_BUILD_TYPE=Release -DRELUVA_STAFU_SYNTHETIC_DIFFERENTIAL=ON
cmake --build build-synthetic --parallel 2
ctest --test-dir build-synthetic --output-on-failure
```

Standalone Windows (Visual Studio 2022 Developer Command Prompt):

```bat
cmake -S scripts/stafu-m503-native-reader -B build-synthetic -G "Visual Studio 17 2022" -A x64 -DRELUVA_STAFU_SYNTHETIC_DIFFERENTIAL=ON
cmake --build build-synthetic --config Debug
ctest --test-dir build-synthetic -C Debug --output-on-failure
```

Full existing Windows build: configure root with `RELUVA_BUILD_TESTS=ON` and `RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL=ON`, then build and run the existing complete CTest suite. Expect the original 104 registrations plus the two synthetic tests. For synthetic-only selection in that full build, use `ctest --test-dir build-ci -C Debug -L synthetic --output-on-failure`; do not substitute this selection for the full CI test step.

## Disposition

Implementation and local synthetic validation are complete. Cross-platform CMake/CTest acceptance is contingent on the actual Windows and Linux CI results. The reader remains isolated in the synthetic test area. No production decoder or original format mapping is established.
