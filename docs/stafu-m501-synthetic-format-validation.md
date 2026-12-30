# STAFU M501 — Independent synthetic format validation

## Objective and scope

M500 closed the diagnostic graph-optimization phase. M501 establishes a small, deliberately invented format and an independently specified test suite to exercise bit-oriented parsing fundamentals. It does not interpret SPR/MOCS payloads, reproduce a game format, use executable code from the original game, or consume original resource bytes. It is not a production decoder or an engine integration.

## Synthetic format contract (SYN1)

The format is defined solely for this test. All offsets in the following header are byte offsets, zero-based.

| Offset | Size | Meaning |
|---|---:|---|
| 0 | 4 | ASCII `SYN1` magic |
| 4 | 1 | Packing order: 0 = MSB-first within a physical byte, 1 = LSB-first |
| 5 | 1 | Number of records, 0 through 32 |
| 6 | 2 | Logical payload length in bits, big-endian, at most 576 |
| 8 | ceil(bits / 8) | Logical records followed by zero-valued physical padding |

Each record consists of a three-bit label (0–7), followed by a bounded variable-length unsigned integer. The integer is encoded as `k` zero bits, one delimiter bit, and `k` suffix bits, for `k` from 0 to 7 inclusive. Its value is `2^k - 1 + suffix`, so the representable range is 0–254. This is an invented container using a conventional unary-length integer coding exercise. Each record occupies 4–18 logical bits. A zero-record container has zero logical bits. The exact declared number of records must consume the entire logical payload, and no extra physical bytes are allowed. Unused positions in the last byte must be zero. In both orders, the first consumed logical bit is treated as the most significant bit of the field value; the flag changes only physical packing.

The cursor accepts widths 0–32 and enforces the logical bit limit, even when more physical bits remain. A failed fixed-width or variable-length read leaves the cursor unchanged. The container parser never returns a partial record list on a format error. Error categories distinguish unsupported flags/limits, short header, short payload, trailing bytes, invalid logical bounds, nonzero padding, overlong unary prefix, truncated field, and unconsumed logical bits.

## Independent test approach

- Hand-specified binary known-answer containers check both packing orders; additional known-answer logical streams check full records independently of the fixture generator.
- The test-only serializer uses binary strings and chunk reversal rather than the cursor's bit arithmetic. Exhaustive short-word acceptance uses a separate table of valid record words rather than parser output as its oracle.
- Every eight-bit value is tested at every legal start/end boundary, in both packing orders. Each resulting end-of-stream read is tested for cursor preservation.
- Seeded cross-byte tests cover widths 0–32 and the available initial offsets; seeded sequence tests cover multiple records. All labels and every representable integer value are exercised in both orders.
- Container tests cover physical truncation, every logical prefix of a known-answer container, invalid headers/counts/lengths, all seven padding boundaries and every unused bit at each boundary, overlong codes, extra logical bits and trailing physical bytes.

## Executed results

```text
M501_COUNT kind=atomicTruncations count=23040
M501_COUNT kind=byteSlices count=23040
M501_COUNT kind=crossByteSlices count=4000
M501_COUNT kind=knownAnswers count=5
M501_COUNT kind=logicalTruncations count=60
M501_COUNT kind=malformedContainers count=104
M501_COUNT kind=readerRejects count=17
M501_COUNT kind=shortWordsAccepted count=496
M501_COUNT kind=shortWordsRejected count=15886
M501_COUNT kind=validContainers count=5212
M501_SUMMARY tests=9 failures=0 errors=0 checks=PASS syntheticOnly=1 decoderConfirmed=0
```

All nine test methods completed successfully on Python 3.12.16; Python bytecode compilation also passed. A second run with Python optimization enabled (`-O`) returned identical counters and PASS. Counts are individual test-case categories, not independent real-world samples. This includes 16,382 exhaustive bit words across both packing orders for one-record inputs of length 0–12. The exhaustive byte suite covers every legal slice of every byte. The other cross-byte/multi-record cases are representative or deterministic seeded tests, not exhaustive proofs over all possible streams. The fixture writer and parser share the written SYN1 specification; the tests establish conformance to that specification, not validation of any original resource format.

## Reproduction

From the repository root with Python 3.9 or later:

```sh
python scripts/stafu-m501-synthetic-format-validation.py --selftest
```

The script uses only the Python standard library. No game installation, M472 report, network access or additional package is required. A nonzero exit status indicates a test failure.

## Disposition

M501 is complete as a synthetic validation milestone. Keep the fixture contract and expected results separate from any future interpretation of external formats. A useful follow-up would be to exercise a separately implemented, generic bounded reader against the same synthetic corpus (including differential and mutation testing), before considering production integration. This milestone changes no production engine code; no C++ build, CTest suite, or game runtime test was run. Decoder confirmation remains zero.
