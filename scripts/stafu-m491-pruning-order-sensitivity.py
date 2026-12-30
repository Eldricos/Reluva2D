#!/usr/bin/env python3
"""M491: compare deterministic pair-pruning heuristics on fixed graph topology.

All strategies use identical full and single-frame coverage constraints.
No payload bytes or decoder behavior are examined. Greedy terminal
minimality is not global optimality or independent predictive validation.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm490',Path(__file__).with_name('stafu-m490-iterative-frame-pair-pruning.py'))
m490=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m490)
m489,m488,m485,m483,m484,m473=m490.m489,m490.m488,m490.m485,m490.m483,m490.m484,m490.m473
require=m490.require
FULL=m490.FULL
TARGETS=m490.TARGETS
STRATEGIES=('maxEdges','minLoss','minWorstLoss','efficiency')


class Evaluator:
    """Cache exact closure counts by component topology and omission."""
    def __init__(self,frames):
        self.cases=(None,*sorted(frames))
        self.vector=lru_cache(maxsize=100000)(self._vector)

    def _vector(self,sig):
        return tuple(m488.closure(sig,FULL,f) for f in self.cases)

    def rows(self,signatures):
        sums=[[0,0] for _ in self.cases]
        for sig,n in signatures.items():
            for i,(e,r) in enumerate(self.vector(sig)):
                sums[i][0]+=e*n
                sums[i][1]+=r*n
        return {f:tuple(t) for f,t in zip(self.cases,sums)}

    def delete(self,signatures,before,pair):
        # All components not containing the removed pair are unchanged.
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
    edge=before[None][0]-after[None][0]
    loss=[before[f][1]-after[f][1] for f in base]
    total=sum(loss)
    worst=max((Fraction(before[f][1]-after[f][1],base[f][1])
               for f in base if base[f][1]),default=Fraction(0))
    complete=before[None][1]-after[None][1]
    if strategy=='maxEdges':  # Exact M490 tie break.
        return edge,-complete,pair
    if strategy=='minLoss':
        return -total,edge,-complete,pair
    if strategy=='minWorstLoss':
        return -worst,-total,edge,-complete,pair
    if strategy=='efficiency':
        return int(total==0),Fraction(edge,total) if total else Fraction(0),edge,-total,pair
    raise ValueError('unknown strategy')


def prune(fixed,signatures,ev,mask,target,base,initial,strategy):
    current=m490.filter_topology(signatures,mask,set())
    rows=ev.rows(current)
    require(rows==initial and m488.eligible(rows,base,target,True),'invalid initial state')
    costs={p:sum(n for _,_,n in runs) for p,runs in m485.select(fixed,mask).items() if runs}
    require(sum(costs.values())==rows[None][0],'initial cost partition')
    removed=set()
    rejected=set()
    steps=[]
    trials=0
    while True:
        candidates=[]
        for p in sorted(costs.keys()-removed-rejected):
            after=ev.delete(current,rows,p)
            trials+=1
            d=m489.describe(rows,after,base,p)
            require(d['removedEdges']==costs[p],'candidate cost mismatch')
            if m488.eligible(after,base,target,True):
                candidates.append((rank(strategy,p,rows,after,base),p,after))
            else:
                rejected.add(p)
        if not candidates:
            break
        _,pair,after=max(candidates)
        removed.add(pair)
        current=m490.filter_topology(current,FULL,{pair})
        require(ev.rows(current)==after,'delta vs full topology recount')
        require(m488.eligible(after,base,target,True),'accepted infeasible state')
        rows=after
        steps.append(pair)
    for p in sorted(costs.keys()-removed):
        after=ev.delete(current,rows,p)
        require(not m488.eligible(after,base,target,True),'terminal feasible removal')
    require(removed|rejected==set(costs) and not removed&rejected,'terminal pair partition')
    require(initial[None][0]-rows[None][0]==sum(costs[p] for p in removed),'cost conservation')
    return dict(rows=rows,removed=removed,steps=steps,trials=trials,
                terminalChecks=len(costs)-len(removed),mask=mask)


def verify(fixed,mask,removed,rows):
    """Independent coordinate graph traversal, without topology compression."""
    chosen={p:r for p,r in m485.select(fixed,mask).items() if p not in removed}
    for f,(e,r) in rows.items():
        pairs=chosen if f is None else m488.m487.omit(chosen,f)
        adj=m484.m474.graph(pairs)
        direct=sum(map(len,adj.values()))//2
        relations=0
        for c in m484.m474.components(adj):
            n=len(c)
            require(len({frame for frame,_ in c})==n,'ambiguous final component')
            relations+=n*(n-1)//2
        require((direct,relations)==(e,r),'independent coordinate graph mismatch')
    return len(rows)


def key(result):
    rows=result['rows']
    return rows[None][0],-rows[None][1],result['mask'],tuple(result['steps'])


def add_total(total,result,base,target):
    rows=result['rows']
    total.update(fullEdges=base[None][0],finalEdges=rows[None][0],
                 fullRelations=base[None][1],finalRelations=rows[None][1],
                 removedPairs=len(result['removed']),remainingPairs=result['terminalChecks'],
                 frameTrials=sum(f is not None and base[f][1]>0 for f in base),
                 framePass=sum(f is not None and base[f][1]>0 and
                               100*rows[f][1]>=target*base[f][1] for f in base))


def audit(groups,partitions,anchors,limit):
    totals={(s,t):Counter() for s in (*STRATEGIES,'bestOverall') for t in TARGETS}
    fixed_totals={(s,mode,t):Counter() for s in STRATEGIES for mode in ('full','robust') for t in TARGETS}
    checks=Counter()
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        base=values[FULL]
        checks.update(groups=1,certificateTrials=cert)
        if not base[None][1]:
            print(f'M491_SKIP {label} reason=noBaselineRelations')
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=Evaluator(frames)
        validated=set()
        for target in TARGETS:
            robust=m488.choose(values,target,True)[0]
            best={}
            for strategy in STRATEGIES:
                outcomes={}
                for mode,mask in [('full',FULL),('robust',robust)]:
                    if mode=='robust' and mask==FULL:
                        result=outcomes['full']
                        checks['reusedRuns']+=1
                    else:
                        result=prune(fixed,signatures,ev,mask,target,base,values[mask],strategy)
                        checks.update(runs=1,candidateTrials=result['trials'],
                                      terminalChecks=result['terminalChecks'],acceptedSteps=len(result['steps']))
                    outcomes[mode]=result
                    token=(mask,frozenset(result['removed']))
                    if token not in validated:
                        checks['independentGraphChecks']+=verify(fixed,mask,result['removed'],result['rows'])
                        validated.add(token)
                    complete,worst,low=m490.quality(result['rows'],base)
                    print(f'M491_RESULT {label} targetPct={target} strategy={strategy} mode={mode} '
                          f'mask={mask} finalEdges={result["rows"][None][0]} '
                          f'finalRelations={result["rows"][None][1]} '
                          f'removedPairs={len(result["removed"])} completePct={m488.pct(complete)} '
                          f'worstFramePct={m488.pct(low)} worstFrame={worst} deletionMinimal=1',flush=True)
                    add_total(fixed_totals[strategy,mode,target],result,base,target)
                mode=min(outcomes,key=lambda m:(key(outcomes[m]),m))
                best[strategy]=outcomes[mode]
                add_total(totals[strategy,target],best[strategy],base,target)
            winner=min(best,key=lambda s:(key(best[s]),STRATEGIES.index(s)))
            result=best[winner]
            add_total(totals['bestOverall',target],result,base,target)
            complete,worst,low=m490.quality(result['rows'],base)
            print(f'M491_BEST {label} targetPct={target} strategy={winner} mask={result["mask"]} '
                  f'finalEdges={result["rows"][None][0]} '
                  f'gainVsMaxEdges={best["maxEdges"]["rows"][None][0]-result["rows"][None][0]} '
                  f'worstFramePct={m488.pct(low)}',flush=True)
        ev.vector.cache_clear()
        print(f'M491_CHECK {label} status=PASS',flush=True)
    for (strategy,mode,target),d in fixed_totals.items():
        m488.m487.m482.emit('M491_START_TOTAL',f'strategy={strategy} mode={mode} targetPct={target}',d)
    for (strategy,target),d in totals.items():
        d['savedVsFull']=d['fullEdges']-d['finalEdges']
        d['gainVsMaxEdges']=totals['maxEdges',target]['finalEdges']-d['finalEdges']
        m488.m487.m482.emit('M491_TOTAL',f'strategy={strategy} targetPct={target}',d)
    m488.m487.m482.emit('M491_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M491_NOTE sameFullReference=1 startMasksCompared=2 strategies=4 '
          'minLossSumsOverlappingScenarios=1 minWorstLossUsesNormalizedMarginalLoss=1 '
          'efficiencyUsesEdgeSavingsPerSummedRelationLoss=1 '
          'zeroLossPreferred=1 deletionMinimalNotGlobalOptimum=1 noOriginalBytesTested=1')


def selftest():
    p={(1,2):[(0,10,320)],(1,3):[(0,20,320)],(2,3):[(10,20,320)],
       (1,4):[(1000,1000,32)],(2,4):[(2000,2000,32)]}
    frames=(1,2,3,4)
    sig=m488.topology(p)
    ev=Evaluator(frames)
    base=m489.scenarios(sig,FULL,frames)
    for pair in p:
        require(ev.delete(sig,base,pair)==m489.scenarios(sig,FULL,frames,pair),'delta check')
    old=m490.prune(p,sig,frames,FULL,90,base,base)
    for strategy in STRATEGIES:
        out=prune(p,sig,ev,FULL,90,base,base,strategy)
        require(len(out['removed'])==1,'joint deletion constraint')
        verify(p,FULL,out['removed'],out['rows'])
        if strategy=='maxEdges':
            require(out['removed']==old['removed'] and out['rows']==old['rows'],'M490 tie break')
    m490.selftest()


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
        print('M491_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
