#!/usr/bin/env python3
"""M477: compare all proven-minimum M476 graph omission solutions.

Reports only aggregate coordinate-graph statistics. Transitive agreement
is distinguished from directly observed edges; neither is a codec model.
"""
import argparse
from collections import Counter, defaultdict
import importlib.util
from itertools import combinations
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm476',Path(__file__).with_name('stafu-m476-minimal-ambiguity-sets.py'))
m476=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m476)
m475,m474,m473=m476.m475,m476.m474,m476.m473
require=m476.require


def edges_of(adj):
    return {(u,v) for u,neighbors in adj.items() for v in neighbors if u<v}


def adjacency(edges):
    adj=defaultdict(set)
    for u,v in edges:
        adj[u].add(v)
        adj[v].add(u)
    return adj


def classes(adj):
    return {tuple(comp) for comp in m474.components(adj)}


def relations(components):
    """Deduplicated unordered coordinate pairs implied by each class."""
    return {edge for comp in components for edge in combinations(comp,2)}


def region_metrics(components):
    signatures=defaultdict(list)
    for comp in components:
        if len(comp)<3:
            continue
        require(len({f for f,p in comp})==len(comp),'ambiguous region')
        origin=comp[0][1]
        signature=tuple((f,p-origin) for f,p in comp)
        signatures[signature].append(origin)
    lengths=m474.runs(signatures)
    require(sum(lengths)==sum(len(c)>=3 for c in components),'region conservation')
    return dict(runs=len(lengths),runs32=sum(n>=32 for n in lengths),
                longest=max(lengths,default=0))


def pct(a,b):
    return m475.pct(a,b)


def solution_metrics(original,clean,clean_relations,omitted):
    surviving={e for e in original if (e[0][0],e[1][0]) not in omitted}
    adj=adjacency(surviving)
    comp=classes(adj)
    require(all(len({f for f,p in c})==len(c) for c in comp),
            'non-consistent solution')
    rel=relations(comp)
    require(surviving<=rel,'direct edge absent from closure')
    clean_nodes={u for c in clean for u in c}
    require(all(u not in clean_nodes and v not in clean_nodes
                for u,v in rel-clean_relations), 'clean parent provenance')
    return surviving,comp,rel


def consensus(snapshots):
    require(bool(snapshots),'missing solutions')
    direct=set.intersection(*(s[0] for s in snapshots))
    union_direct=set.union(*(s[0] for s in snapshots))
    exact=set.intersection(*(s[1] for s in snapshots))
    closed=set.intersection(*(s[2] for s in snapshots))
    union_closed=set.union(*(s[2] for s in snapshots))
    # Intersection of the solution equivalence relations, minus isolated
    # positions, is itself an equivalence relation. Verify that explicitly.
    consensus_classes=classes(adjacency(closed))
    require(relations(consensus_classes)==closed,'consensus closure mismatch')
    common_graph_rel=relations(classes(adjacency(direct)))
    require(common_graph_rel<=closed,'common graph exceeds consensus')
    require(direct<=closed and exact<=consensus_classes,'consensus containment')
    return direct,union_direct,exact,closed,union_closed,consensus_classes,common_graph_rel


def audit(groups,partitions,anchors,limit):
    totals=Counter()
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        original=edges_of(m474.graph(pairs))
        parents,weights,labels,graphs,constraints=m476.prepare(pairs)
        clean={tuple(nodes) for nodes,_,ambiguous in parents if not ambiguous}
        clean_edges={e for _,es,amb in parents if not amb for e in es}
        clean_rel=relations(clean)
        b=region_metrics(clean)
        solutions,best,complete,_,_=m476.optimize(labels,weights,graphs,constraints,limit)
        require(complete,'minimum search incomplete; cannot compute all-solution consensus')
        exhaustive=m476.exhaustive_check(parents,labels,best,solutions)
        print(f'M477_BASE {label} edges={len(original)} cleanEdges={len(clean_edges)} '
              f'cleanClasses={len(clean)} cleanRelations={len(clean_rel)} '
              f'cleanRuns={b["runs"]} cleanRuns32={b["runs32"]} longest={b["longest"]} '
              f'minimumSets={len(solutions)} exhaustiveTrials={exhaustive}')
        snapshots=[]
        for i,mask in enumerate(solutions,1):
            omitted={p for j,p in enumerate(labels) if mask&(1<<j)}
            direct,comp,closed=solution_metrics(original,clean,clean_rel,omitted)
            snapshots.append((direct,comp,closed))
            r=region_metrics(comp)
            prev,*_=m474.classify(adjacency(direct))
            require(prev['membershipRuns']==r['runs'] and
                    prev['membershipRuns32']==r['runs32'] and
                    prev['membershipLongest']==r['longest'],'M474 region crosscheck')
            require(len(original)-len(direct)==sum(weights[p] for p in omitted),
                    'direct edge conservation')
            lost_clean_edges=len(clean_edges-direct)
            lost_clean_rel=len(clean_rel-closed)
            changed_clean_classes=len(clean-comp)
            names=','.join(f'{a}-{b}' for a,b in sorted(omitted)) or 'none'
            print(f'M477_SOLUTION {label} rank={i} omit={names} '
                  f'edges={len(direct)} edgeRetentionPct={pct(len(direct),len(original))} '
                  f'classes={len(comp)} multiFrameRuns={r["runs"]} '
                  f'runs32={r["runs32"]} longest={r["longest"]} '
                  f'edgeStableRuns={prev["edgeStableRuns"]} '
                  f'cleanEdgesLost={lost_clean_edges} cleanRelationsLost={lost_clean_rel} '
                  f'cleanClassesChanged={changed_clean_classes} '
                  f'cleanRelationsRetainedPct={pct(len(clean_rel&closed),len(clean_rel))}')
        common,any_direct,exact,stable,any_rel,stable_classes,common_graph_rel=consensus(snapshots)
        r=region_metrics(stable_classes)
        clean_stable=clean_rel&stable
        stable_clean_classes=clean&exact
        recovered=stable-clean_rel
        variable_direct=any_direct-common
        variable_rel=any_rel-stable
        never_direct=original-any_direct
        require(len(common)+len(variable_direct)+len(never_direct)==len(original),
                'direct consensus partition')
        print(f'M477_CONSENSUS {label} solutions={len(snapshots)} '
              f'alwaysDirect={len(common)} variableDirect={len(variable_direct)} '
              f'neverDirect={len(never_direct)} stableRelations={len(stable)} '
              f'variableRelations={len(variable_rel)} '
              f'stableRelationsViaCommonGraph={len(common_graph_rel)} '
              f'stableRelationsViaAlternativePaths={len(stable-common_graph_rel)} '
              f'exactStableClasses={len(exact)} consensusClasses={len(stable_classes)} '
              f'stableRuns={r["runs"]} stableRuns32={r["runs32"]} '
              f'longest={r["longest"]} cleanRelationsStable={len(clean_stable)} '
              f'cleanRelationsLostInAny={len(clean_rel-clean_stable)} '
              f'cleanClassesStable={len(stable_clean_classes)} '
              f'cleanDirectStable={len(clean_edges&common)} '
              f'cleanDirectLostInAny={len(clean_edges-common)} '
              f'recoveredAmbiguousParentRelations={len(recovered)}')
        totals.update(dict(groups=1,solutions=len(snapshots),baselineEdges=len(original),
                           baselineCleanEdges=len(clean_edges),baselineCleanRelations=len(clean_rel),
                           baselineCleanClasses=len(clean),cleanClassesStable=len(stable_clean_classes),
                           cleanDirectStable=len(clean_edges&common),cleanDirectLostInAny=len(clean_edges-common),
                           baselineCleanRuns=b['runs'],baselineCleanRuns32=b['runs32'],
                           allSolutionsDirect=len(common),variableDirect=len(variable_direct),
                           neverDirect=len(never_direct),stableRelations=len(stable),
                           variableRelations=len(variable_rel),stableRuns=r['runs'],
                           stableRuns32=r['runs32'],cleanRelationsStable=len(clean_stable),
                           cleanRelationsLostInAny=len(clean_rel-clean_stable),
                           recoveredAmbiguousParentRelations=len(recovered),
                           stableRelationsViaAlternativePaths=len(stable-common_graph_rel)))
        totals['longestStableRun']=max(totals['longestStableRun'],r['longest'])
    print('M477_SUMMARY '+' '.join(f'{k}={totals[k]}' for k in sorted(totals))+
          ' checks=PASS searchComplete=1 selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M477_NOTE allProvenMinimumCardinalitySolutionsIncluded=1 '
          'stableMeansConditionalOnSelectedObservationGraph=1 '
          'transitiveRelationsNotIndependentEvidence=1 '
          'internalNegativeControlsUnavailable=1')


def selftest():
    a,b,c=(1,0),(2,10),(3,20)
    s1={(a,b),(b,c)}
    s2={(a,b),(a,c)}
    snaps=[(e,classes(adjacency(e)),relations(classes(adjacency(e)))) for e in (s1,s2)]
    direct,union,exact,stable,all_rel,comp,common_rel=consensus(snaps)
    require(len(direct)==1 and len(union)==3 and len(stable)==3
            and len(common_rel)==1 and len(comp)==len(exact)==1,
            'alternate route consensus')
    s3={(a,b)}
    snaps.append((s3,classes(adjacency(s3)),relations(classes(adjacency(s3)))))
    direct,_,exact,stable,_,comp,_=consensus(snaps)
    require(direct==stable==s3 and not exact and len(comp)==1,'split consensus')
    require(region_metrics({((1,i),(2,i+10),(3,i+20)) for i in range(40)})==
            dict(runs=1,runs32=1,longest=40),'region test')
    m476.selftest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path,nargs='?')
    parser.add_argument('--selftest',action='store_true')
    parser.add_argument('--max-states',type=int,default=250000)
    args=parser.parse_args()
    if args.max_states<1:
        parser.error('--max-states must be positive')
    selftest()
    if args.selftest:
        print('M477_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
