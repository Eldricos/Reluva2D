# STAFU M502 — Independent reader implementation and differential validation

## Scope

This milestone follows M501 and uses its deliberately invented SYN1 specification and generated fixtures only. It does not interpret original game payloads, use original executable code, or confirm any external resource format. M501 remains unchanged. Both implementations are Python research implementations, not production code.

## Implementation distinction

M501 reads one bit at a time using byte indices and shifts; its bounded variable-length read advances through the prefix and rolls back on failure. M502 instead normalizes LSB-packed bytes with a byte-reversal table, uses an integer window with a logical cursor, and extracts a field in a single mask/shift operation. For variable-length codes, it looks ahead by at most eight logical bits, finds the leading delimiter via integer bit length, checks that the entire code fits, and commits cursor movement only on success. The M502 container parser uses independent header unpacking, size validation and normalized padding checks. Error types and record representations are converted only by the test harness for compatibility with the existing M501 suite. The same SYN1 contract and error precedence are intentionally used by both implementations.

The integer window loads the complete supplied byte array; SYN1 bounds the container to 72 payload bytes. This is not intended as a streaming or unbounded production reader, and this milestone does not benchmark performance.

## Verification protocol

1. Replay all nine M501 test methods against the original and alternate implementations with identical deterministic inputs. Require both to pass and compare case counters.
2. For the differential checks, compare every operation's return value or exact error category, cursor position and remaining length, also requiring both cursors to remain unchanged on rejected operations.
3. Test every legal one-byte logical boundary in both orders, all logical code words of length 0–12 with starting offsets 0 and 7, and all 255 valid code values at all eight starting bit offsets. Short-code buffers contain nonzero sentinel bits outside the logical limit. Use seeded mixed-operation sequences with valid and invalid widths and logical ends.
4. Compare exact accepted record sequences or rejection categories for all one-record logical words of length 0–12, plus valid and deliberately altered containers. For six fixture shapes in both packing orders, flip every individual bit, delete each individual byte, and insert 0x00 and 0xff at every byte boundary. Seeded cases include valid records, multi-byte mutations, arbitrary physical bytes and structurally plausible arbitrary logical payloads.
5. The differential assertion includes the operation/context or the complete synthetic input in its failure message. Mutations are not assumed to be invalid: some remain valid containers and must be accepted identically. A difference would require a minimized synthetic regression case before a subsequent fix; none was observed in this run.

## Executed results

```text
M502_REPLAY referenceTests=9 alternateTests=9 counterMatch=1 status=PASS
M502_COUNT kind=atomicFailures count=46147
M502_COUNT kind=bitFlips count=3040
M502_COUNT kind=byteBoundaryReads count=69120
M502_COUNT kind=byteDeletions count=380
M502_COUNT kind=byteInsertions count=784
M502_COUNT kind=codeSetupReads count=36844
M502_COUNT kind=constructorRejects count=3
M502_COUNT kind=containerAccepted count=8124
M502_COUNT kind=containerRejected count=36474
M502_COUNT kind=mutationSeeds count=12
M502_COUNT kind=randomLogicalContainers count=6000
M502_COUNT kind=randomMutations count=6000
M502_COUNT kind=randomRawContainers count=6000
M502_COUNT kind=randomValidContainers count=6000
M502_COUNT kind=sequenceOperations count=64000
M502_COUNT kind=shortCodeWords count=32764
M502_COUNT kind=shortContainers count=16382
M502_COUNT kind=validCodeWords count=4080
M502_ERROR code=count_bit_bounds matched=83
M502_ERROR code=flags matched=3337
M502_ERROR code=magic matched=4872
M502_ERROR code=padding matched=188
M502_ERROR code=payload_limit matched=432
M502_ERROR code=prefix_limit matched=1644
M502_ERROR code=record_limit matched=332
M502_ERROR code=short_header matched=411
M502_ERROR code=short_payload matched=477
M502_ERROR code=trailing_bytes matched=765
M502_ERROR code=truncated_field matched=1724
M502_ERROR code=unconsumed_bits matched=22209
M502_SUMMARY differentialTests=6 failures=0 errors=0 checks=PASS syntheticOnly=1 decoderConfirmed=0
```

- 206,808 differential reader operations, plus three constructor rejection comparisons; 46,147 of those operations are rejected and checked for atomic cursor behavior (a subset, not an additional count).
- 44,598 differential container comparisons: 8,124 accepted and 36,474 rejected, with agreement on records or rejection category. All twelve container error categories were exercised. The mutation counts are included in these totals.
- All 18 replay test executions and six differential test methods passed. Python bytecode compilation also passed. A second run under optimized Python (`-O`) reproduced the same counters and PASS result.

These are conformance/differential observations on a shared synthetic specification, not independent authorship or independent real-world format evidence. Agreement does not preclude shared specification mistakes or untested inputs; the exhaustive subsets are explicitly bounded and seeded testing is not proof over all possible inputs. No engine build, CTest suite, production changes or game runtime testing was performed. Decoder confirmation remains zero.

## Reproduction

With Python 3.9+ from the repository root (tested on 3.12):

```sh
python scripts/stafu-m502-synthetic-reader-differential.py --selftest
```

The script uses only the standard library and the adjacent M501 script; no installation, binary files, reports or network access are required. A nonzero exit code indicates failure.

## Disposition

M502 is complete. Preserve both implementations and their test corpus as synthetic reference checks. A separate future milestone may introduce a generic bounded C++ bit reader using the SYN1 contract and original test fixtures, with explicit maximum sizes, overflow-safe bounds, and equivalent rejection behavior. A separate C++ test executable would enable native validation before any production integration. Any eventual external-format interpretation requires its own permitted evidence and validation; these tests do not establish such a mapping.
