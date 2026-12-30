#!/usr/bin/env python3
"""M495: triple-frame omission stress test of fixed M494 repaired graphs.

Rebuild the previous selections using only complete/single/double scenarios,
then hold them fixed. Triple omissions are not used for selection. All
measurements concern coordinate-graph topology, not payloads or decoding.
"""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm494',Path(__file__).with_name('stafu-m494-targeted-bridge-repair.py'))
m494=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m494)
m493,m492,m491,m488,m485,m483,m473=m494.m493,m494.m492,m494.m491,m494.m488,m494.m485,m494.m483,m494.m473
require=m494.require
FULL=m494.FULL
TARGETS=m494.TARGETS


def select_repair(fixed,signatures,frames,ev,values,base,target):
    strategy,start=m492.start_selection(fixed,signatures,ev,values,target)
    source=m492.optimize(fixed,signatures,ev,start,values[FULL],target)
    model=m494.Repair(signatures,frames,source['mask'],source['removed'])
    initial=model.rows(set(),'fixedBand')
    for f,row in source['rows'].items():
        require(initial[() if f is None else (f,)]==row,'M492 source mismatch')
    outcomes=[]
    for mode in m494.MODES:
        result=m494.repair(model,base,initial,target,mode)
        if result is not None:
            outcomes.append(result)
    require(bool(outcomes),'no feasible M494 repair')
    best=min(outcomes,key=lambda d:(d['rows'][()][0],-d['rows'][()][1],d['mode']))
    model.vector.cache_clear()
    return source,best


def compare(signatures,mask,removed,restored,mode,omit):
    totals=Counter()
    omitted=set(omit)
    for sig,n in signatures.items():
        selected=tuple(e for e in sig if (e[2]&mask and e[:2] not in removed)
                       or (e[:2] in restored and (mode=='fullPair' or e[2]&mask)))
        _,full_base=m493.closure(sig,())
        _,adapt_base=m493.closure(selected,())
        fd,fr=m493.closure(sig,omit)
        ad,ar=m493.closure(selected,omit)
        fs={p for p in full_base if not omitted.intersection(p)}
        ads={p for p in adapt_base if not omitted.intersection(p)}
        require(ar<=fr<=fs and ar<=ads<=fs and ad<=fd,'induced closure monotonicity')
        baseline_gap=fr-ads
        bridge_gap=(fr&ads)-ar
        require(not baseline_gap&bridge_gap and baseline_gap|bridge_gap==fr-ar,
                'gap partition')
        d=dict(fullEdges=fd,fullRelations=len(fr),adaptiveEdges=ad,adaptiveRelations=len(ar),
               fullEndpointRelations=len(fs),adaptiveEndpointRelations=len(ads),
               fullBridgeLoss=len(fs-fr),adaptiveBridgeLoss=len(ads-ar),
               baselineGap=len(baseline_gap),additionalBridgeGap=len(bridge_gap))
        totals.update({k:v*n for k,v in d.items()})
    require(totals['baselineGap']+totals['additionalBridgeGap']==
            totals['fullRelations']-totals['adaptiveRelations'],'aggregate gap partition')
    return dict(totals)


def stats(label,target,rows):
    active=[(p,d,b) for p,d,b in rows if m493.cov(d) is not None]
    if not active:
        print(f'M495_SKIP {label} targetPct={target} reason=noRemainingRelations')
        return
    worst,w,_=min(active,key=lambda t:m493.cov(t[1]))
    covs=[m493.cov(d) for _,d,_ in active]
    n=sum(d['adaptiveRelations'] for _,d,_ in active)
    den=sum(d['fullRelations'] for _,d,_ in active)
    passes=sum(c>=Fraction(target,100) for c in covs)
    print(f'M495_ROBUSTNESS {label} targetPct={target} trials={len(rows)} nonemptyTrials={len(active)} '
          f'passes={passes} failures={len(active)-passes} '
          f'coverageMin={m488.pct(min(covs))} coverageMean={m488.pct(sum(covs)/len(covs))} '
          f'coverageMax={m488.pct(max(covs))} coverageWeightedPct={m488.pct(Fraction(n,den))} '
          f'worstTriple={worst} belowAllConstituentDoubles={sum(b for _,_,b in active)} '
          f'worstBaselineGap={w["baselineGap"]} worstAdditionalBridgeGap={w["additionalBridgeGap"]} '
          f'maxAdditionalBridgeGap={max(d["additionalBridgeGap"] for _,d,_ in active)}',flush=True)


def audit(groups,partitions,anchors,limit):
    checks=Counter()
    pooled={t:[] for t in TARGETS}
    totals={t:Counter() for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        checks.update(groups=1,certificateTrials=cert)
        if not values[FULL][None][1]:
            print(f'M495_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m491.Evaluator(frames)
        full_model=m494.Repair(signatures,frames,FULL,set())
        base=full_model.rows(set(),'fullPair')
        full_adj=m491.m484.m474.graph(fixed)
        triples=list(combinations(sorted(frames),3))
        full_counts={p:m493.coordinate_counts(full_adj,p) for p in triples}
        checks['independentFullChecks']+=len(triples)
        for target in TARGETS:
            source,result=select_repair(fixed,signatures,frames,ev,values,base,target)
            mask=source['mask']
            removed=source['removed']
            restored=result['restored']
            mode=result['mode']
            name=f'{label} targetPct={target} mask={mask} mode={mode}'
            selected=m494.selected_pairs(fixed,mask,removed,restored,mode)
            adaptive_adj=m491.m484.m474.graph(selected)
            for f,row in result['rows'].items():
                d=compare(signatures,mask,removed,restored,mode,f)
                require((d['fullEdges'],d['fullRelations'])==base[f] and
                        (d['adaptiveEdges'],d['adaptiveRelations'])==row,
                        'M494 prior scenario mismatch')
                require(100*row[1]>=target*base[f][1],'M494 coverage failure')
                checks['m494ScenarioChecks']+=1
            _,double_low=m494.quality(result['rows'],base,2)
            print(f'M495_BASE {name} edges={result["rows"][()][0]} '
                  f'relations={result["rows"][()][1]} restoredPairs={len(restored)} '
                  f'worstDoublePct={m488.pct(double_low)}',flush=True)
            totals[target]['edges']+=result['rows'][()][0]
            rows=[]
            for p in triples:
                d=compare(signatures,mask,removed,restored,mode,p)
                require(full_counts[p]==(d['fullEdges'],d['fullRelations']),
                        'independent full triple count mismatch')
                require(m493.coordinate_counts(adaptive_adj,p)==(d['adaptiveEdges'],d['adaptiveRelations']),
                        'independent adaptive triple count mismatch')
                checks['independentAdaptiveChecks']+=1
                checks['adaptiveTripleTrials']+=1
                coverage=m493.cov(d)
                doubles=[Fraction(result['rows'][q][1],base[q][1])
                         for q in combinations(p,2) if base[q][1]]
                below=bool(coverage is not None and len(doubles)==3 and coverage<min(doubles))
                passes=coverage is not None and coverage>=Fraction(target,100)
                triple=m493.pair_name(p)
                print(f'M495_OMIT {name} triple={triple} '
                      f'coveragePct={m488.pct(coverage) if coverage is not None else "NA"} '
                      f'meetsTarget={int(passes)} belowAllConstituentDoubles={int(below)} '+
                      ' '.join(f'{k}={v}' for k,v in sorted(d.items())))
                rows.append((triple,d,below))
                pooled[target].append((f'{group[0]}:{triple}',d,below))
            stats(label,target,rows)
        ev.vector.cache_clear()
        full_model.vector.cache_clear()
        m493.closure.cache_clear()
        print(f'M495_CHECK {label} status=PASS',flush=True)
    for target in TARGETS:
        stats('scope=pooled',target,pooled[target])
        m488.m487.m482.emit('M495_BASE_TOTAL',f'targetPct={target}',totals[target])
    m488.m487.m482.emit('M495_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M495_NOTE fixedM494Repair=1 tripleOmissionsNotUsedForSelection=1 '
          'sameOmissionFullReference=1 overlappingTrialsNotIndependentSamples=1 '
          'noReselectionOrRematching=1 noOriginalBytesTested=1')


def selftest():
    # K5 minus a single edge retains complete relationships on all
    # single and double omissions, but the remaining two vertices may
    # be disconnected after a triple omission.
    frames=tuple(range(1,6))
    fixed={p:[(0,0,32)] for p in combinations(frames,2)}
    removed={(1,2)}
    sig=m488.topology(fixed)
    full=m491.m484.m474.graph(fixed)
    adaptive=m491.m484.m474.graph({p:r for p,r in fixed.items() if p not in removed})
    for n in (1,2,3):
        for omit in combinations(frames,n):
            d=compare(sig,FULL,removed,set(),'fixedBand',omit)
            m493.check_counts(full,adaptive,omit,d)
            fail=omit==(3,4,5)
            require(m493.cov(d)==(0 if fail else 1),'triple cut synthetic test')
            if fail:
                require(d['baselineGap']==0 and d['additionalBridgeGap']==32,'triple bridge gap test')
    m494.selftest()
    m493.closure.cache_clear()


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
        print('M495_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
