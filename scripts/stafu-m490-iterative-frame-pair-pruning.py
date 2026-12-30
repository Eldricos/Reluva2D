#!/usr/bin/env python3
"""M490: deterministic iterative pruning of whole frame-pair groups.

Use fixed, refined coordinate graph topology only. Each deletion preserves
the original full-graph threshold in the complete and all single-frame
omission scenarios. The result is deletion-minimal, not a global optimum.
"""
import argparse
from collections import Counter
from fractions import Fraction
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm489',Path(__file__).with_name('stafu-m489-frame-pair-contribution.py'))
m489=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m489)
m488,m485,m483,m484,m473=m489.m488,m489.m485,m489.m483,m489.m484,m489.m473
require=m489.require
FULL=m489.FULL
TARGETS=m489.TARGETS


def filter_topology(signatures,mask,removed):
    out=Counter()
    for sig,n in signatures.items():
        kept=tuple(e for e in sig if e[2]&mask and e[:2] not in removed)
        if kept:
            out[kept]+=n
    return out


def quality(rows,base):
    cov=m488.coverage(rows,base,sorted(f for f in base if f is not None))
    worst,low=min(cov,key=lambda item:item[1],default=(None,Fraction(1)))
    complete=Fraction(rows[None][1],base[None][1])
    return complete,worst,low


def prune(fixed,signatures,frames,mask,target,base,initial,label=None):
    costs={p:sum(n for _,_,n in runs) for p,runs in m485.select(fixed,mask).items() if runs}
    original=filter_topology(signatures,mask,set())
    current=original
    rows=m489.scenarios(current,FULL,frames)
    require(rows==initial,'starting coverage mismatch')
    require(m488.eligible(rows,base,target,True),'infeasible starting mask')
    require(sum(costs.values())==rows[None][0],'initial pair cost mismatch')
    removed=set()
    rejected=set()
    history=[]
    evaluations=0
    while True:
        feasible=[]
        best_cost=None
        # Max saving, then minimum complete-graph closure loss, then
        # descending pair order: identical tie break to M489 first choice.
        for p in sorted(costs.keys()-removed-rejected,key=lambda p:(-costs[p],p)):
            if best_cost is not None and costs[p]<best_cost:
                break
            after=m489.scenarios(current,FULL,frames,p)
            evaluations+=1
            d=m489.describe(rows,after,base,p)
            require(d['removedEdges']==costs[p],'pair cost changed')
            if not m488.eligible(after,base,target,True):
                # Connectivity is monotone under edge deletion: once
                # infeasible, this candidate remains infeasible later.
                rejected.add(p)
                continue
            best_cost=costs[p]
            feasible.append((p,d,after))
        if not feasible:
            break
        p,d,after=max(feasible,key=lambda t:(t[1]['removedEdges'],-t[1]['fullRelationsLost'],t[0]))
        removed.add(p)
        current=filter_topology(current,FULL,{p})
        require(m489.scenarios(current,FULL,frames)==after,'accepted state mismatch')
        require(m488.eligible(after,base,target,True),'accepted infeasible step')
        rows=after
        history.append((p,d,rows))
        if label:
            print(f'M490_STEP {label} step={len(history)} pair={m489.pair_name(p)} '
                  f'removedEdges={costs[p]} remainingEdges={rows[None][0]} '
                  f'completePct={d["completePct"]} worstFramePct={d["worstFramePct"]} '
                  f'worstFrame={d["worstFrame"]}',flush=True)
    # Explicitly certify deletion-minimality of final state, including
    # all earlier monotone rejections.
    for p in sorted(costs.keys()-removed):
        after=m489.scenarios(current,FULL,frames,p)
        d=m489.describe(rows,after,base,p)
        require(not m488.eligible(after,base,target,True),'remaining feasible deletion')
    require(initial[None][0]-rows[None][0]==sum(costs[p] for p in removed),'cost conservation')
    require(removed|rejected==set(costs) and not removed&rejected,'terminal pair partition')
    return dict(rows=rows,removed=removed,history=history,initial=initial,
                evaluations=evaluations,terminalChecks=len(costs)-len(removed),
                initialPairs=len(costs))


def verify(fixed,mask,removed,rows):
    selected={p:r for p,r in m485.select(fixed,mask).items() if p not in removed}
    for f,(e,r) in rows.items():
        snap=m484.snapshot(selected if f is None else m488.m487.omit(selected,f))
        require(not snap[2] and (len(snap[1]),len(snap[3]))==(e,r),
                'independent coordinate snapshot mismatch')
    return len(rows)


def audit(groups,partitions,anchors,limit):
    counts=Counter()
    totals={(mode,t):Counter() for mode in ('full','robust','bestStart') for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        base=values[FULL]
        counts.update(groups=1,certificateTrials=cert)
        if not base[None][1]:
            print(f'M490_SKIP {label} reason=noBaselineRelations')
            continue
        counts['activeGroups']+=1
        signatures=m488.topology(fixed)
        for target in TARGETS:
            robust=m488.choose(values,target,True)[0]
            results={}
            for mode,mask in [('full',FULL),('robust',robust)]:
                name=f'{label} mode={mode} targetPct={target} mask={mask}'
                # Identical starting masks and target produce identical results.
                if mode=='robust' and mask==FULL:
                    result=results['full']
                    counts['reusedStartRuns']+=1
                else:
                    result=prune(fixed,signatures,frames,mask,target,base,values[mask],name)
                    counts.update(startRuns=1,candidateTrials=result['evaluations'],
                                  terminalChecks=result['terminalChecks'],
                                  acceptedSteps=len(result['history']))
                    counts['independentSnapshotChecks']+=verify(fixed,mask,result['removed'],result['rows'])
                    if result['history']:
                        p,_,rows=result['history'][0]
                        counts['independentSnapshotChecks']+=verify(fixed,mask,{p},rows)
                results[mode]=result
                rows=result['rows']
                complete,worst,low=quality(rows,base)
                first=result['history'][0][1]['removedEdges'] if result['history'] else 0
                initial_edges=result['initial'][None][0]
                print(f'M490_RESULT {name} startEdges={initial_edges} finalEdges={rows[None][0]} '
                      f'fullEdges={base[None][0]} savedVsStart={initial_edges-rows[None][0]} '
                      f'firstSaving={first} removedPairs={len(result["removed"])} '
                      f'remainingPairs={result["terminalChecks"]} completePct={m488.pct(complete)} '
                      f'worstFramePct={m488.pct(low)} worstFrame={worst} deletionMinimal=1',flush=True)
            best=min(results,key=lambda mode:(results[mode]['rows'][None][0],
                     -results[mode]['rows'][None][1],mode))
            print(f'M490_BEST_START {label} targetPct={target} mode={best}',flush=True)
            for mode,result in [('full',results['full']),('robust',results['robust']),('bestStart',results[best])]:
                rows=result['rows']
                totals[mode,target].update(fullEdges=base[None][0],
                    startEdges=result['initial'][None][0],finalEdges=rows[None][0],
                    fullRelations=base[None][1],finalRelations=rows[None][1],
                    firstSavings=result['history'][0][1]['removedEdges'] if result['history'] else 0,
                    removedPairs=len(result['removed']),remainingPairs=result['terminalChecks'],
                    frameTrials=sum(f is not None and base[f][1]>0 for f in base),
                    framePass=sum(f is not None and base[f][1]>0 and
                                  100*rows[f][1]>=target*base[f][1] for f in base))
        print(f'M490_CHECK {label} status=PASS',flush=True)
    for (mode,target),d in totals.items():
        d['savedVsFull']=d['fullEdges']-d['finalEdges']
        d['savedVsStart']=d['startEdges']-d['finalEdges']
        m488.m487.m482.emit('M490_TOTAL',f'mode={mode} targetPct={target}',d)
    m488.m487.m482.emit('M490_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',counts)
    print('M490_NOTE greedyMaxEdgeSaving=1 monotoneRejection=1 deletionMinimalNotGlobalOptimum=1 '
          'twoStartingMasksCompared=1 bestStartPerGroup=1 noOriginalBytesTested=1 '
          'sameFullReferencePerScenario=1 notIndependentPrediction=1')


def selftest():
    # Disjoint dense triangle and path; full coverage requires every
    # triangle edge under single-frame omissions. At 90%, both small
    # isolated edges can be individually feasible but not jointly feasible.
    p={(1,2):[(0,10,320)],(1,3):[(0,20,320)],(2,3):[(10,20,320)],
       (1,4):[(1000,1000,32)],(2,4):[(2000,2000,32)]}
    frames=(1,2,3,4)
    sig=m488.topology(p)
    base=m489.scenarios(sig,FULL,frames)
    res=prune(p,sig,frames,FULL,90,base,base)
    require(len(res['removed'])==1 and res['terminalChecks']==4,'joint constraint test')
    verify(p,FULL,res['removed'],res['rows'])
    res=prune(p,sig,frames,FULL,100,base,base)
    require(not res['removed'],'strict floor test')
    m489.selftest()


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
        print('M490_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
