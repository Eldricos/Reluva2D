#!/usr/bin/env python3
"""M475: leave-one-frame/pair-out sensitivity of M472 coordinate graphs.

An omission is a graph intervention, not evidence that an observed match
is wrong. No binary resource bytes are read or emitted.
"""
import argparse
from collections import Counter
import importlib.util
from itertools import combinations
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    'm474', Path(__file__).with_name('stafu-m474-correspondence-deduplication.py'))
m474 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m474)
m473 = m474.m473
require = m473.require


def parent_components(adj):
    parents = []
    for comp in m474.components(adj):
        edges = [(u,v) for u in comp for v in adj[u] if u<v]
        ambiguous = len({u[0] for u in comp}) < len(comp)
        parents.append((comp,edges,ambiguous))
    return parents


def measure(parents, frame=None, pair=None):
    """Preserve parent identity and isolate surviving nodes with no edges.

    A resolved parent has no ambiguous child and retains at least one
    multi-frame (>=3) child; other fully unambiguous parents are reported
    separately to avoid crediting complete evidence loss as a resolution.
    """
    require(frame is None or pair is None, 'only one omission per trial')
    counts = Counter()
    for nodes, edges, was_ambiguous in parents:
        kind = 'ambiguous' if was_ambiguous else 'consistent'
        active = {u:set() for u in nodes if u[0] != frame}
        for u,v in edges:
            if u[0] == frame or v[0] == frame or (u[0],v[0]) == pair:
                counts['removedEdges'] += 1
                counts['removed'+kind.title()+'ParentEdges'] += 1
                continue
            active[u].add(v)
            active[v].add(u)
            counts['retainedEdges'] += 1
        counts['removedNodes'] += len(nodes)-len(active)
        counts['isolatedNodes'] += sum(not nbrs for nbrs in active.values())
        child_ambiguous = False
        child_multi = False
        for comp in m474.components(active):
            if len(comp) == 1:
                if was_ambiguous:
                    counts['ambiguousParentIsolatedNodes'] += 1
                continue
            frames = {u[0] for u in comp}
            ambiguous = len(frames) < len(comp)
            counts['retainedComponents'] += 1
            counts['retainedNodes'] += len(comp)
            if ambiguous:
                require(was_ambiguous,'deletion created a new ambiguity')
                counts['ambiguousComponents'] += 1
                counts['ambiguousNodes'] += len(comp)
                counts['duplicateFrameSurplus'] += len(comp)-len(frames)
                child_ambiguous = True
            elif len(comp) >= 3:
                child_multi = True
                counts['consistentMultiNodes'] += len(comp)
                if was_ambiguous:
                    counts['rescuedMultiNodes'] += len(comp)
            elif was_ambiguous:
                counts['rescuedPairNodes'] += len(comp)
        if was_ambiguous:
            if child_ambiguous:
                counts['persistentParents'] += 1
            elif child_multi:
                counts['resolvedWithMultiParents'] += 1
            else:
                counts['resolvedWithoutMultiParents'] += 1
    return counts


def trial(parents, base, frame=None, pair=None):
    t = measure(parents,frame,pair)
    require(t['retainedEdges']+t['removedEdges']==base['retainedEdges'],
            'edge conservation')
    require(t['retainedNodes']+t['removedNodes']+t['isolatedNodes']==base['retainedNodes'],
            'node conservation')
    require(t['persistentParents']+t['resolvedWithMultiParents']+
            t['resolvedWithoutMultiParents']==base['ambiguousComponents'],
            'parent conservation')
    require(t['ambiguousNodes'] <= base['ambiguousNodes'] and
            t['duplicateFrameSurplus'] <= base['duplicateFrameSurplus'],
            'ambiguity monotonicity')
    t['ambiguityNodeReduction'] = base['ambiguousNodes']-t['ambiguousNodes']
    t['surplusReduction'] = base['duplicateFrameSurplus']-t['duplicateFrameSurplus']
    return t


def pct(a,b):
    return f'{100*a/b:.2f}' if b else 'NA'


def audit(groups, partitions, anchors):
    total = Counter()
    for group, fs in sorted(groups.items()):
        label = f'resource={group[0]} marker={group[1]}'
        fs = sorted(fs)
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        adj=m474.graph(pairs)
        parents=parent_components(adj)
        base=measure(parents)
        prev,*_=m474.classify(adj)
        for k,v in [('retainedEdges','edges'),('retainedNodes','nodes'),
                    ('retainedComponents','components'),('ambiguousNodes','ambiguousNodes'),
                    ('ambiguousComponents','ambiguousComponents'),
                    ('consistentMultiNodes','multiFrameNodes')]:
            require(base[k]==prev[v],'M474 baseline mismatch: '+k)
        print(f'M475_BASE {label} frames={len(fs)} edges={base["retainedEdges"]} '
              f'nodes={base["retainedNodes"]} ambiguousParents={base["ambiguousComponents"]} '
              f'ambiguousNodes={base["ambiguousNodes"]} duplicateFrameSurplus={base["duplicateFrameSurplus"]}')
        for k in ('retainedEdges','retainedNodes','ambiguousComponents','ambiguousNodes',
                  'duplicateFrameSurplus'):
            total[k]+=base[k]
        for scope,omissions in [('frame',fs),('pair',list(combinations(fs,2)))]:
            ranked=[]
            for omit in omissions:
                t=trial(parents,base,frame=omit if scope=='frame' else None,
                        pair=omit if scope=='pair' else None)
                ident=str(omit) if scope=='frame' else ','.join(map(str,omit))
                print(f'M475_OMIT {label} scope={scope} omit={ident} '
                      f'edgesRetained={t["retainedEdges"]} edgesRemoved={t["removedEdges"]} '
                      f'edgeRetentionPct={pct(t["retainedEdges"],base["retainedEdges"])} '
                      f'cleanParentEdgesRemoved={t["removedConsistentParentEdges"]} '
                      f'ambiguousParentEdgesRemoved={t["removedAmbiguousParentEdges"]} '
                      f'nodesRemoved={t["removedNodes"]} nodesIsolated={t["isolatedNodes"]} '
                      f'ambiguousNodes={t["ambiguousNodes"]} '
                      f'ambiguousNodeReduction={t["ambiguityNodeReduction"]} '
                      f'surplusReduction={t["surplusReduction"]} '
                      f'persistentParents={t["persistentParents"]} '
                      f'resolvedWithMultiParents={t["resolvedWithMultiParents"]} '
                      f'resolvedWithoutMultiParents={t["resolvedWithoutMultiParents"]} '
                      f'rescuedMultiNodes={t["rescuedMultiNodes"]} '
                      f'rescuedPairNodes={t["rescuedPairNodes"]}')
                ranked.append((ident,t))
                total[scope+'Trials']+=1
                total['checks']+=1
            # Prioritize actual rescue of surviving evidence, then residual
            # ambiguity and smallest evidence loss. Not a codec verdict.
            ranked.sort(key=lambda item:(-item[1]['resolvedWithMultiParents'],
                                         -item[1]['rescuedMultiNodes'],
                                         item[1]['duplicateFrameSurplus'],
                                         item[1]['removedEdges'],item[0]))
            if base['ambiguousComponents']:
                for rank,(ident,t) in enumerate(ranked[:5],1):
                    print(f'M475_RANK {label} scope={scope} rank={rank} omit={ident} '
                          f'resolvedWithMultiParents={t["resolvedWithMultiParents"]} '
                          f'persistentParents={t["persistentParents"]} '
                          f'rescuedMultiNodes={t["rescuedMultiNodes"]} '
                          f'ambiguousNodes={t["ambiguousNodes"]} '
                          f'edgeRetentionPct={pct(t["retainedEdges"],base["retainedEdges"])}')
    print('M475_SUMMARY '+' '.join(f'{k}={total[k]}' for k in sorted(total))+
          ' conservation=PASS m474Crosscheck=PASS selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M475_NOTE graphDeletionOnly=1 noMatchReoptimization=1 '
          'resolvingAmbiguityDoesNotEstablishFault=1 internalNegativeControlsUnavailable=1')


def selftest():
    # One inconsistent cycle, plus a separate clean triangle.
    p={(1,2):[(0,10,4),(100,110,4)],
       (2,3):[(10,20,4),(110,120,4)],
       (1,3):[(0,21,4),(100,120,4)]}
    parents=parent_components(m474.graph(p))
    base=measure(parents)
    require(base['ambiguousComponents']==1,'test baseline')
    t=trial(parents,base,pair=(1,3))
    require(t['persistentParents']==0 and t['resolvedWithMultiParents']==1
            and t['rescuedMultiNodes']==12 and t['isolatedNodes']==1,
            'test pair removal')
    t=trial(parents,base,frame=3)
    require(t['persistentParents']==0 and t['resolvedWithoutMultiParents']==1
            and t['resolvedWithMultiParents']==0,'test frame removal')
    m474.selftest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path,nargs='?')
    parser.add_argument('--selftest',action='store_true')
    args=parser.parse_args()
    selftest()
    if args.selftest:
        print('M475_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)))
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
