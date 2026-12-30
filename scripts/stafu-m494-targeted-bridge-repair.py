#!/usr/bin/env python3
"""M494: targeted restoration of frame-pair groups in fixed M492 graphs.

Require coverage of the full and every one-/two-frame omission graph.
Compare fixed-band restoration with entire-pair restoration. Greedy deficit
reduction per added edge, followed by redundant restoration removal, is
not a global optimum. All analysis is coordinate-graph topology only.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm493',Path(__file__).with_name('stafu-m493-double-frame-robustness.py'))
m493=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m493)
m492,m491,m488,m485,m483,m473=m493.m492,m493.m491,m493.m488,m493.m485,m493.m483,m493.m473
require=m493.require
FULL=m493.FULL
TARGETS=m493.TARGETS
MODES=('fixedBand','fullPair')


class Repair:
    def __init__(self,signatures,frames,mask,removed):
        self.signatures=signatures
        self.cases=((),*((f,) for f in sorted(frames)),*combinations(sorted(frames),2))
        self.mask=mask
        self.removed=frozenset(removed)
        self.vector=lru_cache(maxsize=60000)(self._vector)

    def _vector(self,sig):
        return tuple(m488.closure(tuple(e for e in sig if not set(e[:2]).intersection(omit)),
                                  FULL,None) for omit in self.cases)

    def rows(self,restored,mode):
        sums=[[0,0] for _ in self.cases]
        for sig,n in self.signatures.items():
            chosen=tuple(e for e in sig if (e[2]&self.mask and e[:2] not in self.removed)
                         or (e[:2] in restored and (mode=='fullPair' or e[2]&self.mask)))
            for i,(a,b) in enumerate(self.vector(chosen)):
                sums[i][0]+=a*n
                sums[i][1]+=b*n
        return {f:tuple(t) for f,t in zip(self.cases,sums)}

    def costs(self,mode):
        costs=Counter()
        for sig,n in self.signatures.items():
            for a,b,bit in sig:
                p=(a,b)
                if bit&self.mask and p not in self.removed:
                    continue
                if mode=='fullPair' or bit&self.mask:
                    costs[p]+=n
        return costs


def deficit(rows,base,target):
    return sum(max(0,(target*r+99)//100-rows[f][1]) for f,(_,r) in base.items())


def quality(rows,base,n):
    cov=[(f,Fraction(rows[f][1],base[f][1])) for f in base if len(f)==n and base[f][1]]
    return min(cov,key=lambda x:x[1],default=((),Fraction(1)))


def repair(model,base,initial,target,mode,label=None):
    costs=model.costs(mode)
    ceiling=model.rows(set(costs),mode)
    require(ceiling[()][0]-initial[()][0]==sum(costs.values()),'restoration cost partition')
    remaining=deficit(ceiling,base,target)
    if remaining:
        if label:
            p,low=quality(ceiling,base,2)
            print(f'M494_INFEASIBLE {label} mode={mode} ceilingEdges={ceiling[()][0]} '
                  f'ceilingDeficit={remaining} worstDoublePct={m488.pct(low)} worstPair={m493.pair_name(p)}',flush=True)
        return None
    restored=set()
    rows=initial
    trials=0
    steps=0
    d=deficit(rows,base,target)
    while d:
        candidates=[]
        for p in sorted(costs.keys()-restored):
            after=model.rows(restored|{p},mode)
            trials+=1
            require(after[()][0]-rows[()][0]==costs[p],'restoration marginal cost mismatch')
            require(all(rows[f][1]<=after[f][1]<=base[f][1] for f in base),
                    'restoration closure monotonicity')
            gain=d-deficit(after,base,target)
            if gain:
                candidates.append((Fraction(gain,costs[p]),gain,-costs[p],p,after))
        require(bool(candidates),'feasible ceiling but no marginal deficit improvement')
        _,gain,_,p,after=max(candidates)
        restored.add(p)
        rows=after
        d-=gain
        steps+=1
        if label:
            print(f'M494_RESTORE {label} mode={mode} step={steps} pair={m493.pair_name(p)} '
                  f'addedEdges={costs[p]} deficitReduction={gain} remainingDeficit={d}',flush=True)
    # Drop unnecessary restorations; high-cost groups first, until none
    # can be dropped. Recheck every survivor for restoration minimality.
    redundant=0
    for p in sorted(restored,key=lambda p:(-costs[p],p)):
        after=model.rows(restored-{p},mode)
        trials+=1
        if not deficit(after,base,target):
            restored.remove(p)
            rows=after
            redundant+=1
    for p in restored:
        require(deficit(model.rows(restored-{p},mode),base,target)>0,
                'unnecessary terminal restoration')
    require(not deficit(rows,base,target),'terminal threshold failure')
    require(rows[()][0]-initial[()][0]==sum(costs[p] for p in restored),'final cost partition')
    return dict(rows=rows,restored=restored,mode=mode,trials=trials,steps=steps,
                redundant=redundant,terminalChecks=len(restored))


def selected_pairs(fixed,mask,removed,restored,mode):
    return {p:[r for r in runs if ((1<<m485.band_index(r[2]))&mask and p not in removed)
             or (p in restored and (mode=='fullPair' or (1<<m485.band_index(r[2]))&mask))]
            for p,runs in fixed.items()}


def verify(fixed,mask,removed,result):
    pairs=selected_pairs(fixed,mask,removed,result['restored'],result['mode'])
    adj=m491.m484.m474.graph(pairs)
    for omit,row in result['rows'].items():
        require(m493.coordinate_counts(adj,omit)==row,'independent repair graph mismatch')
    return len(result['rows'])


def audit(groups,partitions,anchors,limit):
    counts=Counter()
    totals={t:Counter() for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        counts.update(groups=1,certificateTrials=cert)
        if not values[FULL][None][1]:
            print(f'M494_SKIP {label} reason=noBaselineRelations')
            continue
        counts['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m491.Evaluator(frames)
        full_model=Repair(signatures,frames,FULL,set())
        base=full_model.rows(set(),'fullPair')
        full_adj=m491.m484.m474.graph(fixed)
        for omit,row in base.items():
            require(m493.coordinate_counts(full_adj,omit)==row,'independent full graph mismatch')
            counts['independentFullChecks']+=1
        for target in TARGETS:
            strategy,start=m492.start_selection(fixed,signatures,ev,values,target)
            result=m492.optimize(fixed,signatures,ev,start,values[FULL],target)
            name=f'{label} targetPct={target} mask={result["mask"]}'
            model=Repair(signatures,frames,result['mask'],result['removed'])
            initial=model.rows(set(),'fixedBand')
            for f,row in result['rows'].items():
                require(initial[() if f is None else (f,)]==row,'M492 complete/single mismatch')
            for omit,row in initial.items():
                if len(omit)==2:
                    print(f'M494_BEFORE {name} pair={m493.pair_name(omit)} '
                          f'fullRelations={base[omit][1]} adaptiveRelations={row[1]}')
            before_fail=sum(100*initial[f][1]<target*r for f,(_,r) in base.items() if len(f)==2)
            outcomes=[]
            for mode in MODES:
                out=repair(model,base,initial,target,mode,name)
                if out is None:
                    counts['infeasibleCeilings']+=1
                    continue
                outcomes.append(out)
                counts.update(repairRuns=1,candidateTrials=out['trials'],restorationSteps=out['steps'],
                              redundantRestorations=out['redundant'],terminalRestorationChecks=out['terminalChecks'])
                counts['independentRepairChecks']+=verify(fixed,result['mask'],result['removed'],out)
                _,low=quality(out['rows'],base,2)
                print(f'M494_MODE {name} mode={mode} restoredPairs={len(out["restored"])} '
                      f'finalEdges={out["rows"][()][0]} '
                      f'addedEdges={out["rows"][()][0]-initial[()][0]} '
                      f'worstDoublePct={m488.pct(low)}',flush=True)
            require(bool(outcomes),'full-pair repair must be feasible')
            best=min(outcomes,key=lambda d:(d['rows'][()][0],-d['rows'][()][1],d['mode']))
            rows=best['rows']
            worst,low=quality(rows,base,2)
            _,single_low=quality(rows,base,1)
            require(low>=Fraction(target,100) and single_low>=Fraction(target,100),
                    'final coverage failure')
            print(f'M494_RESULT {name} mode={best["mode"]} startEdges={initial[()][0]} '
                  f'finalEdges={rows[()][0]} fullEdges={base[()][0]} '
                  f'addedEdges={rows[()][0]-initial[()][0]} restoredPairs={len(best["restored"])} '
                  f'failedBefore={before_fail} failedAfter=0 worstDoublePct={m488.pct(low)} '
                  f'worstPair={m493.pair_name(worst)} worstSinglePct={m488.pct(single_low)} '
                  f'restorationMinimal=1',flush=True)
            totals[target].update(startEdges=initial[()][0],finalEdges=rows[()][0],fullEdges=base[()][0],
                addedEdges=rows[()][0]-initial[()][0],restoredPairs=len(best['restored']),
                failedBefore=before_fail,doubleTrials=sum(len(f)==2 and r>0 for f,(_,r) in base.items()),
                doublePass=sum(len(f)==2 and r>0 and 100*rows[f][1]>=target*r for f,(_,r) in base.items()),
                singleTrials=sum(len(f)==1 and r>0 for f,(_,r) in base.items()),
                singlePass=sum(len(f)==1 and r>0 and 100*rows[f][1]>=target*r for f,(_,r) in base.items()))
            model.vector.cache_clear()
        ev.vector.cache_clear()
        full_model.vector.cache_clear()
        print(f'M494_CHECK {label} status=PASS',flush=True)
    for t,d in totals.items():
        d['savedVsFull']=d['fullEdges']-d['finalEdges']
        m488.m487.m482.emit('M494_TOTAL',f'targetPct={t}',d)
    m488.m487.m482.emit('M494_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',counts)
    print('M494_NOTE fixedStartingM492Selection=1 twoRestorationModes=1 '
          'greedyDeficitReductionPerEdge=1 restorationMinimalNotGlobalOptimum=1 '
          'summedDeficitsCountOverlappingScenarios=1 noOriginalBytesTested=1 '
          'doubleOmissionsUsedForRepairNotIndependentValidation=1')


def selftest():
    # A four-frame cycle needs both opposite diagonals to survive all
    # double omissions at 100%. Diagonals occupy an excluded band.
    fixed={p:[(0,0,48 if p in {(1,3),(2,4)} else 32)]
           for p in combinations(range(1,5),2)}
    frames=(1,2,3,4)
    sig=m488.topology(fixed)
    base=Repair(sig,frames,FULL,set()).rows(set(),'fullPair')
    model=Repair(sig,frames,1,set())
    initial=model.rows(set(),'fixedBand')
    require(repair(model,base,initial,100,'fixedBand') is None,'infeasible fixed band test')
    out=repair(model,base,initial,100,'fullPair')
    require(out['restored']=={(1,3),(2,4)} and out['rows']==base,'synthetic repair test')
    verify(fixed,1,set(),out)
    m493.selftest()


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
        print('M494_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
