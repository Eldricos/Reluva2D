#!/usr/bin/env python3
"""M479: nested, small coordinate-graph perturbation controls.

Shift one endpoint of selected anchors by 1..max_shift bits, preserving
all unselected anchors, ordered lengths, pair bounds and non-overlap.
Gap lengths can change. No original binary bytes are read or tested.
"""
import argparse
from collections import Counter
import importlib.util
from pathlib import Path
import random
from statistics import mean, median

spec=importlib.util.spec_from_file_location(
    'm478',Path(__file__).with_name('stafu-m478-synthetic-negative-controls.py'))
m478=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m478)
m473=m478.m473
require=m478.require
DOSES=(1,5,10,25,50)


def choices(bounds,runs,max_shift):
    """Reserve disjoint halves of shared gaps so all choices can coexist."""
    gs=m473.gaps(bounds,runs)
    result=[]
    for i in range(len(runs)):
        opts=[]
        for side in (0,1):
            left=gs[i][side] if i==0 else (gs[i][side]+1)//2
            right=gs[i+1][side] if i==len(runs)-1 else gs[i+1][side]//2
            opts.extend((side,d) for d in range(-min(left,max_shift),0))
            opts.extend((side,d) for d in range(1,min(right,max_shift)+1))
        result.append(opts)
    return result


def design(pairs,bounds,max_shift,rng):
    eligible=[]
    for p,runs in sorted(pairs.items()):
        for i,opts in enumerate(choices(bounds[p],runs,max_shift)):
            if opts:
                eligible.append((p,i,rng.choice(opts)))
    rng.shuffle(eligible)
    return eligible


def perturb(pairs,bounds,plan,count,max_shift):
    selected={(p,i):change for p,i,change in plan[:count]}
    require(len(selected)==count,'duplicate selected anchor')
    out={}
    t=Counter()
    for p,runs in sorted(pairs.items()):
        altered=[]
        for i,(x,y,n) in enumerate(runs):
            t['anchors']+=1
            t['anchorBits']+=n
            if (p,i) in selected:
                side,d=selected[p,i]
                require(side in (0,1) and 0<abs(d)<=max_shift,'invalid perturbation')
                if side==0:
                    x+=d
                else:
                    y+=d
                t['movedAnchors']+=1
                t['movedAnchorBits']+=n
                t['shiftAbsSum']+=abs(d)
            altered.append((x,y,n))
        out[p]=altered
        gs=m473.gaps(bounds[p],altered)
        require(all(a>=0 and b>=0 for a,b in gs),'overlap or out-of-bounds')
        require([n for _,_,n in altered]==[n for _,_,n in runs],'length change')
        require(all((old!=new)==((p,i) in selected)
                    for i,(old,new) in enumerate(zip(runs,altered))),
                'unexpected movement')
    require(t['movedAnchors']==count,'movement count mismatch')
    return out,t


def target(total,pct):
    return (total*pct+50)//100


def summarize(label,dose,samples,baseline):
    fields=['closedWedgePct','ambiguousEdgePct','multiFrameNodePct','runs32','longest']
    r=[m478.rates(t) for t in samples]
    base=m478.rates(baseline)
    actual=[x['movedAnchorPct'] for x in r]
    weighted=[100*t['movedAnchorBits']/t['anchorBits'] if t['anchorBits'] else 0
              for t in samples]
    amplitude=[t['shiftAbsSum']/t['movedAnchors'] if t['movedAnchors'] else 0
               for t in samples]
    print(f'M479_DOSE {label} targetPct={dose} actualAnchorPctMin={min(actual):.4f} '
          f'actualAnchorPctMean={mean(actual):.4f} actualAnchorPctMax={max(actual):.4f} '
          f'movedAnchorBitsPctMean={mean(weighted):.4f} '
          f'meanAbsShiftBits={mean(amplitude):.4f} trials={len(samples)}')
    for metric in fields:
        values=[x[metric] for x in r]
        print(f'M479_METRIC {label} targetPct={dose} metric={metric} baseline={base[metric]:.4f} '
              f'min={min(values):.4f} median={median(values):.4f} '
              f'mean={mean(values):.4f} max={max(values):.4f} '
              f'deltaMean={mean(values)-base[metric]:.4f}')


def audit(groups,partitions,anchors,trials,seed,max_shift):
    total=Counter()
    pooled={d:[Counter() for _ in range(trials)] for d in DOSES}
    active=0
    for index,group in enumerate(sorted(groups)):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        bounds={p:partitions[(*group,*p)] for p in pairs}
        baseline=m478.graph_metrics(pairs)
        if not baseline['edges']:
            print(f'M479_SKIP {label} reason=noSelectedEdges')
            continue
        active+=1
        m478.add(total,baseline)
        n=sum(map(len,pairs.values()))
        eligible=sum(bool(opts) for p,runs in pairs.items()
                     for opts in choices(bounds[p],runs,max_shift))
        print(f'M479_BASE {label} anchors={n} eligible={eligible} edges={baseline["edges"]} '
              +' '.join(f'{k}={v:.4f}' for k,v in m478.rates(baseline).items()),flush=True)
        samples={d:[] for d in DOSES}
        for trial in range(trials):
            rng=random.Random(seed+index*100003+trial*10000019)
            plan=design(pairs,bounds,max_shift,rng)
            require(len(plan)==eligible,'eligibility mismatch')
            for dose in DOSES:
                count=min(eligible,target(n,dose))
                changed,moves=perturb(pairs,bounds,plan,count,max_shift)
                t=m478.graph_metrics(changed)
                t.update(moves)
                require(t['edges']==baseline['edges'],'edge count mismatch')
                samples[dose].append(t)
                m478.add(pooled[dose][trial],t)
        for dose in DOSES:
            summarize(label,dose,samples[dose],baseline)
    for dose in DOSES:
        summarize('scope=pooled',dose,pooled[dose],total)
    print(f'M479_SUMMARY groups={active} doses={len(DOSES)} trialsPerDose={trials} '
          f'graphTrials={active*len(DOSES)*trials} seed={seed} maxShiftBits={max_shift} '
          'invariants=PASS nestedSensitivity=1 selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M479_NOTE syntheticCoordinatePerturbationOnly=1 noBinaryMatchesTested=1 '
          'oneEndpointShifted=1 gapMultisetsNotPreserved=1 '
          'sharedGapBudgetConservative=1 doseRoundedPerGroup=1 '
          'dosesWithinReplicateNestedNotIndependent=1')


def selftest():
    pairs={(1,2):[(2,8,4),(10,16,5),(18,23,3)]}
    bounds={(1,2):(0,25,5,32)}
    p=design(pairs,bounds,8,random.Random(479))
    require(len(p)==3,'eligibility test')
    require(p==design(pairs,bounds,8,random.Random(479)),'seed test')
    for n in range(4):
        out,t=perturb(pairs,bounds,p,n,8)
        require(t['movedAnchors']==n,'dose test')
    # With a one-bit gap, only one adjacent anchor can consume that bit.
    p2={(1,2):[(0,0,4),(5,5,4)]}
    b2={(1,2):(0,9,0,9)}
    options=choices(b2[(1,2)],p2[(1,2)],8)
    require(not options[0] and set(options[1])=={(0,-1),(1,-1)},'gap budget test')
    plan=design(p2,b2,8,random.Random(1))
    perturb(p2,b2,plan,len(plan),8)
    require(perturb(pairs,bounds,p,0,8)[0]==pairs,'zero perturbation test')
    require(target(86,1)==1 and target(86,50)==43,'rounding test')
    m478.selftest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path,nargs='?')
    parser.add_argument('--selftest',action='store_true')
    parser.add_argument('--trials',type=int,default=16)
    parser.add_argument('--seed',type=int,default=479)
    parser.add_argument('--max-shift',type=int,default=8)
    args=parser.parse_args()
    if args.trials<1 or args.max_shift<1:
        parser.error('--trials and --max-shift must be positive')
    selftest()
    if args.selftest:
        print('M479_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.trials,args.seed,args.max_shift)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
