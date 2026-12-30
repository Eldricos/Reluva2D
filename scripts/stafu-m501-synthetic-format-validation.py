#!/usr/bin/env python3
"""M501: independently specified synthetic bitstream validation.

This invented teaching format is not an SPR/MOCS model. No original game
resources, payloads, diagnostic coordinates, or executable code are used.
Run this script without arguments (or with --selftest).
"""
import argparse
import random
import unittest
from dataclasses import dataclass


MAGIC = b'SYN1'
HEADER_SIZE = 8
MAX_RECORDS = 32
MAX_PREFIX = 7
MAX_RECORD_BITS = 3 + 2 * MAX_PREFIX + 1
MAX_BITS = MAX_RECORDS * MAX_RECORD_BITS


class FormatError(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


class BitReader:
    """First consumed bit is most significant in the returned integer.

    Packing order determines only the position within the physical byte.
    Rejected reads do not move the cursor.
    """
    def __init__(self, data, bit_length, order):
        if order not in ('msb', 'lsb'):
            raise FormatError('order')
        if not 0 <= bit_length <= len(data) * 8:
            raise FormatError('bit_limit')
        self.data = data
        self.limit = bit_length
        self.order = order
        self.pos = 0

    @property
    def remaining(self):
        return self.limit - self.pos

    def read(self, width):
        if not 0 <= width <= 32:
            raise FormatError('width')
        if width > self.remaining:
            raise FormatError('truncated_field')
        result = 0
        for index in range(self.pos, self.pos + width):
            byte, bit = divmod(index, 8)
            shift = 7 - bit if self.order == 'msb' else bit
            result = (result << 1) | ((self.data[byte] >> shift) & 1)
        self.pos += width
        return result

    def read_code(self):
        """Bounded unary-length code: k zeroes, one, k suffix bits."""
        start = self.pos
        try:
            k = 0
            while self.read(1) == 0:
                k += 1
                if k > MAX_PREFIX:
                    raise FormatError('prefix_limit')
            return (1 << k) - 1 + self.read(k)
        except FormatError:
            self.pos = start
            raise


@dataclass(frozen=True)
class Record:
    label: int
    value: int


def parse(blob):
    """Parse one complete SYN1 container; never accept a partial result."""
    if len(blob) < HEADER_SIZE:
        raise FormatError('short_header')
    if blob[:4] != MAGIC:
        raise FormatError('magic')
    flags, count = blob[4:6]
    if flags not in (0, 1):
        raise FormatError('flags')
    if count > MAX_RECORDS:
        raise FormatError('record_limit')
    bits = int.from_bytes(blob[6:8], 'big')
    if bits > MAX_BITS:
        raise FormatError('payload_limit')
    expected = HEADER_SIZE + (bits + 7) // 8
    if len(blob) != expected:
        raise FormatError('short_payload' if len(blob) < expected else 'trailing_bytes')
    data = blob[HEADER_SIZE:]
    # A count of zero is legal only with an empty logical payload.
    if bits < count * 4 or bits > count * MAX_RECORD_BITS:
        raise FormatError('count_bit_bounds')
    used = bits % 8
    if used:
        unused_mask = (1 << (8 - used)) - 1 if flags == 0 else (255 << used) & 255
        if data[-1] & unused_mask:
            raise FormatError('padding')
    reader = BitReader(data, bits, 'lsb' if flags else 'msb')
    records = tuple(Record(reader.read(3), reader.read_code()) for _ in range(count))
    if reader.remaining:
        raise FormatError('unconsumed_bits')
    return records


# Test-only fixture generation. The string operations deliberately do not
# share the reader's cursor, arithmetic, or padding-mask implementation.
def pack_text(bit_text, order):
    padded = bit_text.ljust((len(bit_text) + 7) // 8 * 8, '0')
    chunks = [padded[i:i + 8] for i in range(0, len(padded), 8)]
    return bytes(int(chunk if order == 'msb' else chunk[::-1], 2) for chunk in chunks)


def container(bit_text, count, order):
    return (b'SYN1' + bytes((int(order == 'lsb'), count)) +
            len(bit_text).to_bytes(2, 'big') + pack_text(bit_text, order))


def fixture(records, order):
    pieces = []
    for label, value in records:
        if not 0 <= label <= 7 or not 0 <= value <= 254:
            raise ValueError('fixture field out of range')
        binary = format(value + 1, 'b')
        pieces.append(format(label, '03b') + '0' * (len(binary) - 1) + binary)
    return container(''.join(pieces), len(records), order)


class SyntheticTests(unittest.TestCase):
    counters = {}

    def bump(self, name):
        self.counters[name] = self.counters.get(name, 0) + 1

    def rejects(self, blob, code=None):
        with self.assertRaises(FormatError) as result:
            parse(blob)
        if code is not None:
            self.assertEqual(result.exception.code, code)
        self.bump('malformedContainers')

    def round_trip(self, records, order):
        self.assertEqual(parse(fixture(records, order)), tuple(Record(*r) for r in records))
        self.bump('validContainers')

    def test_literal_known_answers(self):
        # Hand-specified fields: 101 + 1, 010 + 00101 = 12 bits.
        # Records are (5,0) and (2,4); padding is four zero bits.
        expected = (Record(5, 0), Record(2, 4))
        for blob, order in [(bytes.fromhex('53594e310002000cb450'), 'msb'),
                            (bytes.fromhex('53594e310102000c2d0a'), 'lsb')]:
            self.assertEqual(parse(blob), expected)
            self.assertEqual(fixture([(5, 0), (2, 4)], order), blob)
            self.bump('knownAnswers')
        self.assertEqual(parse(bytes.fromhex('53594e3100000000')), ())
        self.bump('knownAnswers')

    def test_exhaustive_byte_slices(self):
        for order in ('msb', 'lsb'):
            for value in range(256):
                bits = format(value, '08b')
                if order == 'lsb':
                    bits = bits[::-1]
                for start in range(9):
                    for stop in range(start, 9):
                        reader = BitReader(bytes([value]), stop, order)
                        reader.read(start)
                        self.assertEqual(reader.read(stop - start), int(bits[start:stop] or '0', 2))
                        self.assertEqual(reader.remaining, 0)
                        self.bump('byteSlices')
                        position = reader.pos
                        with self.assertRaisesRegex(FormatError, '^truncated_field$'):
                            reader.read(1)
                        self.assertEqual(reader.pos, position)
                        self.bump('atomicTruncations')

    def test_cross_byte_slices(self):
        rng = random.Random(501)
        for order in ('msb', 'lsb'):
            for _ in range(2000):
                data = bytes(rng.randrange(256) for _ in range(5))
                bits = ''.join(format(b, '08b')[::1 if order == 'msb' else -1] for b in data)
                start = rng.randrange(9)
                width = rng.randrange(33)
                reader = BitReader(data, start + width, order)
                reader.read(start)
                self.assertEqual(reader.read(width), int(bits[start:start + width] or '0', 2))
                self.assertEqual(reader.remaining, 0)
                self.bump('crossByteSlices')

    def test_reader_rejections(self):
        for order in ('msb', 'lsb'):
            reader = BitReader(b'\xff', 8, order)
            reader.read(2)
            for width, code in [(-1, 'width'), (33, 'width'), (7, 'truncated_field')]:
                with self.assertRaisesRegex(FormatError, '^' + code + '$'):
                    reader.read(width)
                self.assertEqual(reader.pos, 2)
                self.bump('readerRejects')
            for limit in (-1, 9):
                with self.assertRaisesRegex(FormatError, '^bit_limit$'):
                    BitReader(b'\x00', limit, order)
                self.bump('readerRejects')
            for bit_text, code in [('00000000', 'prefix_limit'), ('000', 'truncated_field'),
                                   ('0010', 'truncated_field')]:
                # Begin from an intentionally unaligned cursor.
                reader = BitReader(pack_text('1' + bit_text, order), 1 + len(bit_text), order)
                reader.read(1)
                with self.assertRaisesRegex(FormatError, '^' + code + '$'):
                    reader.read_code()
                self.assertEqual(reader.pos, 1)
                self.bump('readerRejects')
        with self.assertRaisesRegex(FormatError, '^order$'):
            BitReader(b'', 0, 'bad')
        self.bump('readerRejects')

    def test_every_value_and_label(self):
        for order in ('msb', 'lsb'):
            for label in range(8):
                for value in range(255):
                    self.round_trip([(label, value)], order)

    def test_sequences(self):
        rng = random.Random(1501)
        for order in ('msb', 'lsb'):
            for count in range(MAX_RECORDS + 1):
                self.round_trip([(7, 254)] * count, order)
                self.round_trip([(0, 0)] * count, order)
            for _ in range(500):
                records = [(rng.randrange(8), rng.randrange(255)) for _ in range(rng.randrange(33))]
                self.round_trip(records, order)

    def test_container_rejections(self):
        for order in ('msb', 'lsb'):
            good = fixture([(5, 0), (2, 4), (7, 254)], order)
            for length in range(len(good)):
                self.rejects(good[:length], 'short_header' if length < HEADER_SIZE else 'short_payload')
            self.rejects(b'WRNG' + good[4:], 'magic')
            self.rejects(good[:4] + b'\x02' + good[5:], 'flags')
            self.rejects(good[:5] + b'\x21' + good[6:], 'record_limit')
            self.rejects(good[:6] + b'\xff\xff' + good[8:], 'payload_limit')
            self.rejects(good + b'\x00', 'trailing_bytes')
            self.rejects(container('1', 0, order), 'count_bit_bounds')
            self.rejects(container('101', 1, order), 'count_bit_bounds')
            self.rejects(container('1011' + '0' * 15, 1, order), 'count_bit_bounds')
            self.rejects(container('1011' + '0', 1, order), 'unconsumed_bits')
            self.rejects(container('101' + '00000000', 1, order), 'prefix_limit')
            self.rejects(container('101' + '000', 1, order), 'truncated_field')
            self.rejects(container('101' + '0010', 1, order), 'truncated_field')
            # Exercise all seven padding boundaries. Even lengths can
            # describe valid records; odd lengths are deliberately malformed
            # logical streams, with padding errors detected before parsing.
            for used in range(1, 8):
                length = 8 + used
                blob = container('1011' + '0' * (length - 4), 1, order)
                for offset in range(used, 8):
                    shift = 7 - offset if order == 'msb' else offset
                    self.rejects(blob[:-1] + bytes((blob[-1] | (1 << shift),)), 'padding')

    def test_every_logical_truncation(self):
        # Fix the declared record count and repackage every shorter logical
        # prefix with correctly zeroed physical padding. This isolates
        # logical truncation from the physical-length and padding checks.
        words = ['1011', '01000101', '111000000011111111']
        bits = ''.join(words)
        expected = (Record(5, 0), Record(2, 4), Record(7, 254))
        for order in ('msb', 'lsb'):
            self.assertEqual(parse(container(bits, 3, order)), expected)
            self.bump('knownAnswers')
            for length in range(len(bits)):
                with self.assertRaises(FormatError):
                    parse(container(bits[:length], 3, order))
                self.bump('logicalTruncations')

    def test_exhaustive_short_record_acceptance(self):
        # Independent accepted-word table, constructed by binary strings
        # rather than by the cursor implementation. Exhaust every input
        # word up to 12 logical bits, including incomplete and extra fields.
        accepted = {}
        for label in range(8):
            for value in range(255):
                binary = format(value + 1, 'b')
                word = format(label, '03b') + '0' * (len(binary) - 1) + binary
                accepted[word] = (Record(label, value),)
        for order in ('msb', 'lsb'):
            for length in range(13):
                for number in range(1 << length):
                    word = format(number, f'0{length}b') if length else ''
                    blob = container(word, 1, order)
                    if word in accepted:
                        self.assertEqual(parse(blob), accepted[word])
                        self.bump('shortWordsAccepted')
                    else:
                        with self.assertRaises(FormatError):
                            parse(blob)
                        self.bump('shortWordsRejected')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--selftest', action='store_true', help='run synthetic test suite (default)')
    cli.parse_args()
    SyntheticTests.counters.clear()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(SyntheticTests))
    for name, total in sorted(SyntheticTests.counters.items()):
        print(f'M501_COUNT kind={name} count={total}')
    print(f'M501_SUMMARY tests={result.testsRun} failures={len(result.failures)} errors={len(result.errors)} '
          f'checks={"PASS" if result.wasSuccessful() else "FAIL"} syntheticOnly=1 decoderConfirmed=0')
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
