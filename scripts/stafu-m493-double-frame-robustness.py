#!/usr/bin/env python3
"""M493: all two-frame omissions of fixed M492 coordinate graphs.

Compare the induced adaptive graph to the induced full graph for the same
omitted frames. No re-selection, rematching, raw bytes, or decoder work.
Overlapping omission scenarios are sensitivity tests, not independent samples.
"""
import argparse
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm492',Path(__file__).with_name('stafu-m492-local-exchange-optimization.py'))
m492=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m492)
m491,m490,m488,m485,m483,m473=m492.m491,m492.m490,m492.m488,m492.m485,m492.m483,m492.m473
require=m492.require
FULL=m492.FULL
TARGETS=m492.TARGETS


@lru_cache(maxsize=100000)
def closure(signature,omit):
    """Frame-only relationships within one unambiguous component."""
    parent={}
    def root(f):
        while parent[f]!=f:
            f=parent[f]
        return f
    direct=0
    for a,b,_ in signature:
        if a in omit or b in omit:
            continue
        direct+=1
        parent.setdefault(a,a)
        parent.setdefault(b,b)
        parent[root(a)]=root(b)
    components={}
    for f in parent:
        components.setdefault(root(f),[]).append(f)
    relations=frozenset(p for c in components.values() for p in combinations(sorted(c),2))
    return direct,relations


def compare(signatures,mask,removed,omit):
    totals=Counter()
    for sig,n in signatures.items():
        selected=tuple(e for e in sig if e[2]&mask and e[:2] not in removed)
        _,full_base=closure(sig,())
        _,adapt_base=closure(selected,())
        fd,fr=closure(sig,omit)
        ad,ar=closure(selected,omit)
        fs={p for p in full_base if not set(p).intersection(omit)}
        ads={p for p in adapt_base if not set(p).intersection(omit)}
        require(ar<=fr<=fs and ar<=ads<=fs and ad<=fd,'induced closure monotonicity')
        initial_gap=fr-ads
        bridge_gap=(fr&ads)-ar
        require(not initial_gap&bridge_gap and initial_gap|bridge_gap==fr-ar,
                'coverage gap partition failed')
        vals=dict(fullEdges=fd,fullRelations=len(fr),adaptiveEdges=ad,adaptiveRelations=len(ar),
                  fullEndpointRelations=len(fs),adaptiveEndpointRelations=len(ads),
                  fullBridgeLoss=len(fs-fr),adaptiveBridgeLoss=len(ads-ar),
                  baselineGap=len(initial_gap),additionalBridgeGap=len(bridge_gap))
        totals.update({k:v*n for k,v in vals.items()})
    require(totals['baselineGap']+totals['additionalBridgeGap']==
            totals['fullRelations']-totals['adaptiveRelations'],'aggregate gap conservation')
    return dict(totals)


def coordinate_counts(adj,omit):
    """Independent direct coordinate graph traversal; no topology aggregation."""
    seen=set()
    direct=0
    relations=0
    for u in adj:
        if u[0] in omit:
            continue
        direct+=sum(v[0] not in omit for v in adj[u])
        if u in seen:
            continue
        seen.add(u)
        stack=[u]
        frames=set()
        while stack:
            v=stack.pop()
            require(v[0] not in frames,'ambiguous induced component')
            frames.add(v[0])
            for w in adj[v]:
                if w[0] not in omit and w not in seen:
                    seen.add(w)
                    stack.append(w)
        n=len(frames)
        relations+=n*(n-1)//2
    require(direct%2==0,'undirected edge symmetry')
    return direct//2,relations


def check_counts(full_adj,adaptive_adj,omit,d):
    require(coordinate_counts(full_adj,omit)==(d['fullEdges'],d['fullRelations']),
            'independent full double-omission mismatch')
    require(coordinate_counts(adaptive_adj,omit)==(d['adaptiveEdges'],d['adaptiveRelations']),
            'independent adaptive double-omission mismatch')


def cov(d):
    return Fraction(d['adaptiveRelations'],d['fullRelations']) if d['fullRelations'] else None


def pair_name(pair):
    return ':'.join(map(str,pair))


def report_stats(label,target,rows):
    active=[(p,d,c) for p,d,c in rows if cov(d) is not None]
    require(bool(active),'no active two-frame omissions')
    worst,worst_d,_=min(active,key=lambda x:cov(x[1]))
    values=[cov(d) for _,d,_ in active]
    threshold=Fraction(target,100)
    passes=sum(v>=threshold for v in values)
    weighted=Fraction(sum(d['adaptiveRelations'] for _,d,_ in active),
                      sum(d['fullRelations'] for _,d,_ in active))
    print(f'M493_ROBUSTNESS {label} targetPct={target} trials={len(rows)} '
          f'nonemptyTrials={len(active)} passes={passes} failures={len(active)-passes} '
          f'coverageMin={m488.pct(min(values))} coverageMean={m488.pct(sum(values)/len(values))} '
          f'coverageMax={m488.pct(max(values))} coverageWeightedPct={m488.pct(weighted)} '
          f'worstPair={worst} additionalBridgeGapMax={max(d["additionalBridgeGap"] for _,d,_ in active)} '
          f'belowBothSingleTrials={sum(c for _,_,c in active)} '
          f'worstBaselineGap={worst_d["baselineGap"]} worstAdditionalBridgeGap={worst_d["additionalBridgeGap"]}',
          flush=True)


def audit(groups,partitions,anchors,limit):
    checks=Counter()
    pooled={t:[] for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        base=values[FULL]
        checks.update(groups=1,certificateTrials=cert)
        if not base[None][1]:
            print(f'M493_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m491.Evaluator(frames)
        full_adj=m491.m484.m474.graph(fixed)
        cases=list(combinations(sorted(frames),2))
        checks['fullDoubleScenarios']+=len(cases)
        # Validate full graph once per omission, then independently verify
        # every adaptive trial against coordinate-level traversal.
        full_counts={p:coordinate_counts(full_adj,p) for p in cases}
        checks['independentFullChecks']+=len(cases)
        for target in TARGETS:
            strategy,start=m492.start_selection(fixed,signatures,ev,values,target)
            result=m492.optimize(fixed,signatures,ev,start,base,target)
            name=f'{label} targetPct={target} mask={result["mask"]}'
            selected={p:r for p,r in m485.select(fixed,result['mask']).items()
                      if p not in result['removed']}
            adaptive_adj=m491.m484.m474.graph(selected)
            for f in (None,*sorted(frames)):
                d=compare(signatures,result['mask'],result['removed'],() if f is None else (f,))
                require((d['fullEdges'],d['fullRelations'])==base[f] and
                        (d['adaptiveEdges'],d['adaptiveRelations'])==result['rows'][f],
                        'M492 starting scenario mismatch')
                checks['m492ScenarioChecks']+=1
            print(f'M493_BASE {name} strategy={strategy} edges={result["rows"][None][0]} '
                  f'relations={result["rows"][None][1]} removedPairs={len(result["removed"])}',flush=True)
            rows=[]
            frame_fail=Counter()
            for p in cases:
                d=compare(signatures,result['mask'],result['removed'],p)
                require(full_counts[p]==(d['fullEdges'],d['fullRelations']),
                        'full graph crosscheck')
                require(coordinate_counts(adaptive_adj,p)==(d['adaptiveEdges'],d['adaptiveRelations']),
                        'adaptive graph crosscheck')
                checks['independentAdaptiveChecks']+=1
                checks['adaptiveDoubleTrials']+=1
                coverage=cov(d)
                singles=[Fraction(result['rows'][f][1],base[f][1]) for f in p if base[f][1]]
                below=bool(coverage is not None and len(singles)==2 and coverage<min(singles))
                passes=coverage is not None and coverage>=Fraction(target,100)
                if coverage is not None and not passes:
                    frame_fail.update(p)
                print(f'M493_OMIT {name} pair={pair_name(p)} '
                      f'coveragePct={m488.pct(coverage) if coverage is not None else "NA"} '
                      f'meetsTarget={int(passes)} belowBothSingles={int(below)} '+
                      ' '.join(f'{k}={v}' for k,v in sorted(d.items())))
                rows.append((pair_name(p),d,below))
                pooled[target].append((f'{group[0]}:{pair_name(p)}',d,below))
            report_stats(label,target,rows)
            for f,n in sorted(frame_fail.items()):
                print(f'M493_FAIL_FRAME {name} frame={f} failingPairs={n}')
        ev.vector.cache_clear()
        closure.cache_clear()
        print(f'M493_CHECK {label} status=PASS',flush=True)
    for target in TARGETS:
        report_stats('scope=pooled',target,pooled[target])
    m488.m487.m482.emit('M493_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M493_NOTE fixedM492Selection=1 noReselectionOrRematching=1 '
          'sameOmissionFullReference=1 overlappingTrialsNotIndependentSamples=1 '
          'doubleOmissionsNotUsedForSelection=1 noOriginalBytesTested=1')


def selftest():
    # Complete graph minus opposing diagonals is a cycle. Every single
    # omission preserves all surviving relationships, but opposite
    # double omissions disconnect the remaining two frames.
    fixed={p:[(0,0,32)] for p in combinations(range(1,5),2)}
    removed={(1,3),(2,4)}
    sig=m488.topology(fixed)
    full=m491.m484.m474.graph(fixed)
    adaptive=m491.m484.m474.graph({p:r for p,r in fixed.items() if p not in removed})
    for f in range(1,5):
        d=compare(sig,FULL,removed,(f,))
        require(cov(d)==1,'single omission cycle test')
        check_counts(full,adaptive,(f,),d)
    for p in combinations(range(1,5),2):
        d=compare(sig,FULL,removed,p)
        check_counts(full,adaptive,p,d)
        require(cov(d)==(0 if p in removed else 1),'double omission cycle test')
        if p in removed:
            require(d['baselineGap']==0 and d['additionalBridgeGap']==32,'bridge loss test')
    m492.selftest()
    closure.cache_clear()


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
        print('M493_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
