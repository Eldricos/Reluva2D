#!/usr/bin/env python3
"""M489: single frame-pair deletion sensitivity in fixed coordinate graphs.

Measure full and single-frame coverage against the M488 full baseline.
Individual feasible removals are not a jointly feasible removal set.
Only topology counts are emitted; no raw resource data or decoder work.
"""
import argparse
from collections import Counter
from fractions import Fraction
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm488',Path(__file__).with_name('stafu-m488-robust-adaptive-bands.py'))
m488=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m488)
m485,m483,m484,m473=m488.m485,m488.m483,m488.m484,m488.m473
require=m488.require
FULL=m488.FULL
TARGETS=m488.TARGETS


def scenarios(signatures,mask,frames,drop=None):
    """Return edge and closure counts before and after each frame omission."""
    rows={f:[0,0] for f in (None,*sorted(frames))}
    for sig,n in signatures.items():
        kept=tuple(e for e in sig if e[:2]!=drop)
        for f in rows:
            e,r=m488.closure(kept,mask,f)
            rows[f][0]+=e*n
            rows[f][1]+=r*n
    return {f:tuple(t) for f,t in rows.items()}


def describe(before,after,full,pair):
    removed=before[None][0]-after[None][0]
    require(removed>0,'empty deletion')
    for f,(e,r) in after.items():
        be,br=before[f]
        require(0<=e<=r<=br and e<=be,'deletion monotonicity')
        require(be-e==(0 if f in pair else removed),'edge deletion conservation')
        if f in pair:
            require(after[f]==before[f],'incident frame omission invariant')
    cov=m488.coverage(after,full,sorted(f for f in full if f is not None))
    worst,low=min(cov,key=lambda t:t[1],default=(None,Fraction(1)))
    full_cov=Fraction(after[None][1],full[None][1])
    loss={f:before[f][1]-after[f][1] for f in after}
    # Loss of closure is distinct from loss of the direct observations.
    return dict(removedEdges=removed,fullRelationsLost=loss[None],
                maxOmissionRelationsLost=max((n for f,n in loss.items() if f is not None),default=0),
                zeroLossAll=int(not any(loss.values())),
                completePct=m488.pct(full_cov),worstFramePct=m488.pct(low),
                worstFrame=worst if worst is not None else 'none',
                feasible90=int(m488.eligible(after,full,90,True)),
                feasible95=int(m488.eligible(after,full,95,True)))


def audit_mask(fixed,signatures,frames,mask,before,full):
    selected=m485.select(fixed,mask)
    require(scenarios(signatures,mask,frames)==before,'M488 baseline mismatch')
    result={}
    for pair,runs in sorted(selected.items()):
        if not runs:
            continue
        after=scenarios(signatures,mask,frames,pair)
        row=describe(before,after,full,pair)
        require(row['removedEdges']==sum(n for _,_,n in runs),'pair size mismatch')
        result[pair]=(row,after)
    require(sum(d['removedEdges'] for d,_ in result.values())==before[None][0],
            'pair partition mismatch')
    return result


def check_snapshot(fixed,mask,drop,rows):
    selected={p:r for p,r in m485.select(fixed,mask).items() if p!=drop}
    for f,(e,r) in rows.items():
        snap=m484.snapshot(selected if f is None else m488.m487.omit(selected,f))
        require(not snap[2] and (len(snap[1]),len(snap[3]))==(e,r),
                'independent snapshot mismatch')
    return len(rows)


def summary(label,mode,target,mask,result,before):
    field='feasible'+str(target)
    feasible=[(p,d) for p,(d,_) in result.items() if d[field]]
    zero=sum(d['zeroLossAll'] for d,_ in result.values())
    best=max(feasible,key=lambda t:(t[1]['removedEdges'],-t[1]['fullRelationsLost'],t[0]),default=None)
    print(f'M489_MODE {label} mode={mode} targetPct={target} mask={mask} '
          f'baseEdges={before[None][0]} baseRelations={before[None][1]} '
          f'activePairs={len(result)} feasiblePairs={len(feasible)} '
          f'criticalPairs={len(result)-len(feasible)} zeroLossPairs={zero} '
          f'bestPair={pair_name(best[0]) if best else "none"} '
          f'bestSingleSaving={best[1]["removedEdges"] if best else 0}',flush=True)
    return dict(activePairs=len(result),feasiblePairs=len(feasible),
                criticalPairs=len(result)-len(feasible),zeroLossPairs=zero,
                bestSingleSaving=best[1]['removedEdges'] if best else 0)


def pair_name(pair):
    return f'{pair[0]}:{pair[1]}'


def audit(groups,partitions,anchors,limit):
    total=Counter()
    pooled={(mode,t):Counter() for mode in ('full','robust') for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        base=values[FULL]
        total.update(groups=1,certificateTrials=cert)
        if not base[None][1]:
            print(f'M489_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        total['activeGroups']+=1
        signatures=m488.topology(fixed)
        old={t:m488.choose(values,t,False)[0] for t in TARGETS}
        robust={t:m488.choose(values,t,True)[0] for t in TARGETS}
        masks={FULL,*robust.values()}
        for t in TARGETS:
            # Aggregate changed-band edge costs by frame pair; not a joint
            # pair-removal claim, since M488 can exchange rather than add bands.
            o=m485.select(fixed,old[t])
            n=m485.select(fixed,robust[t])
            adds=removes=0
            for p in sorted(fixed):
                a=sum(r[2] for r in set(n[p])-set(o[p]))
                b=sum(r[2] for r in set(o[p])-set(n[p]))
                adds+=a
                removes+=b
                if a or b:
                    print(f'M489_CHANGE {label} targetPct={t} pair={pair_name(p)} '
                          f'addedEdges={a} removedEdges={b} netEdges={a-b}')
            require(adds-removes==values[robust[t]][None][0]-values[old[t]][None][0],
                    'band cost conservation')
            print(f'M489_CHANGE_TOTAL {label} targetPct={t} oldMask={old[t]} '
                  f'robustMask={robust[t]} addedEdges={adds} removedEdges={removes} '
                  f'netEdges={adds-removes}')
        results={}
        for mask in sorted(masks):
            result=audit_mask(fixed,signatures,frames,mask,values[mask],base)
            results[mask]=result
            total.update(maskAudits=1,pairTrials=len(result),
                         scenarioTrials=len(result)*len(base))
            for pair,(d,_) in sorted(result.items()):
                m488.m487.m482.emit('M489_PAIR',f'{label} mask={mask} pair={pair_name(pair)}',d)
            # Verify max single-saving eligible candidate for each target,
            # and the most disruptive by full-graph closure loss.
            candidates=set()
            for t in TARGETS:
                feasible=[p for p,(d,_) in result.items() if d['feasible'+str(t)]]
                if feasible:
                    candidates.add(max(feasible,key=lambda p:(result[p][0]['removedEdges'],
                                                               -result[p][0]['fullRelationsLost'],p)))
            if result:
                candidates.add(max(result,key=lambda p:(result[p][0]['fullRelationsLost'],
                                                        result[p][0]['maxOmissionRelationsLost'],p)))
            for p in sorted(candidates):
                total['independentSnapshotChecks']+=check_snapshot(fixed,mask,p,result[p][1])
        for t in TARGETS:
            for mode,mask in [('full',FULL),('robust',robust[t])]:
                pooled[mode,t].update(summary(label,mode,t,mask,results[mask],values[mask]))
        print(f'M489_CHECK {label} status=PASS',flush=True)
    for (mode,t),d in pooled.items():
        d['sumBestSingleSavingsAcrossGroups']=d.pop('bestSingleSaving',0)
        m488.m487.m482.emit('M489_TOTAL',f'mode={mode} targetPct={t}',d)
    m488.m487.m482.emit('M489_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',total)
    print('M489_NOTE onlyIndividualPairRemovals=1 noJointFeasibilityClaim=1 '
          'sumBestSingleSavingsAcrossIndependentGroupsOnly=1 '
          'sameFullReferencePerScenario=1 noOriginalBytesTested=1 '
          'feasibilityIsGraphSensitivityNotIndependentPrediction=1')


def selftest():
    # A triangle's direct pair is redundant on complete graph but not
    # after omitting the other frame. A path loses closure even unomitted.
    pairs={(1,2):[(0,10,32)],(2,3):[(10,20,32)],(1,3):[(0,20,32)]}
    frames=(1,2,3)
    sig=m488.topology(pairs)
    base=scenarios(sig,FULL,frames)
    res=audit_mask(pairs,sig,frames,FULL,base,base)
    for p,(d,rows) in res.items():
        require(d['removedEdges']==32 and d['fullRelationsLost']==0
                and d['maxOmissionRelationsLost']==32 and not d['zeroLossAll']
                and not d['feasible90'],'triangle frame robustness')
        check_snapshot(pairs,FULL,p,rows)
    path={p:r for p,r in pairs.items() if p!=(1,3)}
    sig=m488.topology(path)
    base=scenarios(sig,FULL,frames)
    res=audit_mask(path,sig,frames,FULL,base,base)
    require(all(d['fullRelationsLost']==64 for d,_ in res.values()),'path loss')
    m488.selftest()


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
        print('M489_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
