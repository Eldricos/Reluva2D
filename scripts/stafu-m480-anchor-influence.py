#!/usr/bin/env python3
"""M480: exact local graph effects of single-anchor removal/one-bit shift.

Operates on M472 coordinate metadata, not resource bytes. Ambiguity
propagation is a graph sensitivity measurement, not a match error rate.
"""
import argparse
from collections import Counter, defaultdict
import importlib.util
from pathlib import Path
from statistics import mean, median

spec=importlib.util.spec_from_file_location(
    'm478',Path(__file__).with_name('stafu-m478-synthetic-negative-controls.py'))
m478=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m478)
m474,m473=m478.m474,m478.m473
require=m473.require
KEYS=('edges','nodes','closedWedges','wedges','ambiguousEdges')


def edge_set(adj):
    return {(u,v) for u,ns in adj.items() for v in ns if u<v}


def adjacency(edges):
    adj=defaultdict(set)
    for u,v in edges:
        adj[u].add(v)
        adj[v].add(u)
    return adj


def measure(edges):
    adj=adjacency(edges)
    ambiguous=set()
    for c in m474.components(adj):
        if len({u[0] for u in c})!=len(c):
            ambiguous.update((u,v) for u in c for v in adj[u] if u<v)
    t=Counter(edges=len(edges),nodes=len(adj),ambiguousEdges=len(ambiguous),
              closedWedges=sum(len(adj[u]&adj[v]) for u,v in edges),
              wedges=sum(len(ns)*(len(ns)-1)//2 for ns in adj.values()))
    return t,ambiguous


def prepare(pairs):
    adj=m474.graph(pairs)
    all_edges=edge_set(adj)
    node_parent={}
    components=[]
    baseline=Counter()
    all_ambiguous=set()
    for c in m474.components(adj):
        index=len(components)
        node_parent.update((u,index) for u in c)
        edges={(u,v) for u in c for v in adj[u] if u<v}
        t,amb=measure(edges)
        components.append((edges,t,amb))
        baseline.update(t)
        all_ambiguous.update(amb)
    return all_edges,node_parent,components,baseline,all_ambiguous


def anchor_edges(pair,run):
    a,b=pair
    x,y,n=run
    return {((a,x+i),(b,y+i)) for i in range(n)}


def intervention(prepared,removed,added,full_check=False):
    all_edges,node_parent,components,baseline,all_ambiguous=prepared
    require(removed<=all_edges and not (added&(all_edges-removed)),
            'invalid intervention edge set')
    affected={node_parent[u] for e in removed|added for u in e if u in node_parent}
    original=set()
    old=Counter()
    old_amb=set()
    for i in affected:
        edges,t,amb=components[i]
        original.update(edges)
        old.update(t)
        old_amb.update(amb)
    changed=(original-removed)|added
    new,new_amb=measure(changed)
    result=Counter({k:new[k]-old[k] for k in KEYS})
    surviving=original&changed
    result['newAmbiguousExistingEdges']=len((new_amb-old_amb)&surviving)
    result['resolvedAmbiguousExistingEdges']=len((old_amb-new_amb)&surviving)
    result['removedAmbiguousEdges']=len(old_amb-changed)
    result['addedAmbiguousEdges']=len(new_amb-original)
    result['affectedOriginalEdges']=len(original)
    require(result['edges']==len(added-removed)-len(removed-added),'edge conservation')
    require(result['ambiguousEdges']==result['newAmbiguousExistingEdges']-
            result['resolvedAmbiguousExistingEdges']-result['removedAmbiguousEdges']+
            result['addedAmbiguousEdges'],'ambiguity conservation')
    if full_check:
        rebuilt,rebuilt_amb=measure((all_edges-removed)|added)
        require(all(result[k]==rebuilt[k]-baseline[k] for k in KEYS),
                'full graph metric mismatch')
        require(result['newAmbiguousExistingEdges']==len((rebuilt_amb-all_ambiguous)&
                   (all_edges-removed|added)&all_edges),'full graph new ambiguity mismatch')
    return result


def shifts(bounds,runs,i):
    gaps=m473.gaps(bounds,runs)
    x,y,n=runs[i]
    for side in (0,1):
        for d in (-1,1):
            if (gaps[i][side] if d<0 else gaps[i+1][side])>=1:
                yield side,d,(x+d if side==0 else x,y+d if side==1 else y,n)


def summary(label,kind,records):
    if not records:
        return
    ds=[r[-1]['ambiguousEdges'] for r in records]
    ns=[r[-1]['newAmbiguousExistingEdges'] for r in records]
    rs=[r[-1]['resolvedAmbiguousExistingEdges'] for r in records]
    cs=[r[-1]['closedWedges'] for r in records]
    print(f'M480_RESULT {label} kind={kind} trials={len(records)} '
          f'ambiguityIncreaseTrials={sum(d>0 for d in ds)} '
          f'ambiguityDecreaseTrials={sum(d<0 for d in ds)} '
          f'ambiguityUnchangedTrials={sum(d==0 for d in ds)} '
          f'ambiguityDeltaMedian={median(ds):.2f} ambiguityDeltaMean={mean(ds):.2f} '
          f'ambiguityDeltaMin={min(ds)} ambiguityDeltaMax={max(ds)} '
          f'newAmbiguousExistingMean={mean(ns):.2f} newAmbiguousExistingMax={max(ns)} '
          f'resolvedExistingMean={mean(rs):.2f} resolvedExistingMax={max(rs)} '
          f'closedWedgeDeltaMean={mean(cs):.2f}')


def audit(groups,partitions,anchors):
    totals=Counter()
    global_records={'remove':[],'shift':[]}
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        prepared=prepare(pairs)
        baseline=prepared[3]
        if not baseline['edges']:
            print(f'M480_SKIP {label} reason=noSelectedEdges')
            continue
        independent=m478.graph_metrics(pairs)
        require(all(baseline[k]==independent[k] for k in KEYS),'baseline crosscheck')
        print(f'M480_BASE {label} edges={baseline["edges"]} '
              f'ambiguousEdges={baseline["ambiguousEdges"]} nodes={baseline["nodes"]}',flush=True)
        records={'remove':[],'shift':[]}
        for pair,runs in sorted(pairs.items()):
            bounds=partitions[(*group,*pair)]
            for i,run in enumerate(runs):
                removed=anchor_edges(pair,run)
                verify=not records['remove'] or i==len(runs)-1 and pair==max(pairs)
                t=intervention(prepared,removed,set(),verify)
                totals['fullChecks']+=verify
                records['remove'].append((pair,i+1,run[2],'none',t))
                tested=0
                for side,d,new in shifts(bounds,runs,i):
                    verify=not records['shift']
                    t=intervention(prepared,removed,anchor_edges(pair,new),verify)
                    totals['fullChecks']+=verify
                    records['shift'].append((pair,i+1,run[2],f'{side}:{d}',t))
                    tested+=1
                totals['anchors']+=1
                totals['shiftEligibleAnchors']+=bool(tested)
        for kind,rs in records.items():
            summary(label,kind,rs)
            totals[kind+'Trials']+=len(rs)
            global_records[kind].extend(rs)
            metric='resolvedAmbiguousExistingEdges' if kind=='remove' else 'newAmbiguousExistingEdges'
            ranked=sorted(rs,key=lambda r:(-r[-1][metric],r[0],r[1],r[3]))[:5]
            for rank,(pair,i,n,change,t) in enumerate(ranked,1):
                print(f'M480_RANK {label} kind={kind} rank={rank} pair={pair[0]}-{pair[1]} '
                      f'anchor={i} bits={n} change={change} '
                      f'ambiguityDelta={t["ambiguousEdges"]} '
                      f'newAmbiguousExisting={t["newAmbiguousExistingEdges"]} '
                      f'resolvedAmbiguousExisting={t["resolvedAmbiguousExistingEdges"]} '
                      f'closedWedgeDelta={t["closedWedges"]} '
                      f'affectedOriginalEdges={t["affectedOriginalEdges"]}')
    for kind,rs in global_records.items():
        summary('scope=pooled',kind,rs)
    print('M480_SUMMARY '+' '.join(f'{k}={totals[k]}' for k in sorted(totals))+
          ' invariants=PASS fullGraphCrosscheck=PASS selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M480_NOTE oneAnchorAtATime=1 shiftOneEndpointOneBit=1 '
          'allFeasibleNonoverlappingUnitShifts=1 noBinaryMatchesTested=1 '
          'propagationNotAnchorErrorRate=1')


def selftest():
    pairs={(1,2):[(0,10,4)],(2,3):[(10,20,4)],(1,3):[(0,20,4)]}
    prep=prepare(pairs)
    removed=anchor_edges((1,3),pairs[1,3][0])
    t=intervention(prep,removed,set(),True)
    require(t['closedWedges']==-12 and t['ambiguousEdges']==0,'removal triangle')
    t=intervention(prep,removed,anchor_edges((1,3),(0,21,4)),True)
    require(t['ambiguousEdges']==12 and t['newAmbiguousExistingEdges']==8 and
            t['addedAmbiguousEdges']==4,'shift triangle')
    pairs[1,3]=[(0,21,4)]
    prep=prepare(pairs)
    t=intervention(prep,anchor_edges((1,3),pairs[1,3][0]),set(),True)
    require(t['resolvedAmbiguousExistingEdges']==8 and t['ambiguousEdges']==-12,
            'ambiguity resolution')
    require(len(list(shifts((0,5,0,5),[(0,0,4)],0)))==2,'boundary shift')
    m478.selftest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path,nargs='?')
    parser.add_argument('--selftest',action='store_true')
    args=parser.parse_args()
    selftest()
    if args.selftest:
        print('M480_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)))
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
