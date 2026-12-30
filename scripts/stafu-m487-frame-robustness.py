#!/usr/bin/env python3
"""M487: frame-omission robustness of fixed full and adaptive coordinate graphs.

Recompute M486 selections on the full input, then hold selections fixed.
Compare induced graphs after each frame omission; this is sensitivity,
not independent held-out prediction or binary-match validation.
"""
import argparse
from collections import Counter
import importlib.util
from pathlib import Path
from statistics import mean

spec=importlib.util.spec_from_file_location(
    'm486',Path(__file__).with_name('stafu-m486-resource-adaptive-bands.py'))
m486=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m486)
m485,m483,m482,m473=m486.m485,m486.m483,m486.m482,m486.m473
m484=m485.m484
require=m486.require
TARGETS=(90,95)


def omit(pairs,frame):
    return {p:runs for p,runs in pairs.items() if frame not in p}


def remaining(relations,frame):
    return {e for e in relations if e[0][0]!=frame and e[1][0]!=frame}


def compare(full_base,full_after,base,after,frame):
    fb,fe,fa,fr=full_base
    ft,fde,fda,fdr=full_after
    b,be,ba,br=base
    t,e,a,r=after
    require(not(fa or fda or ba or a),'ambiguous refined graph')
    require(be<=fe and br<=fr and e<=fde and r<=fdr,'adaptive subset failure')
    require(fde==remaining(fe,frame) and e==remaining(be,frame),'edge omission mismatch')
    full_survivors=remaining(fr,frame)
    adaptive_survivors=remaining(br,frame)
    require(fdr<=full_survivors and r<=adaptive_survivors,'closure omission mismatch')
    baseline_gap=fdr-adaptive_survivors
    bridge_gap=(fdr&adaptive_survivors)-r
    require(not baseline_gap&bridge_gap and baseline_gap|bridge_gap==fdr-r,
            'coverage gap partition failed')
    return dict(fullEdges=len(fde),fullRelations=len(fdr),
                fullEndpointRelations=len(full_survivors),
                fullBridgeRelationsLost=len(full_survivors-fdr),
                adaptiveEdges=len(e),adaptiveRelations=len(r),
                adaptiveEndpointRelations=len(adaptive_survivors),
                adaptiveBridgeRelationsLost=len(adaptive_survivors-r),
                baselineCoverageGap=len(baseline_gap),
                additionalBridgeGap=len(bridge_gap),
                fullRuns32=ft['runs32'],adaptiveRuns32=t['runs32'],
                fullLongest=ft['longest'],adaptiveLongest=t['longest'])


def stats(label,target,rows):
    active=[(frame,t) for frame,t in rows if t['fullRelations']]
    coverage=[100*t['adaptiveRelations']/t['fullRelations'] for frame,t in active]
    if not active:
        print(f'M487_SKIP {label} targetPct={target} reason=noRemainingRelations')
        return
    worst,t=min(active,key=lambda item:item[1]['adaptiveRelations']/item[1]['fullRelations'])
    n=sum(t['adaptiveRelations'] for _,t in active)
    d=sum(t['fullRelations'] for _,t in active)
    additional=sum(t['additionalBridgeGap'] for _,t in active)
    print(f'M487_ROBUSTNESS {label} targetPct={target} trials={len(rows)} '
          f'nonemptyTrials={len(active)} meetsTarget={sum(100*t["adaptiveRelations"]>=target*t["fullRelations"] for _,t in active)} '
          f'coverageMin={min(coverage):.4f} coverageMean={mean(coverage):.4f} '
          f'coverageMax={max(coverage):.4f} coverageWeightedPct={m482.m475.pct(n,d)} '
          f'worstFrame={worst} additionalBridgeGapSum={additional} '
          f'additionalBridgeGapMax={max(t["additionalBridgeGap"] for _,t in active)}')


def audit(groups,partitions,anchors,limit):
    pooled={target:[] for target in TARGETS}
    checks=Counter()
    baseline_totals={target:Counter() for target in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,certificate,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,evaluations=m485.group_audit(fixed,True)
        checks.update(dict(groups=1,certificateTrials=certificate,
                           selectionSubsets=len(values),selectionSnapshots=evaluations))
        if not values[m485.FULL]['consistentRelations']:
            print(f'M487_SKIP {label} reason=noBaselineRelations')
            continue
        full_base=m484.snapshot(fixed)
        choices={}
        bases={}
        rows={target:[] for target in TARGETS}
        for target in TARGETS:
            mask,_=m486.choose(values,target)
            choices[target]=m485.select(fixed,mask)
            bases[target]=m484.snapshot(choices[target])
            t=bases[target][0]
            require(t['directEdges']==values[mask]['directEdges'] and
                    t['consistentRelations']==values[mask]['baselineRelationsRetained'],
                    'M486 selection crosscheck')
            baseline_totals[target].update(dict(edges=t['directEdges'],
                                               relations=t['consistentRelations']))
            print(f'M487_BASE {label} targetPct={target} bands={m485.names(mask)} '
                  f'edges={t["directEdges"]} relations={t["consistentRelations"]}',flush=True)
        for frame in sorted(frames):
            full_after=m484.snapshot(omit(fixed,frame))
            checks['fullFrameTrials']+=1
            for target in TARGETS:
                after=m484.snapshot(omit(choices[target],frame))
                t=compare(full_base,full_after,bases[target],after,frame)
                rows[target].append((frame,t))
                pooled[target].append((f'{group[0]}:{frame}',t))
                checks['adaptiveFrameTrials']+=1
                m482.emit('M487_OMIT',f'{label} targetPct={target} frame={frame}',t)
        for target in TARGETS:
            stats(label,target,rows[target])
        print(f'M487_CHECK {label} frames={len(frames)} status=PASS',flush=True)
    for target in TARGETS:
        m482.emit('M487_BASE_TOTAL',f'targetPct={target}',baseline_totals[target])
        stats('scope=pooled',target,pooled[target])
    m482.emit('M487_SUMMARY','checks=PASS m486SelectionCrosscheck=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M487_NOTE fixedSelectionBeforeOmission=1 noReselectionOrRematching=1 '
          'weightedPooledCoverageCountsOverlappingTrials=1 '
          'emptyGroupsExcluded=1 noOriginalBytesTested=1 '
          'frameOmissionSensitivityNotIndependentPrediction=1')


def selftest():
    # Full triangle stays connected after losing its central frame,
    # whereas the reduced path depends on that removed intermediate.
    pairs={(1,2):[(0,10,32)],(2,3):[(10,20,32)],(1,3):[(0,20,32)]}
    reduced={p:r for p,r in pairs.items() if p!=(1,3)}
    a=compare(m484.snapshot(pairs),m484.snapshot(omit(pairs,2)),
              m484.snapshot(reduced),m484.snapshot(omit(reduced,2)),2)
    require(a['fullRelations']==32 and a['adaptiveRelations']==0 and
            a['additionalBridgeGap']==32 and a['baselineCoverageGap']==0,
            'bridge dependency test')
    # If both graphs have only two direct edges, both lose the same relation.
    a=compare(m484.snapshot(reduced),m484.snapshot(omit(reduced,2)),
              m484.snapshot(reduced),m484.snapshot(omit(reduced,2)),2)
    require(a['fullBridgeRelationsLost']==32 and a['additionalBridgeGap']==0,
            'full graph bridge test')
    m486.selftest()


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
        print('M487_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
