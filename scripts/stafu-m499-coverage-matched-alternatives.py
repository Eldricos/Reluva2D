#!/usr/bin/env python3
"""M499: coverage-matched graph selection alternatives to M494.

Compare four full-graph deletion orders and two full-pair repair orders
with the original M494 repaired selection. All alternatives meet the same
complete/single/double omission thresholds. Triple witnesses are measured
only afterward. Greedy outcomes are not global optima or decoder evidence.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm498',Path(__file__).with_name('stafu-m498-selection-concentration.py'))
m498=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m498)
m495,m494,m493,m491,m488,m485,m483,m473=(m498.m495,m498.m494,m498.m493,m498.m491,
                                        m498.m488,m498.m485,m498.m483,m498.m473)
m492=m495.m492
m490=m491.m490
require=m498.require
FULL=m498.FULL
TARGETS=m498.TARGETS
PRUNE=('maxEdges','minLoss','minWorstLoss','efficiency')
REPAIR=('maxGain','minCost')
FOCAL=m498.FOCAL


class Evaluator:
    """Incremental closure vector updates for full/single/double scenarios."""
    def __init__(self,frames):
        self.cases=((),*((f,) for f in sorted(frames)),*combinations(sorted(frames),2))
        self.vector=lru_cache(maxsize=50000)(self._vector)

    def _vector(self,sig):
        return tuple((a,len(b)) for a,b in (m493.closure(sig,p) for p in self.cases))

    def rows(self,signatures):
        sums=[[0,0] for _ in self.cases]
        for sig,n in signatures.items():
            for i,(e,r) in enumerate(self.vector(sig)):
                sums[i][0]+=e*n
                sums[i][1]+=r*n
        return {f:tuple(t) for f,t in zip(self.cases,sums)}

    def delete(self,signatures,before,pair):
        sums=[list(before[f]) for f in self.cases]
        for sig,n in signatures.items():
            if not any(e[:2]==pair for e in sig):
                continue
            kept=tuple(e for e in sig if e[:2]!=pair)
            for i,((e,r),(ne,nr)) in enumerate(zip(self.vector(sig),self.vector(kept))):
                sums[i][0]+=(ne-e)*n
                sums[i][1]+=(nr-r)*n
        return {f:tuple(t) for f,t in zip(self.cases,sums)}


def rank(strategy,pair,before,after,base):
    edge=before[()][0]-after[()][0]
    loss=sum(before[f][1]-after[f][1] for f in base)
    complete=before[()][1]-after[()][1]
    worst=max((Fraction(before[f][1]-after[f][1],base[f][1])
               for f in base if base[f][1]),default=Fraction(0))
    if strategy=='maxEdges':
        return edge,-complete,pair
    if strategy=='minLoss':
        return -loss,edge,-complete,pair
    if strategy=='minWorstLoss':
        return -worst,-loss,edge,-complete,pair
    if strategy=='efficiency':
        return int(loss==0),Fraction(edge,loss) if loss else Fraction(0),edge,-loss,pair
    raise ValueError('unknown prune strategy')


def prune(signatures,ev,costs,base,target,strategy):
    current=signatures
    rows=base
    removed=set()
    rejected=set()
    trials=0
    while True:
        candidates=[]
        for p in sorted(costs.keys()-removed-rejected):
            after=ev.delete(current,rows,p)
            trials+=1
            require(rows[()][0]-after[()][0]==costs[p],'pair cost mismatch')
            require(all(after[f][1]<=rows[f][1] for f in rows),'deletion monotonicity')
            if m494.deficit(after,base,target):
                rejected.add(p)
            else:
                candidates.append((rank(strategy,p,rows,after,base),p,after))
        if not candidates:
            break
        _,p,after=max(candidates)
        removed.add(p)
        current=m490.filter_topology(current,FULL,{p})
        require(ev.rows(current)==after,'prune delta recount')
        rows=after
    for p in costs.keys()-removed:
        require(m494.deficit(ev.delete(current,rows,p),base,target)>0,'not deletion minimal')
    require(not m494.deficit(rows,base,target),'infeasible pruning')
    require(base[()][0]-rows[()][0]==sum(costs[p] for p in removed),'prune cost partition')
    return dict(selection=m498.make_selection(FULL,removed),rows=rows,trials=trials,
                steps=len(removed),terminalChecks=len(costs)-len(removed))


def repair(model,source,base,target,strategy):
    mode='fullPair'
    costs=model.costs(mode)
    restored=set()
    initial=model.rows(restored,mode)
    rows=initial
    deficit=m494.deficit(rows,base,target)
    trials=0
    steps=0
    while deficit:
        candidates=[]
        for p in sorted(costs.keys()-restored):
            after=model.rows(restored|{p},mode)
            trials+=1
            require(after[()][0]-rows[()][0]==costs[p],'repair cost mismatch')
            gain=deficit-m494.deficit(after,base,target)
            if gain<=0:
                continue
            key=(gain,-costs[p],p) if strategy=='maxGain' else (-costs[p],gain,p)
            candidates.append((key,p,after))
        require(bool(candidates),'full restoration ceiling should be feasible')
        _,p,rows=max(candidates)
        restored.add(p)
        deficit=m494.deficit(rows,base,target)
        steps+=1
    for p in sorted(restored,key=lambda p:(-costs[p],p)):
        after=model.rows(restored-{p},mode)
        trials+=1
        if not m494.deficit(after,base,target):
            restored.remove(p)
            rows=after
    for p in restored:
        require(m494.deficit(model.rows(restored-{p},mode),base,target)>0,'not restoration minimal')
    require(not m494.deficit(rows,base,target),'infeasible repair')
    require(rows[()][0]-initial[()][0]==sum(costs[p] for p in restored),'repair cost partition')
    return dict(selection=m498.make_selection(source['mask'],source['removed'],restored,mode),
                rows=rows,trials=trials,steps=steps,terminalChecks=len(restored))


def profile(fixed,signatures,selection,rows,base,target,frames):
    counts,hist,rec=m498.profile(signatures,selection)
    require((counts['edges'],counts['relations'])==rows[()],'profile count mismatch')
    require(not m494.deficit(rows,base,target),'coverage threshold failure')
    _,single=m494.quality(rows,base,1)
    _,double=m494.quality(rows,base,2)
    d=dict(edges=counts['edges'],relations=counts['relations'],
           relativeOrder3=hist['relative',3]['components'],
           focalComponents=rec['relative',3][FOCAL],
           ordinaryFocal=rec['ordinary',3][FOCAL],
           minSinglePct=m488.pct(single),minDoublePct=m488.pct(double))
    if set(FOCAL)<=set(frames):
        a=m495.compare(signatures,selection['mask'],selection['removed'],
                       selection['restored'],selection['mode'],FOCAL)
        d['focalTriplePct']=m488.pct(m493.cov(a)) if m493.cov(a) is not None else 'NA'
        d['focalBridgeGap']=a['additionalBridgeGap']
    return d


def verify(fixed,selection,rows):
    return m494.verify(fixed,selection['mask'],selection['removed'],
                       dict(restored=selection['restored'],mode=selection['mode'],rows=rows))


def audit(groups,partitions,anchors,limit):
    checks=Counter()
    totals={(s,t):Counter() for s in ('M494',*('prune'+p for p in PRUNE),
                                    *('repair'+p for p in REPAIR),'bestEdges') for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        checks.update(groups=1,certificateTrials=cert)
        if not values[FULL][None][1]:
            print(f'M499_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=Evaluator(frames)
        base=ev.rows(signatures)
        single_ev=m491.Evaluator(frames)
        costs={p:sum(n for _,_,n in runs) for p,runs in fixed.items() if runs}
        require(sum(costs.values())==base[()][0],'full pair cost partition')
        verified=set()
        for target in TARGETS:
            name=f'{label} targetPct={target}'
            source,best=m495.select_repair(fixed,signatures,frames,single_ev,values,base,target)
            results={'M494':dict(selection=m498.make_selection(source['mask'],source['removed'],
                      best['restored'],best['mode']),rows=best['rows'])}
            for strategy in PRUNE:
                results['prune'+strategy]=prune(signatures,ev,costs,base,target,strategy)
            model=m494.Repair(signatures,frames,source['mask'],source['removed'])
            for strategy in REPAIR:
                results['repair'+strategy]=repair(model,source,base,target,strategy)
            profiles={}
            for strategy,out in results.items():
                sel=out['selection']
                rows=out['rows']
                token=(sel['mask'],sel['removed'],sel['restored'],sel['mode'])
                if token not in verified:
                    checks['independentGraphChecks']+=verify(fixed,sel,rows)
                    verified.add(token)
                d=profile(fixed,signatures,sel,rows,base,target,frames)
                profiles[strategy]=d
                checks['profiles']+=1
                if strategy!='M494':
                    checks.update(alternativeRuns=1,candidateTrials=out['trials'],
                                  acceptedSteps=out['steps'],terminalChecks=out['terminalChecks'])
                d['deltaVsM494']=d['edges']-best['rows'][()][0]
                m488.m487.m482.emit('M499_PROFILE',name+f' strategy={strategy}',d)
                totals[strategy,target].update(edges=d['edges'],relations=d['relations'],
                    focalComponents=d['focalComponents'],relativeOrder3=d['relativeOrder3'],
                    fullEdges=base[()][0])
            # Edge-cost winner only; do not select from the held-out focal
            # triple result, which would contaminate this comparison.
            winner=min(profiles,key=lambda s:(profiles[s]['edges'],-profiles[s]['relations'],s))
            d=profiles[winner]
            totals['bestEdges',target].update(edges=d['edges'],relations=d['relations'],
                focalComponents=d['focalComponents'],relativeOrder3=d['relativeOrder3'],
                fullEdges=base[()][0])
            print(f'M499_BEST {name} strategy={winner} edges={d["edges"]} '
                  f'deltaVsM494={d["deltaVsM494"]} focalComponents={d["focalComponents"]}',flush=True)
            model.vector.cache_clear()
        ev.vector.cache_clear()
        single_ev.vector.cache_clear()
        m498.witnesses.cache_clear()
        m493.closure.cache_clear()
        print(f'M499_CHECK {label} status=PASS',flush=True)
    for (strategy,target),d in totals.items():
        d['savedVsFull']=d['fullEdges']-d['edges']
        d['deltaVsM494']=d['edges']-totals['M494',target]['edges']
        m488.m487.m482.emit('M499_TOTAL',f'strategy={strategy} targetPct={target}',d)
    m488.m487.m482.emit('M499_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M499_NOTE matchedCoverageThresholdsNotExactEdgeBudgets=1 fullGraphPruneStrategies=4 '
          'fullPairRepairStrategies=2 focalTripleNotUsedForSelection=1 '
          'greedyMinimalNotGlobalOptimum=1 noOriginalBytesTested=1 notDecoderEvidence=1')


def selftest():
    # K5 can lose one diagonal and still preserve full closure under
    # single and double omissions; all strategies must stop feasibly.
    frames=tuple(range(1,6))
    fixed={p:[(0,0,32)] for p in combinations(frames,2)}
    sig=m488.topology(fixed)
    ev=Evaluator(frames)
    base=ev.rows(sig)
    costs={p:32 for p in fixed}
    for strategy in PRUNE:
        out=prune(sig,ev,costs,base,100,strategy)
        require(not m494.deficit(out['rows'],base,100),'synthetic prune coverage')
        verify(fixed,out['selection'],out['rows'])
    source=dict(mask=FULL,removed={(1,2),(1,3),(1,4)})
    model=m494.Repair(sig,frames,FULL,source['removed'])
    for strategy in REPAIR:
        out=repair(model,source,base,100,strategy)
        require(not m494.deficit(out['rows'],base,100),'synthetic repair coverage')
        verify(fixed,out['selection'],out['rows'])
    m498.selftest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path,nargs='?')
    p.add_argument('--selftest',action='store_true')
    p.add_argument('--max-states',type=int,default=250000)
    a=p.parse_args()
    if a.max_states<1:
        p.error('--max-states must be positive')
    selftest()
    if a.selftest:
        print('M499_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
