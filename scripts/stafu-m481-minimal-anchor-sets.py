#!/usr/bin/env python3
"""M481: minimum anchor-label omissions in a coordinate observation graph.

Optimize omission count first, then retained direct edges among minimum
sets. This is a graph-consistency intervention, not a binary-match verdict.
"""
import argparse
from collections import Counter
import importlib.util
from itertools import combinations, product
from math import comb
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm476',Path(__file__).with_name('stafu-m476-minimal-ambiguity-sets.py'))
m476=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m476)
m475,m474,m473=m476.m475,m476.m474,m476.m473
require=m476.require


def prepare(pairs):
    edge_labels={}
    weights={}
    for (a,b),runs in sorted(pairs.items()):
        for i,(x,y,n) in enumerate(runs,1):
            label=(a,b,i)
            weights[label]=n
            for j in range(n):
                e=((a,x+j),(b,y+j))
                require(e not in edge_labels,'duplicate selected edge')
                edge_labels[e]=label
    parents=m475.parent_components(m474.graph(pairs))
    labels=sorted({edge_labels[e] for _,es,amb in parents if amb for e in es})
    code={label:1<<i for i,label in enumerate(labels)}
    graphs=[]
    constraints=set()
    for nodes,edges,amb in parents:
        if not amb:
            continue
        adj={u:[] for u in nodes}
        direct={u:{} for u in nodes}
        for u,v in edges:
            bit=code[edge_labels[u,v]]
            adj[u].append((v,bit))
            adj[v].append((u,bit))
            direct[u][v[0]]=v,bit
            direct[v][u[0]]=u,bit
        # Each edge in the path must be labeled by its actual anchor,
        # including the edge ending at the alternative coordinate.
        for u,neighbors in adj.items():
            for (v,x),(w,y) in combinations(neighbors,2):
                require(v[0]!=w[0],'non-injective edge')
                alt=direct[v].get(w[0])
                rev=direct[w].get(v[0])
                if alt is not None and alt[0]!=w:
                    constraints.add(x|y|alt[1])
                if rev is not None and rev[0]!=v:
                    constraints.add(x|y|rev[1])
        graphs.append(adj)
    return parents,edge_labels,weights,labels,graphs,constraints


def packing_family(constraints):
    """A disjoint necessary-cut family gives a valid cardinality lower bound."""
    used=0
    family=[]
    for c in sorted(constraints,key=lambda x:(x.bit_count(),x)):
        if not c&used:
            used |= c
            family.append(c)
    return family


def packing(constraints):
    return len(packing_family(constraints))


def optimize(labels,weights,graphs,constraints,seeds,limit):
    allmask=(1<<len(labels))-1
    best=len(labels)
    sol={allmask}
    seen=set()
    exhausted=True
    constraints=set(constraints)
    costs={1<<i:weights[p] for i,p in enumerate(labels)}
    def cost(mask):
        return sum(costs[b] for b in m476.bits(mask))

    def accept(mask):
        nonlocal best,sol
        n=mask.bit_count()
        if n<best:
            best,sol=n,{mask}
        elif n==best:
            sol.add(mask)

    for seed in seeds:
        require(not m476.conflict(graphs,seed),'infeasible initial solution')
        # Remove redundant labels from the feasible seed; try expensive first.
        for bit in sorted(m476.bits(seed),key=lambda b:(-costs[b],b)):
            trial=seed^bit
            if not m476.conflict(graphs,trial):
                seed=trial
        accept(seed)

    def search(mask):
        nonlocal exhausted
        n=mask.bit_count()
        if n>best or mask in seen:
            return
        if len(seen)>=limit:
            exhausted=False
            return
        seen.add(mask)
        remaining=[c for c in constraints if not c&mask]
        if n+packing(remaining)>best:
            return
        if not remaining:
            c=m476.conflict(graphs,mask)
            if not c:
                accept(mask)
                return
            constraints.add(c)
            remaining=[c]
        if n==best:
            return
        c=min(remaining,key=lambda x:(x.bit_count(),x))
        frequency=Counter(b for r in remaining for b in m476.bits(r))
        for b in sorted(m476.bits(c),key=lambda b:(-frequency[b],costs[b],b)):
            search(mask|b)
    search(0)
    return sorted(sol,key=lambda x:(cost(x),x)),best,exhausted,len(seen),constraints


def evaluate(parents,edge_labels,omitted):
    filtered=[(nodes,[e for e in es if edge_labels[e] not in omitted],amb)
              for nodes,es,amb in parents]
    base=m475.measure(parents)
    t=m475.measure(filtered)
    require(t['ambiguousNodes']==0 and t['persistentParents']==0,'nonconsistent solution')
    require(t['retainedNodes']+t['isolatedNodes']==base['retainedNodes'],'node conservation')
    require(t['resolvedWithMultiParents']+t['resolvedWithoutMultiParents']==
            base['ambiguousComponents'],'parent conservation')
    return base,t


def independent_valid(parents,edge_labels,omitted):
    """Independent union-find feasibility check, without witness search."""
    for nodes,es,ambiguous in parents:
        if not ambiguous:
            continue
        root={u:u for u in nodes}
        def find(u):
            while root[u]!=u:
                u=root[u]
            return u
        for u,v in es:
            if edge_labels[u,v] not in omitted:
                root[find(u)]=find(v)
        seen=set()
        for u in nodes:
            key=find(u),u[0]
            if key in seen:
                return False
            seen.add(key)
    return True


def exhaustive_check(parents,edge_labels,labels,best,sol,limit=10000):
    trials=sum(comb(len(labels),n) for n in range(best+1))
    if trials>limit:
        return 0
    found=set()
    for n in range(best+1):
        for indexes in combinations(range(len(labels)),n):
            if independent_valid(parents,edge_labels,{labels[i] for i in indexes}):
                require(n==best,'smaller exhaustive solution')
                found.add(sum(1<<i for i in indexes))
    require(found==set(sol),'exhaustive solution mismatch')
    return trials


def certificate_check(parents,edge_labels,labels,best,sol,constraints,limit=10000):
    # When the disjoint-path lower bound equals the incumbent, every
    # minimum solution must choose exactly one label from each path.
    # Enumerate that Cartesian product and use independent union-find.
    family=packing_family(constraints)
    if len(family)!=best:
        return 0
    options=[list(m476.bits(c)) for c in family]
    trials=1
    for opts in options:
        trials*=len(opts)
    if trials>limit:
        return 0
    found=set()
    for selected in product(*options):
        mask=sum(selected)
        omitted={labels[i] for i in range(len(labels)) if mask&(1<<i)}
        if independent_valid(parents,edge_labels,omitted):
            found.add(mask)
    require(found==set(sol),'certificate solution mismatch')
    return trials


def audit(groups,partitions,anchors,limit):
    total=Counter()
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        parents,edge_labels,weights,labels,graphs,constraints=prepare(pairs)
        pp,pw,pl,pg,pc=m476.prepare(pairs)
        pair_sols,pair_min,pair_done,_,_=m476.optimize(pl,pw,pg,pc,limit)
        require(pair_done,'M476 baseline search incomplete')
        pair_lost=sum(pw[p] for i,p in enumerate(pl) if pair_sols[0]&(1<<i))
        seeds=[]
        for mask in pair_sols:
            omitted_pairs={p for i,p in enumerate(pl) if mask&(1<<i)}
            seeds.append(sum(1<<i for i,p in enumerate(labels) if p[:2] in omitted_pairs))
        sol,best,complete,visited,final=optimize(labels,weights,graphs,constraints,seeds,limit)
        exhaustive=exhaustive_check(parents,edge_labels,labels,best,sol) if complete else 0
        lower=packing(final)
        cert=certificate_check(parents,edge_labels,labels,best,sol,final) if complete else 0
        require(lower<=best,'lower bound invalid')
        print(f'M481_GROUP {label} candidateAnchors={len(labels)} '
              f'initialConstraints={len(constraints)} finalConstraints={len(final)} '
              f'packingLowerBound={lower} visited={visited} minimumProven={int(complete)} '
              f'bestCardinality={best} bestSetsFound={len(sol)} '
              f'exhaustiveTrials={exhaustive} certificateTrials={cert} pairMinimum={pair_min} pairEdgesLost={pair_lost}')
        for rank,mask in enumerate(sol,1):
            omitted={p for i,p in enumerate(labels) if mask&(1<<i)}
            base,t=evaluate(parents,edge_labels,omitted)
            lost=sum(weights[p] for p in omitted)
            require(base['retainedEdges']-t['retainedEdges']==lost,'edge conservation')
            if rank==1:
                total.update(dict(groups=1,provenGroups=int(complete),visited=visited,
                                  exhaustiveTrials=exhaustive,certificateTrials=cert,anchorsOmitted=best,
                                  pairEdgesLost=pair_lost,anchorEdgesLost=lost,
                                  baselineEdges=base['retainedEdges'],
                                  retainedEdges=t['retainedEdges'],
                                  resolvedWithMultiParents=t['resolvedWithMultiParents'],
                                  resolvedWithoutMultiParents=t['resolvedWithoutMultiParents']))
            if rank<=10:
                names=','.join(f'{a}-{b}:{i}' for a,b,i in sorted(omitted)) or 'none'
                print(f'M481_SET {label} rank={rank} omittedAnchors={names} '
                      f'edgesLost={lost} edgeRetentionPct={m475.pct(t["retainedEdges"],base["retainedEdges"])} '
                      f'resolvedWithMultiParents={t["resolvedWithMultiParents"]} '
                      f'resolvedWithoutMultiParents={t["resolvedWithoutMultiParents"]} '
                      f'rescuedMultiNodes={t["rescuedMultiNodes"]}')
    print('M481_SUMMARY '+' '.join(f'{k}={total[k]}' for k in sorted(total))+
          f' searchComplete={int(total["groups"]==total["provenGroups"])} '
          'conservation=PASS selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M481_NOTE cardinalityFirstEvidenceSecond=1 '
          'notGlobalMinimumLostEdgesAcrossAllCardinalities=1 '
          'graphConsistencyNotProofOfAnchorFault=1 noBinaryMatchesTested=1')


def selftest():
    p={(1,2):[(0,10,4),(100,110,4)],(2,3):[(10,20,4),(110,120,4)],
       (1,3):[(0,21,4),(100,120,4)]}
    parents,edge_labels,w,labels,g,c=prepare(p)
    sol,k,done,_,_=optimize(labels,w,g,c,[],1000)
    require(k==1 and done and len(sol)==3,'triangle minimum')
    require(exhaustive_check(parents,edge_labels,labels,k,sol)>0,'exhaustive test')
    for mask in sol:
        base,t=evaluate(parents,edge_labels,{p for i,p in enumerate(labels) if mask&(1<<i)})
        require(base['retainedEdges']-t['retainedEdges']==4,'clean anchor preserved')
    p={(1,2):[(0,10,4)],(2,3):[(10,20,4)],
       (3,4):[(20,30,4)],(1,4):[(0,31,4)]}
    parents,edge_labels,w,labels,g,c=prepare(p)
    require(not c,'long cycle must have no triangle constraints')
    sol,k,done,_,_=optimize(labels,w,g,c,[],1000)
    require(k==1 and done and len(sol)==4,'long cycle minimum')
    exhaustive_check(parents,edge_labels,labels,k,sol)
    _,_,done,_,_=optimize(labels,w,g,c,[],1)
    require(not done,'budget test')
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
        print('M481_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
