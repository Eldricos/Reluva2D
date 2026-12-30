#!/usr/bin/env python3
"""M476: exact bounded search for ambiguity-resolving pair omissions.

Only coordinate observations are used. Graph consistency after omission does
not establish that removed correspondences are incorrect or prove a codec.
"""
import argparse
from collections import Counter, deque
from itertools import combinations
from math import comb
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm475',Path(__file__).with_name('stafu-m475-ambiguity-source-isolation.py'))
m475=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m475)
m474,m473=m475.m474,m475.m473
require=m475.require


def bits(mask):
    while mask:
        bit=mask & -mask
        yield bit
        mask ^= bit


def witness_path(a,b,parents):
    """Pair-label mask on the tree path linking two same-frame nodes."""
    ancestor={a:0}
    mask=0
    while parents[a] is not None:
        a,bit=parents[a]
        mask |= bit
        ancestor[a]=mask
    mask=0
    while b not in ancestor:
        b,bit=parents[b]
        mask |= bit
    return mask | ancestor[b]


def conflict(graphs, omitted):
    """Return a surviving path linking distinct coordinates in one frame."""
    for adj in graphs:
        seen=set()
        for root in adj:
            if root in seen:
                continue
            seen.add(root)
            queue=deque([root])
            parents={root:None}
            by_frame={root[0]:root}
            while queue:
                u=queue.popleft()
                for v,label in adj[u]:
                    if label & omitted or v in seen:
                        continue
                    seen.add(v)
                    parents[v]=(u,label)
                    old=by_frame.get(v[0])
                    if old is not None:
                        return witness_path(v,old,parents)
                    by_frame[v[0]]=v
                    queue.append(v)
    return 0


def prepare(pairs):
    parents=m475.parent_components(m474.graph(pairs))
    weights={p:sum(n for _,_,n in runs) for p,runs in pairs.items()}
    # Pairs outside ambiguous parent components cannot help a minimal cut.
    labels=sorted({(u[0],v[0]) for _,edges,ambiguous in parents if ambiguous
                   for u,v in edges})
    code={p:1<<i for i,p in enumerate(labels)}
    graphs=[]
    constraints=set()
    for nodes,edges,ambiguous in parents:
        if not ambiguous:
            continue
        adj={u:[] for u in nodes}
        direct={u:{} for u in nodes}
        for u,v in edges:
            bit=code[u[0],v[0]]
            adj[u].append((v,bit))
            adj[v].append((u,bit))
            direct[u][v[0]]=v
            direct[v][u[0]]=u
        # Every conflicting triangle implies a mandatory cut of at least
        # one of its three pair labels, independent of other edges.
        for u,nbrs in adj.items():
            for i,(v,x) in enumerate(nbrs):
                for w,y in nbrs[i+1:]:
                    require(v[0]!=w[0],'non-injective edge')
                    alt=direct[v].get(w[0])
                    rev=direct[w].get(v[0])
                    if (alt is not None and alt!=w) or (rev is not None and rev!=v):
                        z=code[tuple(sorted((v[0],w[0])))]
                        constraints.add(x|y|z)
        graphs.append(adj)
    return parents,weights,labels,graphs,constraints


def optimize(labels,weights,graphs,constraints,limit):
    """Branch on a necessary cut; exhaust every eligible branch up to limit."""
    allmask=(1<<len(labels))-1
    best=len(labels)
    solutions={allmask}
    seen=set()
    exhausted=True
    costs={1<<i:weights[p] for i,p in enumerate(labels)}
    constraints=set(constraints)

    def cost(mask):
        return sum(costs[b] for b in bits(mask))

    # Cheap feasible upper bounds, without assuming one-frame omission works.
    for f in sorted({f for p in labels for f in p}):
        mask=sum(1<<i for i,p in enumerate(labels) if f in p)
        if not conflict(graphs,mask):
            n=mask.bit_count()
            if n<best:
                best,solutions=n,{mask}
            elif n==best:
                solutions.add(mask)

    def search(mask):
        nonlocal best,solutions,exhausted
        n=mask.bit_count()
        if n>best or mask in seen:
            return
        if len(seen)>=limit:
            exhausted=False
            return
        seen.add(mask)
        violated=min((c for c in constraints if not c&mask),
                     key=lambda c:(c.bit_count(),c),default=0)
        if not violated:
            violated=conflict(graphs,mask)
            if not violated:
                if n<best:
                    best,solutions=n,{mask}
                elif n==best:
                    solutions.add(mask)
                return
            constraints.add(violated)
        if n==best:
            return
        for bit in sorted(bits(violated),key=lambda b:(costs[b],b)):
            search(mask|bit)
    search(0)
    ordered=sorted(solutions,key=lambda mask:(cost(mask),mask))
    return ordered, best, exhausted, len(seen), len(constraints)


def exhaustive_check(parents, labels, best, solutions, limit=10000):
    """Independent union-find check of all subsets up to the reported minimum."""
    trials=sum(comb(len(labels),n) for n in range(best+1))
    if trials>limit:
        return 0
    ambiguous=[p for p in parents if p[2]]

    def valid(omitted):
        for nodes,edges,_ in ambiguous:
            roots={u:u for u in nodes}
            def find(u):
                while roots[u]!=u:
                    u=roots[u]
                return u
            for u,v in edges:
                if (u[0],v[0]) not in omitted:
                    roots[find(u)]=find(v)
            seen=set()
            for u in nodes:
                key=(find(u),u[0])
                if key in seen:
                    return False
                seen.add(key)
        return True

    found=set()
    for n in range(best+1):
        for indexes in combinations(range(len(labels)),n):
            if valid({labels[i] for i in indexes}):
                require(n==best,'exhaustive search found a smaller set')
                found.add(sum(1<<i for i in indexes))
    require(found==set(solutions),'exhaustive solution set mismatch')
    return trials


def evaluate(parents, omitted):
    filtered=[(nodes,[(u,v) for u,v in edges if (u[0],v[0]) not in omitted],ambiguous)
              for nodes,edges,ambiguous in parents]
    base=m475.measure(parents)
    t=m475.measure(filtered)
    require(t['ambiguousNodes']==0 and t['persistentParents']==0,'solution not consistent')
    require(t['retainedNodes']+t['isolatedNodes']==base['retainedNodes'],
            'node conservation')
    require(t['resolvedWithMultiParents']+t['resolvedWithoutMultiParents']==
            base['ambiguousComponents'],'parent conservation')
    return base,t


def audit(groups,partitions,anchors,limit):
    total=Counter()
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        parents,weights,labels,graphs,constraints=prepare(pairs)
        solutions,best,exhausted,visited,added=optimize(labels,weights,graphs,constraints,limit)
        trials=exhaustive_check(parents,labels,best,solutions) if exhausted else 0
        total['exhaustiveTrials']+=trials
        total['groups']+=1
        total['visited']+=visited
        total['provenGroups']+=exhausted
        total['omissions']+=best
        print(f'M476_GROUP {label} candidatePairs={len(labels)} '
              f'initialConstraints={len(constraints)} finalConstraints={added} '
              f'visited={visited} exhaustiveTrials={trials} minimumProven={int(exhausted)} '
              f'bestCardinality={best} bestSetsFound={len(solutions)}')
        for rank,mask in enumerate(solutions,1):
            omitted={labels[i] for i in range(len(labels)) if mask&(1<<i)}
            base,t=evaluate(parents,omitted)
            lost=sum(weights[p] for p in omitted)
            require(base['retainedEdges']-t['retainedEdges']==lost,'edge conservation')
            if rank==1:
                total['retainedEdges']+=t['retainedEdges']
                total['baselineEdges']+=base['retainedEdges']
                total['resolvedWithMultiParents']+=t['resolvedWithMultiParents']
                total['resolvedWithoutMultiParents']+=t['resolvedWithoutMultiParents']
            # All minimum-cardinality solutions are evaluated; only the
            # highest evidence-retention ten are printed.
            if rank<=10:
                names=','.join(f'{a}-{b}' for a,b in sorted(omitted)) or 'none'
                print(f'M476_SET {label} rank={rank} omit={names} '
                      f'edgesRemoved={lost} edgeRetentionPct='
                      f'{m475.pct(t["retainedEdges"],base["retainedEdges"])} '
                      f'ambiguousParents={base["ambiguousComponents"]} '
                      f'resolvedWithMultiParents={t["resolvedWithMultiParents"]} '
                      f'resolvedWithoutMultiParents={t["resolvedWithoutMultiParents"]} '
                      f'rescuedMultiNodes={t["rescuedMultiNodes"]} '
                      f'isolatedNodes={t["isolatedNodes"]}')
    print('M476_SUMMARY '+' '.join(f'{k}={total[k]}' for k in sorted(total))+
          f' searchComplete={int(total["groups"]==total["provenGroups"])} '
          'conservation=PASS selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M476_NOTE minimumIsForWholePairOmissionsOnly=1 '
          'evidenceRetentionOptimizedAmongMinimumCardinalitySets=1 '
          'graphConsistencyNotProofOfFault=1 internalNegativeControlsUnavailable=1')


def selftest():
    p={(1,2):[(0,10,4)],(2,3):[(10,20,4)],(1,3):[(0,21,4)]}
    parents,w,labels,g,c=prepare(p)
    sol,k,complete,_,_=optimize(labels,w,g,c,1000)
    require(k==1 and complete and len(sol)==3,'triangle minimum')
    for mask in sol:
        evaluate(parents,{labels[i] for i in range(len(labels)) if mask&(1<<i)})
    # Longer cycle, with no contradictory direct triangle.
    p={(1,2):[(0,10,4)],(2,3):[(10,20,4)],
       (3,4):[(20,30,4)],(1,4):[(0,31,4)]}
    parents,w,labels,g,c=prepare(p)
    require(not c,'unexpected triangle')
    sol,k,complete,_,_=optimize(labels,w,g,c,1000)
    require(k==1 and complete and len(sol)==4,'long cycle minimum')
    # Compare branch search with exhaustive enumeration on overlapping cycles.
    p[(1,3)]=[(0,21,4)]
    parents,w,labels,g,c=prepare(p)
    sol,k,complete,_,_=optimize(labels,w,g,c,1000)
    brute=[x for x in range(1<<len(labels)) if not conflict(g,x)]
    minimum=min(x.bit_count() for x in brute)
    require(complete and k==minimum and set(sol)=={
        x for x in brute if x.bit_count()==minimum},'exhaustive crosscheck')
    _,_,complete,_,_=optimize(labels,w,g,c,1)
    require(not complete,'budget test')
    m475.selftest()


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
        print('M476_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
