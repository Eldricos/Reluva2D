#!/usr/bin/env python3
"""M473: audit M472 coordinate metadata only; never read binary resources.

Selected exact-match intervals are observations, not a codec grammar.
Missing edges are unverified, and conflicting mappings can reflect repeated
patterns or greedy anchor selection rather than invalid input data.
"""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path


def read_report(path):
    raw = path.read_bytes()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16')
    return raw.decode('utf-16-le' if raw[:256].count(b'\0') > 32 else 'utf-8-sig')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse(report):
    frames, partitions, anchors, pair_summaries = {}, {}, defaultdict(list), {}
    summary = None
    for line in report.splitlines():
        fields = line.split()
        if not fields or fields[0] not in {
            'M472_FRAME', 'M472_PARTITION', 'M472_INTERNAL',
            'M472_PAIR_SUMMARY', 'M472_SUMMARY'
        }:
            continue
        tag = fields[0]
        d = dict(x.split('=', 1) for x in fields[1:])
        if tag == 'M472_SUMMARY':
            require(summary is None, 'duplicate summary')
            summary = d
            continue
        group = (d['resource'], d['marker'])
        if tag == 'M472_FRAME':
            key = (*group, int(d['frame']))
            require(key not in frames, 'duplicate frame')
            frames[key] = int(d['anchorEnd'])
            require(0 <= frames[key] <= int(d['rawBits']), 'invalid frame endpoint')
            continue
        key = (*group, int(d['a']), int(d['b']))
        require(key[-2] < key[-1], 'unordered pair')
        if tag == 'M472_PARTITION':
            require(key not in partitions, 'duplicate partition')
            partitions[key] = tuple(int(n) for f in ('middleA', 'middleB')
                                    for n in d[f].split(':'))
        elif tag == 'M472_INTERNAL':
            a, ea, b, eb, n = (int(d[f]) for f in
                              ('startA', 'endA', 'startB', 'endB', 'bits'))
            require(ea-a == eb-b == n and n >= 32, 'invalid interval length')
            require(b-a == int(d['delta']) and (b-a)%8 == int(d['phase']),
                    'invalid shift')
            anchors[key].append((a, b, n))
        else:
            require(key not in pair_summaries, 'duplicate pair summary')
            pair_summaries[key] = int(d['anchors']), int(d['anchorBits'])
    require(summary is not None and summary['partitionChecks'] == 'PASS'
            and summary['selftest'] == 'PASS', 'M472 checks missing or failed')
    groups = defaultdict(list)
    for resource, marker, frame in frames:
        groups[resource, marker].append(frame)
    expected = {(*g, a, b) for g, fs in groups.items()
                for a, b in combinations(sorted(fs), 2)}
    require(set(partitions) == expected == set(pair_summaries)
            and set(anchors) <= expected, 'missing or unexpected pairs')
    for key, (lo_a, hi_a, lo_b, hi_b) in partitions.items():
        *group, a, b = key
        require(0 <= lo_a <= hi_a <= frames[(*group, a)] and
                0 <= lo_b <= hi_b <= frames[(*group, b)], 'invalid middle')
        previous_a, previous_b = lo_a, lo_b
        runs = sorted(anchors[key])
        for x, y, n in runs:
            require(previous_a <= x <= x+n <= hi_a and
                    previous_b <= y <= y+n <= hi_b, 'overlap or out-of-bounds anchor')
            previous_a, previous_b = x+n, y+n
        require(pair_summaries[key] == (len(runs), sum(n for _, _, n in runs)),
                'pair summary mismatch')
        anchors[key] = runs
    require(int(summary['frames']) == len(frames) and
            int(summary['withinPairs']) == len(partitions) and
            int(summary['internalAnchors']) == sum(map(len, anchors.values())),
            'global summary mismatch')
    return groups, partitions, anchors


def mappings(fs, pairs):
    maps = {(a,b): {} for a in fs for b in fs if a != b}
    for (a,b), runs in pairs.items():
        for x,y,n in runs:
            for i in range(n):
                maps[a,b][x+i] = y+i
                maps[b,a][y+i] = x+i
    return maps


def path_stats(fs, maps):
    """Test each two-edge path once by center and unordered endpoints."""
    counts = Counter()
    for center in fs:
        for a,b in combinations([f for f in fs if f != center], 2):
            left, right, direct = maps[center,a], maps[center,b], maps[a,b]
            inverse = maps[b,a]
            for pos in left.keys() & right.keys():
                x,y = left[pos], right[pos]
                if direct.get(x) == y:
                    counts['agree'] += 1
                elif x in direct or y in inverse:
                    counts['alternative'] += 1
                else:
                    counts['unobserved'] += 1
    return counts


def supports(a,b,x,y,n,fs,maps):
    """Per-anchor coordinate support from distinct third frames."""
    histogram = Counter()
    for offset in range(n):
        count = 2
        for c in fs:
            if c in (a,b):
                continue
            ca = maps[a,c].get(x+offset)
            cb = maps[b,c].get(y+offset)
            if ca is not None and ca == cb:
                count += 1
        histogram[count] += 1
    return histogram


def gaps(bounds, runs):
    lo_a,hi_a,lo_b,hi_b = bounds
    prev_a,prev_b = lo_a,lo_b
    out = []
    for x,y,n in runs:
        out.append((x-prev_a,y-prev_b))
        prev_a,prev_b = x+n,y+n
    out.append((hi_a-prev_a,hi_b-prev_b))
    require(sum(b-a for a,b in out) == (hi_b-lo_b)-(hi_a-lo_a),
            'gap conservation failure')
    return out


def fmt(counter):
    return ','.join(f'{k}:{v}' for k,v in sorted(counter.items())) or 'none'


def audit(groups, partitions, anchors):
    total_paths, total_support, total_gaps = Counter(), Counter(), Counter()
    ranked = []
    for group, fs in sorted(groups.items()):
        fs = sorted(fs)
        resource, marker = group
        label = f'resource={resource} marker={marker}'
        pairs = {k[2:]: v for k,v in anchors.items() if k[:2] == group}
        maps = mappings(fs,pairs)
        paths = path_stats(fs,maps)
        total_paths.update(paths)
        stats, gap_delta, gap_phase, thresholds = Counter(), Counter(), Counter(), Counter()
        for (a,b), runs in sorted(pairs.items()):
            gs = gaps(partitions[(*group,a,b)],runs)
            # Only strictly internal gaps between two selected anchors.
            for ga,gb in gs[1:-1]:
                gap_delta[gb-ga] += 1
                gap_phase[(gb-ga)%8] += 1
            for x,y,n in runs:
                h = supports(a,b,x,y,n,fs,maps)
                stats.update(h)
                supported = n-h[2]
                max_frames = max(h)
                for threshold in (32,64,128):
                    if n >= threshold:
                        thresholds[f'anchors{threshold}'] += 1
                        thresholds[f'supportedBits{threshold}'] += supported
                        thresholds[f'allBits{threshold}'] += n
                ranked.append((max_frames,supported,n,resource,marker,a,b,x,y))
        total_support.update(stats)
        total_gaps.update(gap_phase)
        print(f'M473_GROUP {label} frames={len(fs)} pairs={len(pairs)} '
              f'pathAgree={paths["agree"]} pathAlternative={paths["alternative"]} '
              f'pathUnobserved={paths["unobserved"]} supportHistogram={fmt(stats)}')
        print(f'M473_GAPS {label} internalGaps={sum(gap_delta.values())} '
              f'deltaHistogram={fmt(gap_delta)} phaseHistogram={fmt(gap_phase)}')
        print(f'M473_THRESHOLDS {label} {fmt(thresholds)}')
    for rank, (max_f,supported,n,r,m,a,b,x,y) in enumerate(
            sorted(ranked, key=lambda t: (-t[0],-t[1],-t[2],t[3:]))[:20],1):
        print(f'M473_RANK rank={rank} resource={r} marker={m} a={a} b={b} '
              f'startA={x} startB={y} bits={n} supportedBits={supported} '
              f'maxFramesAtOneCoordinate={max_f}')
    print(f'M473_SUMMARY groups={len(groups)} pairs={len(partitions)} '
          f'anchors={len(ranked)} pathAgree={total_paths["agree"]} '
          f'pathAlternative={total_paths["alternative"]} '
          f'pathUnobserved={total_paths["unobserved"]} '
          f'supportHistogram={fmt(total_support)} internalGapPhases={fmt(total_gaps)} '
          'metadataChecks=PASS selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M473_NOTE countsAreCoordinateObservationsNotIndependentSamples=1 '
          'missingEdgesAreUnverified=1 alternativesMayReflectRepeatedPatterns=1 '
          'internalNegativeControlsUnavailable=1 gapsNotCodecFields=1')


def selftest():
    fs = [1,2,3]
    p = {(1,2): [(0,10,32)], (2,3): [(10,20,32)], (1,3): [(0,20,32)]}
    maps = mappings(fs,p)
    require(path_stats(fs,maps) == Counter(agree=96), 'triangle test')
    require(supports(1,2,0,10,32,fs,maps) == Counter({3:32}), 'support test')
    p[1,3] = []
    require(path_stats(fs,mappings(fs,p)) == Counter(unobserved=32), 'missing test')
    p[1,3] = [(0,21,32)]
    c = path_stats(fs,mappings(fs,p))
    require(c['alternative'] == 95 and not c['agree'], 'alternative test')
    require(gaps((0,80,0,83),[(1,2,32),(40,43,32)]) ==
            [(1,2),(7,9),(8,8)], 'gap test')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path, nargs='?', help='M472 text report (UTF-8 or UTF-16)')
    parser.add_argument('--selftest', action='store_true')
    args = parser.parse_args()
    selftest()
    if args.selftest:
        print('M473_SELFTEST status=PASS')
    if args.report:
        audit(*parse(read_report(args.report)))
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__ == '__main__':
    main()
