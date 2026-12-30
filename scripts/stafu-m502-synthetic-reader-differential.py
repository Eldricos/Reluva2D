#!/usr/bin/env python3
"""M502: differential validation of two readers for the invented SYN1 format.

No original game files or format interpretation. The second implementation
is independent of M501's parser/reader; M501 is imported only by the tests.
"""
import argparse
from collections import Counter
import importlib.util
from pathlib import Path
import random
import struct
import sys
import unittest
from unittest.mock import patch


class WindowError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def reverse_byte(n):
    n = ((n & 0x55) << 1) | ((n >> 1) & 0x55)
    n = ((n & 0x33) << 2) | ((n >> 2) & 0x33)
    return ((n & 0x0f) << 4) | (n >> 4)


REVERSE = bytes(reverse_byte(n) for n in range(256))


class WindowReader:
    """Integer-window reader: normalize physical bytes, then mask and shift.

    All public operations use the logical bit limit. Code lookahead is local
    and cursor advancement is committed only after the entire code is valid.
    """
    def __init__(self, data, bit_length, order):
        if order not in ('msb', 'lsb'):
            raise WindowError('order')
        self.physical = len(data) * 8
        if bit_length < 0 or bit_length > self.physical:
            raise WindowError('bit_limit')
        self.limit = bit_length
        self.value = int.from_bytes(data.translate(REVERSE) if order == 'lsb' else data, 'big')
        self.pos = 0

    @property
    def remaining(self):
        return self.limit - self.pos

    def _peek(self, width):
        return (self.value >> (self.physical - self.pos - width)) & ((1 << width) - 1)

    def read(self, width):
        if width < 0 or width > 32:
            raise WindowError('width')
        if width > self.remaining:
            raise WindowError('truncated_field')
        value = self._peek(width)
        self.pos += width
        return value

    def read_code(self):
        width = min(8, self.remaining)
        prefix = self._peek(width)
        if prefix == 0:
            raise WindowError('prefix_limit' if width == 8 else 'truncated_field')
        k = width - prefix.bit_length()
        size = 2 * k + 1
        if size > self.remaining:
            raise WindowError('truncated_field')
        # The complete code's low k+1 bits are value+1.
        value = (self._peek(size) & ((1 << (k + 1)) - 1)) - 1
        self.pos += size
        return value


def parse_window(blob):
    """Independent parser for the M501-authored SYN1 contract."""
    if len(blob) < 8:
        raise WindowError('short_header')
    magic, packing, count, logical = struct.unpack_from('>4sBBH', blob)
    if magic != b'SYN1':
        raise WindowError('magic')
    if packing > 1:
        raise WindowError('flags')
    if count > 32:
        raise WindowError('record_limit')
    if logical > 576:
        raise WindowError('payload_limit')
    payload = blob[8:]
    capacity = (logical + 7) // 8
    if len(payload) < capacity:
        raise WindowError('short_payload')
    if len(payload) > capacity:
        raise WindowError('trailing_bytes')
    if not 4 * count <= logical <= 18 * count:
        raise WindowError('count_bit_bounds')
    reader = WindowReader(payload, logical, ('msb', 'lsb')[packing])
    unused = reader.physical - logical
    if reader.value % (1 << unused):
        raise WindowError('padding')
    records = []
    for _ in range(count):
        records.append((reader.read(3), reader.read_code()))
    if reader.pos != logical:
        raise WindowError('unconsumed_bits')
    return tuple(records)


# Test harness: compatibility adapters translate only types, never outcomes.
spec = importlib.util.spec_from_file_location('m501_synthetic', Path(__file__).with_name(
    'stafu-m501-synthetic-format-validation.py'))
reference = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = reference
spec.loader.exec_module(reference)


def translate_error(func, *args):
    try:
        return func(*args)
    except WindowError as exc:
        raise reference.FormatError(exc.code) from exc


class ReplayReader(WindowReader):
    def __init__(self, *args):
        translate_error(super().__init__, *args)

    def read(self, width):
        return translate_error(super().read, width)

    def read_code(self):
        return translate_error(super().read_code)


def replay_parse(blob):
    return tuple(reference.Record(*r) for r in translate_error(parse_window, blob))


def outcome(call, error_type):
    try:
        return ('ok', call())
    except error_type as exc:
        return ('error', exc.code)


class DifferentialTests(unittest.TestCase):
    counts = Counter()
    errors = Counter()

    def compare_reader(self, pair, operation, arg=None, label='reader'):
        a, b = pair
        before = a.pos, b.pos
        left = outcome(lambda: getattr(a, operation)(*(() if arg is None else (arg,))), reference.FormatError)
        right = outcome(lambda: getattr(b, operation)(*(() if arg is None else (arg,))), WindowError)
        self.assertEqual((left, a.pos, a.remaining), (right, b.pos, b.remaining),
                         (label, operation, arg, before))
        if left[0] == 'error':
            self.assertEqual((a.pos, b.pos), before)
            self.counts['atomicFailures'] += 1
        self.counts[label] += 1
        return left

    def compare_container(self, blob, label):
        left = outcome(lambda: tuple((r.label, r.value) for r in reference.parse(blob)), reference.FormatError)
        right = outcome(lambda: parse_window(blob), WindowError)
        self.assertEqual(left, right, (label, blob.hex()))
        self.counts[label] += 1
        if left[0] == 'ok':
            self.counts['containerAccepted'] += 1
        else:
            self.counts['containerRejected'] += 1
            self.errors[left[1]] += 1
        return left

    @staticmethod
    def pair(data, limit, order):
        return reference.BitReader(data, limit, order), WindowReader(data, limit, order)

    def test_every_byte_boundary(self):
        for order in ('msb', 'lsb'):
            for n in range(256):
                for limit in range(9):
                    for start in range(limit + 1):
                        pair = self.pair(bytes([n]), limit, order)
                        self.compare_reader(pair, 'read', start, 'byteBoundaryReads')
                        self.compare_reader(pair, 'read', limit - start, 'byteBoundaryReads')
                        self.compare_reader(pair, 'read', 1, 'byteBoundaryReads')

    def test_code_words(self):
        # All logical words up to 12 bits, including zero length. Offset 7
        # crosses a physical byte for most codes; trailing nonzero sentinel
        # bits beyond the logical limit must never be read.
        for order in ('msb', 'lsb'):
            for width in range(13):
                for n in range(1 << width):
                    word = format(n, f'0{width}b') if width else ''
                    for offset in (0, 7):
                        data = reference.pack_text('1' * offset + word + '11111111', order)
                        pair = self.pair(data, offset + width, order)
                        self.compare_reader(pair, 'read', offset, 'codeSetupReads')
                        self.compare_reader(pair, 'read_code', label='shortCodeWords')
        # All possible valid values, at all eight initial bit offsets.
        for order in ('msb', 'lsb'):
            for value in range(255):
                binary = format(value + 1, 'b')
                word = '0' * (len(binary) - 1) + binary
                for offset in range(8):
                    pair = self.pair(reference.pack_text('1' * offset + word, order), offset + len(word), order)
                    self.compare_reader(pair, 'read', offset, 'codeSetupReads')
                    self.assertEqual(self.compare_reader(pair, 'read_code', label='validCodeWords'), ('ok', value))

    def test_reader_sequences(self):
        rng = random.Random(502)
        for order in ('msb', 'lsb'):
            for _ in range(2000):
                data = rng.randbytes(rng.randrange(0, 81))
                pair = self.pair(data, rng.randrange(len(data)*8 + 1), order)
                for _ in range(16):
                    if rng.randrange(3) == 0:
                        self.compare_reader(pair, 'read_code', label='sequenceOperations')
                    else:
                        self.compare_reader(pair, 'read', rng.randrange(-1, 34), 'sequenceOperations')
        for order, limit in [('bad', 0), ('msb', -1), ('lsb', 9)]:
            a = outcome(lambda: reference.BitReader(b'\x00', limit, order), reference.FormatError)
            b = outcome(lambda: WindowReader(b'\x00', limit, order), WindowError)
            self.assertEqual(a, b)
            self.counts['constructorRejects'] += 1

    def test_container_short_words(self):
        for order in ('msb', 'lsb'):
            for width in range(13):
                for n in range(1 << width):
                    word = format(n, f'0{width}b') if width else ''
                    self.compare_container(reference.container(word, 1, order), 'shortContainers')

    def test_container_mutations(self):
        # Exhaust single-bit flips, byte deletions and inserted sentinel bytes
        # at every boundary of these deterministic valid fixtures.
        fixtures = [[], [(0, 0)], [(7, 254)], [(5, 0), (2, 4), (7, 254)],
                    [(i % 8, (i * 37) % 255) for i in range(32)], [(7, 254)] * 32]
        for order in ('msb', 'lsb'):
            for records in fixtures:
                blob = reference.fixture(records, order)
                self.assertEqual(self.compare_container(blob, 'mutationSeeds'), ('ok', tuple(records)))
                for i in range(len(blob)):
                    for bit in range(8):
                        mutated = blob[:i] + bytes([blob[i] ^ (1 << bit)]) + blob[i+1:]
                        self.compare_container(mutated, 'bitFlips')
                    self.compare_container(blob[:i] + blob[i+1:], 'byteDeletions')
                for i in range(len(blob) + 1):
                    for byte in (b'\x00', b'\xff'):
                        self.compare_container(blob[:i] + byte + blob[i:], 'byteInsertions')

    def test_seeded_containers(self):
        rng = random.Random(2502)
        for order in ('msb', 'lsb'):
            for _ in range(3000):
                records = [(rng.randrange(8), rng.randrange(255)) for _ in range(rng.randrange(33))]
                blob = reference.fixture(records, order)
                self.assertEqual(self.compare_container(blob, 'randomValidContainers'), ('ok', tuple(records)))
                mutated = bytearray(blob)
                for _ in range(rng.randrange(1, 5)):
                    i = rng.randrange(len(mutated))
                    mutated[i] ^= rng.randrange(1, 256)
                self.compare_container(bytes(mutated), 'randomMutations')
                # Preserve magic in half of arbitrary streams to challenge
                # the remaining header checks, not merely magic rejection.
                raw = rng.randbytes(rng.randrange(0, 83))
                if rng.randrange(2):
                    raw = b'SYN1' + raw
                self.compare_container(raw, 'randomRawContainers')
                # Structurally plausible arbitrary bit payloads challenge
                # code parsing beyond the header, with consistent padding.
                count = rng.randrange(1, 33)
                width = rng.randrange(4*count, 18*count + 1)
                word = format(rng.getrandbits(width), f'0{width}b')
                self.compare_container(reference.container(word, count, order), 'randomLogicalContainers')


def run_replay(alternate):
    reference.SyntheticTests.counters.clear()
    with patch.object(reference, 'BitReader', ReplayReader if alternate else reference.BitReader), \
         patch.object(reference, 'parse', replay_parse if alternate else reference.parse):
        result = unittest.TextTestRunner(verbosity=1).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(reference.SyntheticTests))
    return result, dict(reference.SyntheticTests.counters)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--selftest', action='store_true', help='run all synthetic tests (default)')
    cli.parse_args()
    first, counts1 = run_replay(False)
    second, counts2 = run_replay(True)
    replay_pass = first.wasSuccessful() and second.wasSuccessful() and counts1 == counts2
    print(f'M502_REPLAY referenceTests={first.testsRun} alternateTests={second.testsRun} '
          f'counterMatch={int(counts1==counts2)} status={"PASS" if replay_pass else "FAIL"}')
    DifferentialTests.counts.clear()
    DifferentialTests.errors.clear()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(DifferentialTests))
    for key, value in sorted(DifferentialTests.counts.items()):
        print(f'M502_COUNT kind={key} count={value}')
    for key, value in sorted(DifferentialTests.errors.items()):
        print(f'M502_ERROR code={key} matched={value}')
    passed = replay_pass and result.wasSuccessful()
    print(f'M502_SUMMARY differentialTests={result.testsRun} failures={len(result.failures)} errors={len(result.errors)} '
          f'checks={"PASS" if passed else "FAIL"} syntheticOnly=1 decoderConfirmed=0')
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
