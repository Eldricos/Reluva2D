#!/usr/bin/env python3
"""M474: deduplicate M472 coordinate observations, without reading payloads.

A graph node is (frame, coordinate); a selected pairwise match is an edge.
A connected component is only a transitive observation class, not a decoded
symbol. A component with repeated coordinates in one frame is ambiguous.
"""
import argparse
from collections import Counter, defaultdict
import importlib.util
from itertools import combinations
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    'm473', Path(__file__).with_name('stafu-m473-anchor-correspondence.py'))
m473 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m473)


def graph(pairs):
    adj = defaultdict(set)
    for (a, b), runs in pairs.items():
        for x, y, n in runs:
            for i in range(n):
                u, v = (a, x+i), (b, y+i)
                adj[u].add(v)
                adj[v].add(u)
    return adj


def components(adj):
    seen = set()
    for root in sorted(adj):
        if root in seen:
            continue
        seen.add(root)
        stack = [root]
        comp = []
        while stack:
            u = stack.pop()
            comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
        yield sorted(comp)


def runs(hist):
    """Coalesce adjacent representatives only with identical signatures."""
    lengths = []
    for positions in hist.values():
        last = None
        length = 0
        for p in sorted(positions):
            if last is not None and p != last+1:
                lengths.append(length)
                length = 0
            length += 1
            last = p
        if length:
            lengths.append(length)
    return lengths


def classify(adj):
    totals = Counter()
    frame_hist = Counter()
    multiplicity = Counter()
    ambiguous_frames = Counter()
    alternative_triangles = Counter()
    component_triangles = Counter()
    loose, strict = defaultdict(list), defaultdict(list)
    for comp in components(adj):
        totals['components'] += 1
        totals['nodes'] += len(comp)
        edges = sum(len(adj[u]) for u in comp)//2
        totals['edges'] += edges
        by_frame = Counter(f for f, _ in comp)
        ambiguous = max(by_frame.values()) > 1
        kind = 'ambiguous' if ambiguous else 'consistent'
        totals[kind+'Components'] += 1
        totals[kind+'Nodes'] += len(comp)
        totals[kind+'Edges'] += edges
        local_alternatives = set()
        for u in comp:
            for v,w in combinations(sorted(adj[u]),2):
                # M472 maps at most one coordinate to each other frame.
                m473.require(v[0] != w[0], 'non-injective selected edge')
                if w in adj[v]:
                    totals['agree'] += 1
                elif any(t[0] == w[0] for t in adj[v]) or any(
                        t[0] == v[0] for t in adj[w]):
                    totals['alternative'] += 1
                    tri = tuple(sorted((u[0],v[0],w[0])))
                    alternative_triangles[tri] += 1
                    local_alternatives.add(tri)
                    m473.require(ambiguous, 'alternative in consistent component')
                else:
                    totals['unobserved'] += 1
        component_triangles.update(local_alternatives)
        if ambiguous:
            multiplicity[max(by_frame.values())] += 1
            ambiguous_frames.update(f for f,n in by_frame.items() if n > 1)
            totals['ambiguousWithDirectAlternative'] += bool(local_alternatives)
            continue
        frame_hist[len(comp)] += 1
        complete = edges == len(comp)*(len(comp)-1)//2
        totals['completeComponents'] += complete
        totals['partialComponents'] += not complete
        # Ignore two-frame-only observations when counting recurring regions.
        if len(comp) < 3:
            continue
        totals['multiFrameComponents'] += 1
        totals['multiFrameNodes'] += len(comp)
        totals['multiFrameEdges'] += edges
        if complete:
            totals['multiFrameComplete'] += 1
        origin = comp[0][1]
        signature = tuple((f,p-origin) for f,p in comp)
        edge_signature = tuple(sorted((u[0],v[0]) for u in comp
                                      for v in adj[u] if u < v))
        loose[signature].append(origin)
        strict[signature,edge_signature].append(origin)
    loose_lengths, strict_lengths = runs(loose), runs(strict)
    for name,lengths in [('membership',loose_lengths),('edgeStable',strict_lengths)]:
        m473.require(sum(lengths) == totals['multiFrameComponents'],
                     'region conservation failed')
        totals[name+'Runs'] = len(lengths)
        totals[name+'Runs32'] = sum(n >= 32 for n in lengths)
        totals[name+'Longest'] = max(lengths,default=0)
    m473.require(totals['consistentNodes']+totals['ambiguousNodes']==len(adj),
                 'node conservation failed')
    m473.require(totals['edges']==sum(map(len,adj.values()))//2,
                 'edge conservation failed')
    return totals,frame_hist,multiplicity,ambiguous_frames,alternative_triangles,component_triangles


def audit(groups, partitions, anchors):
    keys = ('components','nodes','edges','consistentComponents','consistentNodes',
            'consistentEdges','ambiguousComponents','ambiguousNodes','ambiguousEdges',
            'ambiguousWithDirectAlternative','completeComponents','partialComponents',
            'multiFrameComponents','multiFrameNodes','multiFrameEdges','multiFrameComplete',
            'membershipRuns','membershipRuns32','membershipLongest','edgeStableRuns',
            'edgeStableRuns32','edgeStableLongest','agree','alternative','unobserved')
    total = Counter()
    for group, fs in sorted(groups.items()):
        fs = sorted(fs)
        pairs = {k[2:]:v for k,v in anchors.items() if k[:2]==group}
        adj = graph(pairs)
        t, fh, mh, af, at, ct = classify(adj)
        expected = m473.path_stats(fs,m473.mappings(fs,pairs))
        m473.require(all(t[k]==expected[k] for k in ('agree','alternative','unobserved')),
                     'M473 path crosscheck failed')
        m473.require(t['edges']==sum(n for r in pairs.values() for _,_,n in r),
                     'input edge count mismatch')
        for k in keys:
            if k.endswith('Longest'):
                total[k] = max(total[k],t[k])
            else:
                total[k] += t[k]
        label = f'resource={group[0]} marker={group[1]}'
        print('M474_GROUP '+label+' '+' '.join(f'{k}={t[k]}' for k in keys))
        print(f'M474_HIST {label} consistentFrameCounts={m473.fmt(fh)} '
              f'ambiguousMaxMultiplicity={m473.fmt(mh)} repeatedFrameComponents={m473.fmt(af)}')
        for tri,n in sorted(at.items(),key=lambda item:(-item[1],item[0]))[:10]:
            print(f'M474_ALTERNATIVE {label} frames={",".join(map(str,tri))} '
                  f'pathObservations={n} distinctAmbiguousComponents={ct[tri]}')
    print('M474_SUMMARY '+' '.join(f'{k}={total[k]}' for k in keys)+
          ' metadataChecks=PASS m473Crosscheck=PASS selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M474_NOTE componentsAreGraphClassesNotCodecSymbols=1 '
          'regionsAreAdjacentCoordinateClassesNotIndependentSamples=1 '
          'alternativePathsDoNotEstablishCodecSemantics=1 '
          'internalNegativeControlsUnavailable=1')


def selftest():
    p = {(1,2):[(0,10,40)],(2,3):[(10,20,40)],(1,3):[(0,20,40)]}
    t,*_ = classify(graph(p))
    m473.require(t['components']==40 and t['nodes']==120 and t['edges']==120
                 and t['membershipRuns']==t['edgeStableRuns']==1
                 and t['membershipLongest']==40 and t['agree']==120
                 and t['ambiguousComponents']==0,'complete test')
    p[1,3]=[]
    t,*_ = classify(graph(p))
    m473.require(t['multiFrameComponents']==40 and t['partialComponents']==40
                 and t['unobserved']==40 and not t['alternative'],'missing edge test')
    p[1,3]=[(0,21,40)]
    t,*_=classify(graph(p))
    m473.require(t['ambiguousComponents']==1 and t['alternative']>0
                 and t['ambiguousWithDirectAlternative']==1
                 and not t['multiFrameComponents'],'shifted cycle test')
    p[1,3]=[(0,20,20)]
    t,*_=classify(graph(p))
    m473.require(t['membershipRuns']==1 and t['edgeStableRuns']==2
                 and t['edgeStableLongest']==20,'edge signature split test')
    m473.selftest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path,nargs='?')
    parser.add_argument('--selftest',action='store_true')
    args=parser.parse_args()
    selftest()
    if args.selftest:
        print('M474_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)))
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
