# STAFU M508 — resource access failure handling

## Baseline and scope

M507 is accepted: follow-up CI run [52799233142](https://github.com/Eldricos/Reluva2D/actions/runs/52799233142) for commit `8800bb35783356efb47024d046830b4093708b17` passed the Windows full suite (108/108), isolated Linux synthetic reader (3/3), and isolated Linux managed import (1/1). M508 targets generic ZIP and resource lookup behavior in the existing project-owned code, using only newly authored synthetic archives and temporary files. No original assets, game-specific format inference or runtime behavior is introduced.

## Findings and changes

New regression assertions initially failed in both existing suites:

- ZIP read accepted inconsistent local-header CRC, compressed-size and uncompressed-size fields when the central record and payload were otherwise valid. For entries without general-purpose bit 3, require those local values to agree with the central directory. For bit-3 entries, retain support for deferred fields; the central record, data length, and decoded CRC still govern validation. The descriptor bytes themselves are not validated by this change.
- Resource manager open could expose the main archive after failing to open a present but corrupt second archive. Parse into temporary archive objects and publish the entire source set only after successful open; every ordinary failed open leaves no accessible source, consistently with existing reset-on-open semantics.
- A successful loose-file read did not clear the caller's previous error. Clear it on success, and check the allocation size against the addressable size type in addition to the existing requested limit and stream-size bound.

The public API, ASCII case-insensitive lookup, lookup precedence, missing-archive policy, default read limit, supported ZIP compression methods and existing CTest registrations remain unchanged. Ordinary failed reads clear the output, and success clears the error. No implicit fallback from a selected higher-priority resource to a lower-priority copy is added.

## Regression coverage

Extend the existing `stafu_zip` and `stafu_resources` test executables rather than duplicating their CTest registrations.

ZIP tests cover malformed EOCD, disk/count and ZIP64 fields, oversized central-directory declaration, truncated central record, trailing directory bytes, invalid local offset, local method/name mismatch, encryption and unsupported methods, stored-size disagreement, local CRC/size disagreement, compressed-region bounds, exact and one-less read limits, removal/truncation after indexing, truncated and trailing DEFLATE data, output-size overrun, exact 64 KiB output, bit-3 descriptor-bearing valid fixture, zero-byte reads, failure-output clearing and successful reopen/recovery.

Resource tests cover successful and failed reopen, a valid main archive followed by a malformed secondary archive, no partial publication, missing versus malformed present archive, exact/one-less read limits for loose and archived files, zero-byte loose files, stale error clearing, unsafe flat names, and no fallback on a selected loose file that exceeds its limit. Existing read, CRC and precedence tests remain.

## Local validation

Both native GCC C++17 suites passed with `-O2 -Wall -Wextra -Wpedantic -Werror` and the environment's zlib:

```text
M508_SUMMARY suite=zip checks=156 failures=0 syntheticOnly=1
M508_SUMMARY suite=resources checks=52 failures=0 syntheticOnly=1
```

Both suites also passed AddressSanitizer and UndefinedBehaviorSanitizer with the same assertion counts; leak detection was disabled due to the local environment limitation. These are assertion counts, not new CTest registrations. Reproduce from the repository root on a system with GCC and zlib headers/library:

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Isrc \
    src/engines/stafu/zip_archive.cpp tests/test_stafu_zip.cpp -lz -o m508-zip
./m508-zip
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror -Isrc \
    src/engines/stafu/zip_archive.cpp src/engines/stafu/resource_manager.cpp \
    tests/test_stafu_resources.cpp -lz -o m508-resources
./m508-resources
```

## Acceptance boundaries

This is targeted regression coverage, not exhaustive ZIP conformance, a hardened concurrent filesystem sandbox, a guarantee against allocation failure, or a claim of compatibility with original game data. The reader retains its existing limits and lack of ZIP64, multi-disk and encrypted entry support. The tests do not change existing path/link policies or verify data-descriptor contents. No local MSVC or CMake/CTest executable was available; full Windows CI and the existing Linux jobs must pass before M508 acceptance. Expected counts remain 108 Windows, 3 isolated synthetic Linux and 1 isolated managed-import Linux.
