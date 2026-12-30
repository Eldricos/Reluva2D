#!/usr/bin/env python3
"""M478: synthetic coordinate-graph null controls, not binary-match controls.

Within each pair, preserve the middle bounds, ordered anchor lengths,
and gap lengths on both sides. Shuffle gap slots independently or jointly.
These deliberately randomized graphs are not observations of original bytes.
"""
import argparse
from collections import Counter, defaultdict
import importlib.util
from pathlib import Path
import random
from statistics import mean, median

spec=importlib.util.spec_from_file_location(
    'm474',Path(__file__).with_name('stafu-m474-correspondence-deduplication.py'))
m474=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m474)
m473=m474.m473
require=m473.require
MODES=('independent','coupled')


def randomize(bounds,runs,mode,rng):
    original=m473.gaps(bounds,runs)
    a=[x for x,y in original]
    b=[y for x,y in original]
    if mode=='independent':
        rng.shuffle(a)
        rng.shuffle(b)
    elif mode=='coupled':
        order=list(range(len(a)))
        rng.shuffle(order)
        a,b=[a[i] for i in order],[b[i] for i in order]
    else:
        raise ValueError('unknown control mode')
    x,hi_a,y,hi_b=bounds
    out=[]
    for i,(_,_,n) in enumerate(runs):
        x+=a[i]
        y+=b[i]
        out.append((x,y,n))
        x+=n
        y+=n
    require(x+a[-1]==hi_a and y+b[-1]==hi_b,'control bound mismatch')
    check=m473.gaps(bounds,out)
    require(Counter(x for x,y in check)==Counter(x for x,y in original) and
            Counter(y for x,y in check)==Counter(y for x,y in original),
            'gap multiset mismatch')
    if mode=='coupled':
        require(Counter(check)==Counter(original),'joint gap multiset mismatch')
    require([n for x,y,n in out]==[n for x,y,n in runs],
            'anchor sequence mismatch')
    return out


def graph_metrics(pairs):
    adj=m474.graph(pairs)
    t=Counter()
    signatures=defaultdict(list)
    for comp in m474.components(adj):
        t['nodes']+=len(comp)
        t['components']+=1
        e=sum(len(adj[u]) for u in comp)//2
        t['edges']+=e
        if len({f for f,p in comp})!=len(comp):
            t['ambiguousNodes']+=len(comp)
            t['ambiguousEdges']+=e
            t['ambiguousComponents']+=1
        elif len(comp)>=3:
            t['multiFrameNodes']+=len(comp)
            t['multiFrameComponents']+=1
            origin=comp[0][1]
            signature=tuple((f,p-origin) for f,p in comp)
            signatures[signature].append(origin)
    # Each triangle contributes three closed wedges, once for each vertex.
    t['closedWedges']=sum(len(adj[u]&adj[v]) for u,nbrs in adj.items()
                           for v in nbrs if u<v)
    t['wedges']=sum(len(n)*(len(n)-1)//2 for n in adj.values())
    lengths=m474.runs(signatures)
    t['runs']=len(lengths)
    t['runs32']=sum(n>=32 for n in lengths)
    t['longest']=max(lengths,default=0)
    require(sum(lengths)==t['multiFrameComponents'],'region conservation')
    require(t['edges']==sum(n for runs in pairs.values() for _,_,n in runs),
            'edge count mismatch')
    require(t['closedWedges']<=t['wedges'],'wedge count mismatch')
    return t


def rates(t):
    def ratio(n,d):
        return t[n]/t[d] if t[d] else 0.0
    return dict(closedWedgePct=100*ratio('closedWedges','wedges'),
                ambiguousEdgePct=100*ratio('ambiguousEdges','edges'),
                multiFrameNodePct=100*ratio('multiFrameNodes','nodes'),
                runs32=t['runs32'],longest=t['longest'],
                movedAnchorPct=100*ratio('movedAnchors','anchors'))


def add(total,t):
    for k,v in t.items():
        if k=='longest':
            total[k]=max(total[k],v)
        else:
            total[k]+=v


def compare(label,mode,observed,samples):
    base=rates(observed)
    samples_rates=[rates(t) for t in samples]
    # Direction fixed in advance for each structural metric. Tail counts
    # are descriptive Monte Carlo ranks, not calibrated codec p-values.
    directions={'closedWedgePct':'high','ambiguousEdgePct':'low',
                'multiFrameNodePct':'high','runs32':'high','longest':'high'}
    for metric,direction in directions.items():
        val=base[metric]
        s=[r[metric] for r in samples_rates]
        extreme=sum(x>=val if direction=='high' else x<=val for x in s)
        print(f'M478_COMPARE {label} mode={mode} metric={metric} observed={val:.4f} '
              f'controlMin={min(s):.4f} controlMedian={median(s):.4f} '
              f'controlMean={mean(s):.4f} controlMax={max(s):.4f} '
              f'direction={direction} asOrMoreExtreme={extreme} trials={len(s)} '
              f'plusOneTailRank={(extreme+1)/(len(s)+1):.6f}')
    moves=[r['movedAnchorPct'] for r in samples_rates]
    print(f'M478_MOVEMENT {label} mode={mode} movedPctMin={min(moves):.4f} '
          f'movedPctMean={mean(moves):.4f} movedPctMax={max(moves):.4f}')


def audit(groups,partitions,anchors,trials,seed):
    observed_total=Counter()
    control_totals={mode:[Counter() for _ in range(trials)] for mode in MODES}
    active=0
    for index,group in enumerate(sorted(groups)):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        observed=graph_metrics(pairs)
        if not observed['edges']:
            print(f'M478_SKIP {label} reason=noSelectedEdges')
            continue
        active+=1
        prev,*_=m474.classify(m474.graph(pairs))
        for a,b in [('edges','edges'),('nodes','nodes'),
                    ('closedWedges','agree'),('ambiguousEdges','ambiguousEdges'),
                    ('multiFrameNodes','multiFrameNodes'),('runs32','membershipRuns32'),
                    ('longest','membershipLongest')]:
            require(observed[a]==prev[b],'M474 baseline mismatch '+a)
        require(observed['wedges']==prev['agree']+prev['alternative']+prev['unobserved'],
                'wedge baseline mismatch')
        add(observed_total,observed)
        print(f'M478_BASE {label} '+' '.join(f'{k}={v}' for k,v in sorted(observed.items())),flush=True)
        for mi,mode in enumerate(MODES):
            rng=random.Random(seed+index*100003+mi*10000019)
            samples=[]
            for i in range(trials):
                shuffled={p:randomize(partitions[(*group,*p)],runs,mode,rng)
                          for p,runs in sorted(pairs.items())}
                t=graph_metrics(shuffled)
                t['anchors']=sum(map(len,pairs.values()))
                t['movedAnchors']=sum(old!=new for p in pairs
                                      for old,new in zip(pairs[p],shuffled[p]))
                require(t['edges']==observed['edges'],'trial edge count mismatch')
                samples.append(t)
                add(control_totals[mode][i],t)
            compare(label,mode,observed,samples)
    for mode in MODES:
        compare('scope=pooled',mode,observed_total,control_totals[mode])
    print(f'M478_SUMMARY groups={active} modes={len(MODES)} trialsPerGroupMode={trials} '
          f'graphTrials={active*len(MODES)*trials} seed={seed} '
          'invariants=PASS m474Crosscheck=PASS selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M478_NOTE syntheticCoordinateNullOnly=1 noOriginalByteMatchesTested=1 '
          'anchorLengthsAndGapMultisetsPreserved=1 coupledPreservesPairedGapMultiset=1 '
          'endpointGapSlotsShuffled=1 zeroDenominatorRatesReportedAsZero=1 '
          'tailRanksDescriptiveUnadjusted=1 observationsNotIndependent=1')


def selftest():
    bounds=(0,25,5,32)
    runs=[(2,8,4),(10,16,5),(18,23,3)]
    for mode in MODES:
        rng=random.Random(42)
        trials=[randomize(bounds,runs,mode,rng) for _ in range(20)]
        require(any(t!=runs for t in trials),'degenerate synthetic shuffle')
        rng=random.Random(42)
        require(trials==[randomize(bounds,runs,mode,rng) for _ in range(20)],
                'reproducibility mismatch')
        require(randomize((0,0,0,0),[],mode,rng)==[],'empty trial')
    p={(1,2):[(0,10,40)],(2,3):[(10,20,40)],(1,3):[(0,20,40)]}
    t=graph_metrics(p)
    require(t['closedWedges']==t['wedges']==120 and t['edges']==120
            and t['runs32']==1 and t['longest']==40,'triangle test')
    p[1,3]=[(0,21,40)]
    t=graph_metrics(p)
    require(t['ambiguousEdges']==120 and t['closedWedges']==0,'shifted cycle test')
    m474.selftest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path,nargs='?')
    parser.add_argument('--selftest',action='store_true')
    parser.add_argument('--trials',type=int,default=32)
    parser.add_argument('--seed',type=int,default=478)
    args=parser.parse_args()
    if args.trials<1:
        parser.error('--trials must be positive')
    selftest()
    if args.selftest:
        print('M478_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.trials,args.seed)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
