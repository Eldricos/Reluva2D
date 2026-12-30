#!/usr/bin/env python3
"""M503: compare a standalone C++17 reader against both SYN1 Python readers.

Only originally generated fixtures are used. No game resource inputs.
"""
import argparse
from collections import Counter, deque
import importlib.util
from itertools import zip_longest
from pathlib import Path
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('m502', HERE / 'stafu-m502-synthetic-reader-differential.py')
m502 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m502)


def hexarg(data):
    return data.hex() or '-'


class NativeCorpus(m502.DifferentialTests):
    """Reuse the exact M502 generators; record requests and agreed results.

    The superclass checks both Python implementations before each case is
    serialized. The native side receives inputs, never expected results.
    """
    counts = Counter()
    errors = Counter()
    protocol_counts = Counter()
    requests = None
    expected = None

    @classmethod
    def emit(cls, request, expected, kind):
        cls.requests.write(request + '\n')
        cls.expected.write(expected + '\n')
        cls.protocol_counts[kind] += 1

    def pair(self, data, limit, order):
        pair = super().pair(data, limit, order)
        self.emit(f'B {order} {limit} {hexarg(data)}', f'B OK 0 {limit}', 'readerStarts')
        return pair

    def compare_reader(self, pair, operation, arg=None, label='reader'):
        result = super().compare_reader(pair, operation, arg, label)
        lead = 'R' if operation == 'read' else 'C'
        request = f'{lead} {arg}' if lead == 'R' else lead
        status = 'OK' if result[0] == 'ok' else 'ERR'
        self.emit(request, f'{lead} {status} {result[1]} {pair[0].pos} {pair[0].remaining}', 'readerOperations')
        return result

    def compare_container(self, blob, label):
        result = super().compare_container(blob, label)
        expected = ('P OK' + ''.join(f' {a}:{b}' for a, b in result[1])
                    if result[0] == 'ok' else 'P ERR ' + result[1])
        self.emit('P ' + hexarg(blob), expected, 'containers')
        return result

    def test_explicit_constructor_errors(self):
        # M502 compares constructor errors separately from its stateful pair
        # method. Reproduce those agreed outcomes in the native protocol.
        for order, limit, code in [('bad', 0, 'order'), ('msb', -1, 'bit_limit'), ('lsb', 9, 'bit_limit')]:
            left = m502.outcome(lambda: m502.reference.BitReader(b'\x00', limit, order), m502.reference.FormatError)
            right = m502.outcome(lambda: m502.WindowReader(b'\x00', limit, order), m502.WindowError)
            self.assertEqual(left, right)
            self.assertEqual(left, ('error', code))
            self.emit(f'B {order} {limit} 00', f'B ERR {code}', 'constructorRejects')

    def test_literal_regression_cases(self):
        cases = [('53594e310002000cb450', ((5, 0), (2, 4))),
                 ('53594e310102000c2d0a', ((5, 0), (2, 4))),
                 ('53594e3100000000', ())]
        for encoded, records in cases:
            self.assertEqual(self.compare_container(bytes.fromhex(encoded), 'literalRegressions'), ('ok', records))
        # Same logical stream as M501. Repack every truncated prefix with
        # correct padding so logical rejection is tested independently.
        word = '1011' '01000101' '111000000011111111'
        records = ((5, 0), (2, 4), (7, 254))
        for order in ('msb', 'lsb'):
            self.assertEqual(self.compare_container(m502.reference.container(word, 3, order), 'literalRegressions'), ('ok', records))
            for length in range(len(word)):
                self.assertEqual(self.compare_container(m502.reference.container(word[:length], 3, order), 'logicalTruncations')[0], 'error')


def validate(executable):
    native = subprocess.run([str(executable), '--selftest'], text=True, capture_output=True)
    if native.returncode != 0:
        raise RuntimeError(f'native self-test failed ({native.returncode}): {native.stdout} {native.stderr}')
    print(native.stdout.strip(), flush=True)
    with tempfile.TemporaryDirectory(prefix='m503-') as temp:
        folder = Path(temp)
        requests, expected, actual = (folder / name for name in ('requests.txt', 'expected.txt', 'actual.txt'))
        NativeCorpus.counts.clear()
        NativeCorpus.errors.clear()
        NativeCorpus.protocol_counts.clear()
        with requests.open('w', encoding='ascii', newline='\n') as req, expected.open('w', encoding='ascii', newline='\n') as exp:
            NativeCorpus.requests, NativeCorpus.expected = req, exp
            result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(NativeCorpus))
        if not result.wasSuccessful():
            raise RuntimeError('Python reference corpus failed')
        c, p = NativeCorpus.counts, NativeCorpus.protocol_counts
        if (p['readerOperations'] != 206808 or p['containers'] != 44598 + 65 or p['constructorRejects'] != 3
                or c['atomicFailures'] != 46147 or c['containerAccepted'] + c['containerRejected'] != p['containers']):
            raise RuntimeError('unexpected reference corpus counts (M502 corpus may have changed)')
        with requests.open('rb') as req, actual.open('wb') as output:
            subprocess.run([str(executable), '--batch'], stdin=req, stdout=output, check=True)
        matched = 0
        context = deque(maxlen=20)
        with requests.open(encoding='ascii') as req, expected.open(encoding='ascii') as exp, actual.open(encoding='ascii') as out:
            for index, (request, wanted, got) in enumerate(zip_longest(req, exp, out), 1):
                context.append(request.rstrip() if request is not None else '<missing request>')
                if request is None or wanted is None or got is None or wanted.rstrip('\r\n') != got.rstrip('\r\n'):
                    raise RuntimeError(f'native mismatch at line {index}: expected={wanted!r} actual={got!r}; recent requests={list(context)!r}')
                matched += 1
        if matched != sum(p.values()):
            raise RuntimeError('protocol count mismatch')
        for key, value in sorted(p.items()):
            print(f'M503_COUNT kind={key} count={value}')
        for key in ('atomicFailures', 'containerAccepted', 'containerRejected', 'literalRegressions', 'logicalTruncations'):
            print(f'M503_COUNT kind={key} count={c[key]}')
        for key, value in sorted(NativeCorpus.errors.items()):
            print(f'M503_ERROR code={key} matched={value}')
        print(f'M503_SUMMARY corpusTests={result.testsRun} matchedResponses={matched} mismatches=0 '
              'checks=PASS syntheticOnly=1 decoderConfirmed=0')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--exe', type=Path, required=True, help='compiled native_test executable')
    args = cli.parse_args()
    if not args.exe.is_file():
        cli.error('native test executable does not exist')
    validate(args.exe.resolve())


if __name__ == '__main__':
    main()
