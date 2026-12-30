# STAFU M505 — Native parser contract and resource safety

## Scope and prior acceptance

M504 CI run 52789423490 completed successfully: Windows/MSVC 106/106 tests (the prior 104 plus both synthetic tests), Linux isolated 2/2. This milestone advances only the authored SYN1 synthetic test format and generic bounded reader. No original game resources, game code, resource-format interpretation or production runtime integration is involved.

## Contract

`synthetic_parser.hpp` extracts the invented SYN1 parser from the M503 test protocol. `m505::parse` returns an all-or-nothing `Result` with a fixed 32-record array, count and structured failure. The default limits preserve the original accepted SYN1 grammar and error precedence for the existing corpus; callers may tighten but not increase the hard caps.

| Limit | Hard maximum / default |
|---|---:|
| Input bytes examined | 1,024 |
| Output records | 32 |
| Declared payload bits | 576 |
| Unary code prefix zeros | 7 |

The input budget is validated, then compared with the caller's buffer length before inspecting the header. Record and payload budgets are checked before copying payload storage or writing records. A valid SYN1 container has at most 80 total bytes (8 header + 72 payload). The generic reader retains its own 1,024-byte storage cap. No vector grows in the parser's result. The existing text-protocol adapter constructs a vector only after successful parsing (maximum 32 records). The reader validates the optional code-prefix limit before reading and commits the cursor only after the full code is accepted. Both field and container bounds are checked before accessing data.

These are bounds on examined input length, copied payload, logical values and output record count, not a global memory quota or a claim that caller-side allocation is controlled. The bounded reader still owns a copy of the payload; allocation exceptions and unexpected implementation errors are not disguised as malformed input.

### Structured failure semantics

- `invalid_limits` and `input_limit`: policy location, offset zero, no record index.
- Header/length/padding errors: zero-based container-byte offset (for short input, the first missing byte; for trailing bytes, the first unexpected byte; for field checks, the start of the field or offending byte).
- `prefix_limit` and `truncated_field`: zero-based logical payload-bit offset at the failed field's start, plus the zero-based record index. Code reads are atomic; the offset is not a claimed position of the invalid bit inside that field.
- `unconsumed_bits`: first unconsumed payload bit, no record index.
- On failure, count is zero and all 32 output slots are zero, including when earlier records parsed correctly. On success, the count and record array contain only the committed records, and unused entries are zero. The native adapter converts errors to the original string codes solely for M503 protocol compatibility.

## Tests

`contract_test.cpp` exercises exact expected error categories/locations for malformed headers, lengths, padding, code prefixes, truncated fields and trailing logical bits. It verifies transactional rejection after one or more completed records. The maximum fixture contains 32 records, 576 logical bits and 80 total bytes. Each input-budget setting from 0–80, record setting 0–32, and payload setting 0–576 is exercised against this fixture, in both packing orders. Every 0–254 value is tested against every allowed prefix length (0–7) in both orders. Zero budgets, above-cap settings and direct invalid prefix configuration are tested separately.

Adversarial inputs include exhaustive replacement of each header byte of the maximum fixture, individual bit flips over that fixture, every physical truncation, and 2,000 seeded arbitrary byte vectors per packing-order run (half attempt a valid magic when long enough). Adversarial tests verify result invariants, not an independent expected classification of every mutation. Some mutations are legitimately accepted. Exact expectations and the existing two-reference differential corpus supplement these invariant checks.

## Local results

GCC 14.2.0, strict C++17 compilation with `-Werror` and conversion warnings enabled; Python 3.12.16.

```text
M505_SUMMARY parserCases=15060 accepted=1670 rejected=13390 directReaderChecks=1 checks=PASS syntheticOnly=1 decoderConfirmed=0
M503_NATIVE_SELFTEST checks=32 status=PASS
M503_SUMMARY corpusTests=8 matchedResponses=315358 mismatches=0 checks=PASS syntheticOnly=1 decoderConfirmed=0
```

The M504 and M505 M503 output counters (including rejection codes) are identical. The new contract test also passed under AddressSanitizer and UndefinedBehaviorSanitizer. As in M503–504, leak detection was disabled because of the local execution environment limitation. No local CMake/CTest or MSVC executable is available; hosted CI must confirm registration and native compilation on Windows. The test counts are generated synthetic cases, not independent evidence about game formats.

## CTest registration and reproduction

`stafu_synthetic_parser_contract` is a new standalone test executable from the same subdirectory, with C++17 and the existing synthetic warning configuration. M504's reader tests, workflow and root engine configuration remain unchanged. With Python enabled, the full Windows suite is expected to contain 107 tests; the Linux isolated suite, three. Python-disabled configurations still register the two native tests.

```sh
cmake -S scripts/stafu-m503-native-reader -B build-synthetic -DCMAKE_BUILD_TYPE=Release -DRELUVA_STAFU_SYNTHETIC_DIFFERENTIAL=ON
cmake --build build-synthetic --parallel 2
ctest --test-dir build-synthetic --output-on-failure
```

Visual Studio 2022 uses the existing M504 configure/build/test commands (`-G "Visual Studio 17 2022" -A x64`, `--config Debug`, `-C Debug`). No engine tests are removed or skipped by this change. For a direct dependency-free test where CMake is unavailable:

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Werror scripts/stafu-m503-native-reader/contract_test.cpp -o m505-contract
./m505-contract
```

## Disposition

The isolated synthetic contract and local validation are complete. Hosted cross-platform CI acceptance remains pending. The parser is not a production engine component or evidence of any original game decoder. Future reusable parser work should have a defined independent use case rather than unbounded retesting of SYN1.
