# STAFU M507 — managed import safety and regression coverage

## Scope

M506 identified the absence of a dedicated installer-named CTest. This milestone extracts generic two-directory copy/staging/validation mechanics from the existing project-owned installer adapter and tests exclusively with authored temporary files. No release-specific extraction recipe, original resources, original installer behavior, or game runtime is introduced or reconstructed. The M506 documentation-only CI job was successful on both Windows and isolated Linux; this milestone requires its own CI acceptance.

## Changes

`src/tools/managed_import_stage.h/.cpp` implements a generic service with a request (primary, secondary, destination, reserved secondary child), caller-provided read-only validation callbacks, an optional deterministic copy cancellation/fault seam, and structured result status, message, counts and staging ownership indicator. The existing `stafu_install_stage.cpp` now delegates to it, supplying its existing source recognition and staged validation; it retains the same `cd` child and `.stafu-staging` sibling suffix, return-code conventions, and no launcher configuration change. The release-specific extraction/validation implementation is unchanged.

Safety rules:

- Reject empty, parent-traversal, embedded-NUL and invalid child paths; on Windows also reject drive-relative/root-relative, device-namespace, stream, trailing-dot/space and common reserved-device spellings. Validate existing source/destination-parent directories and reject symlinks throughout the supplied ancestor paths, including Windows reparse points. Canonicalise existing roots only after these checks; reject overlapping source, destination and staging roots using platform-appropriate component comparisons.
- Reject existing destination/staging entries, including dangling links, or inaccessible entry probes. Reject a primary entry colliding with the reserved secondary child. Reject linked or unsupported descendant entries in a preflight traversal before invoking the source validator. Copy traversal rechecks each entry, creates directories without overwriting, and uses `copy_file` without overwrite options. No source writes are performed. Source validators must be read-only.
- Preserve regular files, empty files and directories, and relative layout. Verify copied file contents byte-for-byte in bounded 64 KiB chunks; this replaces the previous CRC32-plus-size verification in this staging adapter, without changing any archive-level CRC policy. This checks file contents, not all attributes, timestamps, permissions or extended metadata.
- A failed source validation creates no stage; once a stage is created, copy cancellation, validation failure or publication failure retain it for inspection. Ordinary standard callback exceptions produce structured errors; allocation failures propagate. Retrying while the stage exists is refused; an operator can explicitly move it aside before retrying. The routine never deletes an existing directory or automatically resumes a partial import.
- Publish by same-filesystem **no-replace** rename (`MoveFileExW` without replace flags on Windows; Linux `renameat2` with `RENAME_NOREPLACE`). No fallback to a replacement rename is provided on unsupported platforms/filesystems. A destination created between preflight and publication is not overwritten, even if empty. The stage and final path are siblings. This guarantees no-clobber publication on supported platforms but not crash durability; no `fsync` protocol is implemented.

Threat model: source and staging trees are stable, caller-controlled directories. The link/reparse checks are not a defense against adversarial concurrent intermediate-path replacements or exotic mount aliases. This is not a privileged sandbox, and the service does not impose total copy-size/entry-count quotas. It does not preserve every filesystem attribute, and reading may change access times. Only the final no-replace operation is designed to arbitrate simultaneous destination publication. Non-Windows/Linux platforms intentionally fail closed at publication. The standalone test uses generated temporary directories and removes only its own fixtures.

## Regression suite

`tests/test_managed_import_stage.cpp` checks successful copying (including zero length, nested/empty directory, binary data crossing a 64 KiB boundary) and exact source/destination content snapshots; existing destination file/empty directory; existing retained staging; overlap among roots; missing source or destination parent; invalid/reserved child; source-validation failure or exception; missing validator; deterministic copy interruption and callback exception; validation failure or exception; empty and nonempty destination collisions introduced before publication; explicit retained-stage recovery and retry; root, ancestor, descendant and dangling destination/staging symbolic links. Win32-specific path and case-insensitive overlap tests are conditional. Link creation may require Windows privileges; skipped cases are counted explicitly, not treated as executed passes. The synthetic cancellation/exception seam exercises deterministic failure paths instead of relying on OS permission settings or killing a process. No actual process-crash recovery, unreadable-permissions matrix, hostile concurrent race or cross-filesystem publication is claimed.

## Local validation

GCC 14.2.0, strict C++17 warnings including conversions treated as errors; adapter compiled separately in C++20 against the repository's existing source-detection header. Both ordinary and AddressSanitizer/UndefinedBehaviorSanitizer native suite executions:

```text
M507_SUMMARY cases=33 skippedLinkCases=0 checks=PASS syntheticOnly=1
```

The five link-related cases ran on Linux. The Windows-specific cases are not part of this local count. Leak detection remains disabled because of the local environment limitation. YAML parsing and exact preservation of the two existing CI job definitions passed. Local CMake/CTest and MSVC are unavailable, so production linking/full integration and Windows validation are pending hosted CI.

## CTest and reproduction

The new root test `stafu_managed_import_safety` links the same generic static library used by both existing launcher and developer-tool targets. No existing registrations are removed. With Python available, the full Windows suite is expected to have **108 tests** (107 existing plus one new), and the existing Linux synthetic-reader suite remains **3 tests**. A separate dependency-free Linux managed-import job executes **1 CTest**, without SDL, ImGui, zlib, game assets, or Python. This does not establish a full Linux engine build.

Verified local command (standalone direct build):

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Werror -Isrc \
    src/tools/managed_import_stage.cpp tests/test_managed_import_stage.cpp -o m507-managed-import
./m507-managed-import
```

Hosted/standalone CMake:

```sh
cmake -S tests/managed-import -B build-managed-import -DCMAKE_BUILD_TYPE=Release
cmake --build build-managed-import --parallel 2
ctest --test-dir build-managed-import --output-on-failure
```

On Windows use the usual Visual Studio 2022 generator, `--config Debug` and `ctest -C Debug`. The full branch CI keeps its existing Windows complete-suite and isolated synthetic test steps.

## Disposition

Implementation and local synthetic safety validation complete; cross-platform CI acceptance pending. No claim is made about original installer behavior, reference-release install success, game runtime playability, or resource decoding. The generic service is a bounded-scope improvement to existing managed directory handling. A practical later checkpoint should inspect the existing ZIP/resource tests before adding only distinct generic failure-handling coverage, rather than repeat format inference.


## Hosted CI follow-up

Initial hosted run `52797334171`: both isolated Linux jobs passed; Windows built successfully and passed 107/108 CTests. The new managed-import test reached 21 completed cases, then the test harness's post-rejection `symlink_status(NUL.txt)` threw a Windows invalid-parameter filesystem exception. The importer had already returned the expected invalid-path status. This is a test-oracle failure, not evidence of an importer failure.

The follow-up changes only tests and this record. Invalid destination cases now snapshot the legal fixture root before and after the call and verify zero copied files, no staging path/ownership, and no source-validator invocation. They no longer probe invalid or aliased destination spellings. The parent-traversal case exercises the same helper on Linux; the trailing-dot and reserved-device cases exercise it on Windows. Full Windows CI acceptance remains pending until the follow-up run finishes.
