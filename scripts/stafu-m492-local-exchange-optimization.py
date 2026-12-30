#!/usr/bin/env python3
"""M492: improving one-restored/two-removed exchanges in fixed graph topology.

Start from the best M491 strategy and mask. Exhaust every improving
one-for-two exchange, greedily remove any newly feasible extra pairs,
and repeat until no improving exchange remains. This is a restricted
neighborhood optimum, not a global optimum or decoder validation.
"""
import argparse
from collections import Counter
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm491',Path(__file__).with_name('stafu-m491-pruning-order-sensitivity.py'))
m491=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m491)
m490,m489,m488,m485,m483,m473=m491.m490,m491.m489,m491.m488,m491.m485,m491.m483,m491.m473
require=m491.require
FULL=m491.FULL
TARGETS=m491.TARGETS


def start_selection(fixed,signatures,ev,values,target):
    """Repeat the M491 strategy/start selection, including its tie policy."""
    base=values[FULL]
    robust=m488.choose(values,target,True)[0]
    best={}
    for strategy in m491.STRATEGIES:
        outcomes={}
        for mode,mask in [('full',FULL),('robust',robust)]:
            if mode=='robust' and mask==FULL:
                outcomes[mode]=outcomes['full']
            else:
                outcomes[mode]=m491.prune(fixed,signatures,ev,mask,target,base,
                                         values[mask],strategy)
        mode=min(outcomes,key=lambda m:(m491.key(outcomes[m]),m))
        best[strategy]=outcomes[mode]
    winner=min(best,key=lambda s:(m491.key(best[s]),m491.STRATEGIES.index(s)))
    return winner,best[winner]


def best_exchange(original,ev,costs,removed,rows,base,target,counts):
    """Exhaust improving 1-for-2 moves, screening monotone infeasibility."""
    best=None
    keep=set(costs)-removed
    for restore in sorted(removed):
        counts['restoreTrials']+=1
        restored=m490.filter_topology(original,FULL,removed-{restore})
        restored_rows=ev.rows(restored)
        require(restored_rows[None][0]-rows[None][0]==costs[restore],'restore cost mismatch')
        require(all(restored_rows[f][1]>=rows[f][1] for f in rows),'restore closure monotonicity')
        require(m488.eligible(restored_rows,base,target,True),'restore violated threshold')
        singles={}
        for p in sorted(keep):
            after=ev.delete(restored,restored_rows,p)
            counts['singleScreenTrials']+=1
            require(restored_rows[None][0]-after[None][0]==costs[p],'single cost mismatch')
            if m488.eligible(after,base,target,True):
                singles[p]=after
        # If any single deletion already fails the threshold, every
        # double deletion involving it must also fail by monotonicity.
        for a,b in combinations(sorted(singles),2):
            gain=costs[a]+costs[b]-costs[restore]
            if gain<=0:
                counts['nonImprovingScreened']+=1
                continue
            first=m490.filter_topology(restored,FULL,{a})
            after=ev.delete(first,singles[a],b)
            counts['exchangeTrials']+=1
            require(rows[None][0]-after[None][0]==gain,'exchange cost mismatch')
            if not m488.eligible(after,base,target,True):
                continue
            counts['feasibleImprovingExchanges']+=1
            rank=(gain,after[None][1],restore,a,b)
            if best is None or rank>best[0]:
                best=(rank,restore,a,b,after)
    return best


def prune_more(original,ev,costs,removed,rows,base,target,counts):
    removed=set(removed)
    current=m490.filter_topology(original,FULL,removed)
    require(ev.rows(current)==rows,'exchange recount mismatch')
    extra=[]
    while True:
        candidates=[]
        for p in sorted(costs.keys()-removed):
            after=ev.delete(current,rows,p)
            counts['extraPruneTrials']+=1
            if m488.eligible(after,base,target,True):
                candidates.append((m491.rank('maxEdges',p,rows,after,base),p,after))
        if not candidates:
            return removed,rows,extra
        _,p,after=max(candidates)
        removed.add(p)
        extra.append(p)
        current=m490.filter_topology(current,FULL,{p})
        require(ev.rows(current)==after,'extra prune recount mismatch')
        rows=after


def optimize(fixed,signatures,ev,start,base,target,label=None):
    mask=start['mask']
    costs={p:sum(n for _,_,n in runs) for p,runs in m485.select(fixed,mask).items() if runs}
    original=m490.filter_topology(signatures,mask,set())
    removed=set(start['removed'])
    rows=start['rows']
    initial_edges=rows[None][0]
    counts=Counter()
    require(ev.rows(m490.filter_topology(original,FULL,removed))==rows,'invalid start state')
    require(m488.eligible(rows,base,target,True),'initial threshold failure')
    require(sum(costs[p] for p in costs.keys()-removed)==initial_edges,'initial cost mismatch')
    while True:
        counts['neighborhoodPasses']+=1
        best=best_exchange(original,ev,costs,removed,rows,base,target,counts)
        if best is None:
            break
        rank,restore,a,b,after=best
        old_edges=rows[None][0]
        removed=(removed-{restore})|{a,b}
        removed,rows,extra=prune_more(original,ev,costs,removed,after,base,target,counts)
        require(m488.eligible(rows,base,target,True),'accepted threshold failure')
        require(rows[None][0]<old_edges,'non-improving accepted exchange')
        require(rows[None][0]==sum(costs[p] for p in costs.keys()-removed),'accepted cost partition')
        counts.update(acceptedExchanges=1,extraPrunedPairs=len(extra))
        if label:
            complete,worst,low=m490.quality(rows,base)
            print(f'M492_EXCHANGE {label} step={counts["acceptedExchanges"]} '
                  f'restoredPair={m489.pair_name(restore)} removedPairs={m489.pair_name(a)},{m489.pair_name(b)} '
                  f'extraPairs={",".join(m489.pair_name(p) for p in extra) or "none"} '
                  f'exchangeSaving={rank[0]} netSaving={old_edges-rows[None][0]} '
                  f'finalEdges={rows[None][0]} completePct={m488.pct(complete)} '
                  f'worstFramePct={m488.pct(low)}',flush=True)
    current=m490.filter_topology(original,FULL,removed)
    require(ev.rows(current)==rows,'terminal recount mismatch')
    for p in sorted(costs.keys()-removed):
        after=ev.delete(current,rows,p)
        require(not m488.eligible(after,base,target,True),'nonminimal terminal state')
        counts['terminalDeletionChecks']+=1
    require(initial_edges>=rows[None][0] and
            sum(costs[p] for p in costs.keys()-removed)==rows[None][0],'terminal cost mismatch')
    return dict(rows=rows,removed=removed,mask=mask,terminalChecks=len(costs)-len(removed),
                counts=counts)


def audit(groups,partitions,anchors,limit):
    totals={t:Counter() for t in TARGETS}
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
            print(f'M492_SKIP {label} reason=noBaselineRelations')
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m491.Evaluator(frames)
        for target in TARGETS:
            strategy,start=start_selection(fixed,signatures,ev,values,target)
            name=f'{label} targetPct={target} mask={start["mask"]} startStrategy={strategy}'
            checks['independentGraphChecks']+=m491.verify(fixed,start['mask'],start['removed'],start['rows'])
            result=optimize(fixed,signatures,ev,start,base,target,name)
            checks['independentGraphChecks']+=m491.verify(fixed,result['mask'],result['removed'],result['rows'])
            checks.update(result['counts'])
            checks['selectionRuns']+=1
            complete,worst,low=m490.quality(result['rows'],base)
            a=start['rows'][None][0]
            b=result['rows'][None][0]
            print(f'M492_RESULT {name} startEdges={a} finalEdges={b} gainedEdges={a-b} '
                  f'acceptedExchanges={result["counts"]["acceptedExchanges"]} '
                  f'extraPrunedPairs={result["counts"]["extraPrunedPairs"]} '
                  f'removedPairs={len(result["removed"])} completePct={m488.pct(complete)} '
                  f'worstFramePct={m488.pct(low)} worstFrame={worst} '
                  f'deletionMinimal=1 improvingOneForTwoExhausted=1',flush=True)
            print(f'M492_CERTIFICATE {name} '+' '.join(f'{k}={v}' for k,v in sorted(result['counts'].items())),flush=True)
            m491.add_total(totals[target],result,base,target)
            totals[target].update(startEdges=a,gainedEdges=a-b)
        ev.vector.cache_clear()
        print(f'M492_CHECK {label} status=PASS',flush=True)
    for target,d in totals.items():
        d['savedVsFull']=d['fullEdges']-d['finalEdges']
        m488.m487.m482.emit('M492_TOTAL',f'targetPct={target}',d)
    m488.m487.m482.emit('M492_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M492_NOTE fixedM491BandMask=1 improvingOneForTwoOnly=1 '
          'extraGreedyPruning=1 noNeutralOrWorseIntermediateMoves=1 '
          'largerExchangeNeighborhoodNotExhausted=1 noOriginalBytesTested=1 '
          'sameFullReferencePerScenario=1 notIndependentPrediction=1')


def selftest():
    # Pair-disjoint components: a deletion-minimal starting selection
    # can still be improved by restoring one pair and deleting two.
    weights=[56,44,55,11,60,28,23,6,7,45,5,15,18,15,23]
    frames=tuple(range(1,7))
    fixed={p:[(1000*i,1000*i,8*n)] for i,(p,n) in
           enumerate(zip(combinations(frames,2),weights))}
    sig=m488.topology(fixed)
    ev=m491.Evaluator(frames)
    base=m489.scenarios(sig,FULL,frames)
    removed={(4,5)}
    rows=ev.rows(m490.filter_topology(sig,FULL,removed))
    require(m488.eligible(rows,base,90,True),'synthetic start invalid')
    require(all(not m488.eligible(m489.scenarios(m490.filter_topology(sig,FULL,removed),
                FULL,frames,p),base,90,True) for p in set(fixed)-removed),'synthetic start not minimal')
    start=dict(mask=FULL,removed=removed,rows=rows)
    out=optimize(fixed,sig,ev,start,base,90)
    require(out['rows'][None][0]<rows[None][0] and out['counts']['acceptedExchanges']>0,
            'synthetic exchange did not improve')
    m491.verify(fixed,FULL,out['removed'],out['rows'])
    m491.selftest()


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
        print('M492_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
