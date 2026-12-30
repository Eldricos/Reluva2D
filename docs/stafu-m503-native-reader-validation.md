# STAFU M503 — Native C++ bitstream reader and cross-language validation

## Scope

M503 implements a standalone C++17 bounded reader for original synthetic test fixtures. It reuses the invented SYN1 contract in M501 and the two Python implementations and deterministic corpus in M502. No original assets, game file inputs, executable code or hypotheses about external formats are used. No production engine or CMake/CTest configuration was changed.

## Implementation

The generic header `scripts/stafu-m503-native-reader/bit_reader.hpp` owns byte storage, accepts an explicit logical bit length and packing order, and exposes cursor position, remaining length, fixed-width reads (0–32 bits), and the bounded unary-length integer exercise. Unlike M501's per-bit reader and M502's whole-buffer window, the C++ reader extracts fragments of at most one physical byte per iteration. LSB-packed bytes are normalized locally. Each individual shift is at most eight bits, including when a 32-bit value is read. The input limit check avoids `size * 8` overflow by using quotient/remainder checks; read checks use `width <= limit - cursor` rather than adding an unvalidated width. The reader commits the cursor only after a complete successful operation. Rejected widths, truncated fixed/variable fields and overlong prefixes preserve the cursor.

`native_test.cpp` contains a standalone synthetic container parser and private test protocol. It checks the SYN1 magic, flags, record and payload limits, exact physical length, logical record bounds, zero padding and complete logical consumption. The synthetic container is capped at 32 records / 576 logical bits. The generic header owns whatever byte vector is passed to it; it does not impose a production resource allocation limit or implement streaming, and the test protocol is not a production interface.

## Cross-language protocol

- The harness inherits the M502 differential corpus. Each comparison must first agree between the two Python readers; the native executable receives only the input request, not the expected response.
- The reader is initialized once per case and persists across the subsequent read/code requests. Every response is matched for success/error category, value, cursor and remaining length. Constructors and container parses have their own comparison responses. A failure identifies the response index, expected/actual response and recent synthetic requests.
- M502's full corpus is reproduced, with three explicit native constructor rejection comparisons, five literal/known-answer regression containers and all 60 logical prefix truncations from M501 added. Corpus generation has explicit count checks to prevent silent omission.
- The standalone native self-test separately exercises empty streams, a maximum `size_t` logical limit on tiny storage, invalid order, unaligned 32-bit reads, invalid widths and transactional code rejection. Its `checks` count groups related assertions.
- A malformed mutation may still constitute a valid SYN1 container; matching acceptance and exact records is correct in that case. Neither implementation agreement nor the bounded exhaustive subsets establish independent format evidence or prove correctness for every stream.

## Executed results

GCC 14.2.0 (Linux), C++17, `-O2`, strict warnings including conversion warnings treated as errors. Python 3.12.16. The native self-test and all eight corpus methods passed. Python bytecode compilation passed.

```text
M503_NATIVE_SELFTEST checks=21 status=PASS
M503_COUNT kind=constructorRejects count=3
M503_COUNT kind=containers count=44663
M503_COUNT kind=readerOperations count=206808
M503_COUNT kind=readerStarts count=63884
M503_COUNT kind=atomicFailures count=46147
M503_COUNT kind=containerAccepted count=8129
M503_COUNT kind=containerRejected count=36534
M503_COUNT kind=literalRegressions count=5
M503_COUNT kind=logicalTruncations count=60
M503_ERROR code=count_bit_bounds matched=107
M503_ERROR code=flags matched=3337
M503_ERROR code=magic matched=4872
M503_ERROR code=padding matched=188
M503_ERROR code=payload_limit matched=432
M503_ERROR code=prefix_limit matched=1644
M503_ERROR code=record_limit matched=332
M503_ERROR code=short_header matched=411
M503_ERROR code=short_payload matched=477
M503_ERROR code=trailing_bytes matched=765
M503_ERROR code=truncated_field matched=1760
M503_ERROR code=unconsumed_bits matched=22209
M503_SUMMARY corpusTests=8 matchedResponses=315358 mismatches=0 checks=PASS syntheticOnly=1 decoderConfirmed=0
```

315,358 responses consist of 63,884 successful reader initializations, three rejected constructors, 206,808 reader operations, and 44,663 complete container comparisons. Failed-read atomicity checks and the five literal / 60 logical-truncation cases are subsets of these counts, not additional responses. All twelve container rejection categories were exercised. No discrepancy was discovered, so no discrepancy-specific fixture was necessary.

The full corpus was also run with GCC AddressSanitizer and UndefinedBehaviorSanitizer (`-O1 -g -fsanitize=address,undefined -fno-omit-frame-pointer`, halt-on-error enabled). Both reported no errors with identical counters. LeakSanitizer initially failed because the environment does not support its ptrace-dependent leak detection; `ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` was required for the successful run. Leak detection is therefore **not verified**. MSVC, CTest, and engine runtime tests have not been run in this environment.

## Reproduction

Run from the repository root. Linux (verified):

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Werror \
    scripts/stafu-m503-native-reader/native_test.cpp -o m503-native-test
./m503-native-test --selftest
python scripts/stafu-m503-native-reader-validation.py --exe ./m503-native-test
```

Windows (suggested, not executed here; VS2022 Developer Command Prompt):

```bat
cl /nologo /std:c++17 /EHsc /W4 /WX /permissive- scripts\stafu-m503-native-reader\native_test.cpp /Fe:m503-native-test.exe
m503-native-test.exe --selftest
python scripts\stafu-m503-native-reader-validation.py --exe m503-native-test.exe
```

The harness requires Python 3.9+ and the adjacent M501/M502 scripts. Temporary request/response files are generated locally and removed automatically. No external dependencies or game installation are required. The executable and harness return nonzero on failure.

## Disposition

M503 is complete as a standalone native synthetic validation milestone. Preserve the tested header and corpus without promoting SYN1 into any external format specification. A separate follow-up may establish cross-platform build/CTest integration for this isolated generic reader and synthetic fixtures, with a Windows/MSVC run and explicit resource limits. No production decoder has been confirmed.
