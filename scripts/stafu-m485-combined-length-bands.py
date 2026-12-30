#!/usr/bin/env python3
"""M485: exhaust all nonempty length-band subsets of the selected graph.

Relationship coverage is coordinate-graph connectivity, not independent
binary evidence. Compare fixed refined and original subsets without
rematching, reoptimizing omissions, or reading binary payloads.
"""
import argparse
from collections import Counter
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm484',Path(__file__).with_name('stafu-m484-anchor-length-bands.py'))
m484=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m484)
m483,m482,m477,m474,m473=m484.m483,m484.m482,m484.m477,m484.m474,m484.m473
require=m484.require
BANDS=m484.BANDS
FULL=(1<<len(BANDS))-1
MODES=('original','refined')


def band_index(n):
    for i,(lo,hi) in enumerate(BANDS):
        if lo<=n and (hi is None or n<hi):
            return i
    raise ValueError('anchor length outside bands')


def select(pairs,mask):
    return {p:[r for r in runs if mask&(1<<band_index(r[2]))] for p,runs in pairs.items()}


def names(mask):
    return ','.join(m484.band_name(b) for i,b in enumerate(BANDS) if mask&(1<<i)) or 'none'


def metrics(base,snap,singles,mask,refined):
    b,be,ba,br=base
    t,e,a,r=snap
    direct_union=set()
    alone_union=set()
    for i,s in enumerate(singles):
        if mask&(1<<i):
            direct_union.update(s[1])
            alone_union.update(s[3])
    require(e==direct_union and e<=be,'band edge union mismatch')
    require(a<=ba,'new ambiguity after deletion')
    if refined:
        require(not a and r<=br and alone_union<=r,'refined monotonicity mismatch')
    out=dict(t)
    out.update(baselineRelationsRetained=len(r&br),baselineRelationsLost=len(br-r),
               baselineRelationsGained=len(r-br),
               standaloneUnionRelations=len(alone_union),
               combinedOnlyRelations=len(r-alone_union),
               standaloneRelationsLost=len(alone_union-r),
               omittedDirectStillImplied=len((be-e)&r),
               survivingAmbiguousEdgesResolved=len((ba&e)-a))
    return out


def group_audit(pairs,refined):
    base=m484.snapshot(pairs)
    singles=[m484.snapshot(select(pairs,1<<i)) for i in range(len(BANDS))]
    present=sum(1<<i for i,s in enumerate(singles) if s[1])
    require(sum(len(s[1]) for s in singles)==len(base[1]),'band partition count')
    require(set.union(*(s[1] for s in singles))==base[1],'band partition set')
    cache={}
    out={}
    evaluations=1+len(singles)
    # Caching effective masks avoids rebuilding identical graphs when a
    # resource has no observations in one or more bands.
    for mask in range(1,FULL+1):
        effective=mask&present
        if effective not in cache:
            if effective==present:
                snap=base
            elif effective and effective.bit_count()==1:
                snap=singles[effective.bit_length()-1]
            elif not effective:
                snap=({'anchors':0,'directEdges':0,'ambiguousComponents':0,
                       'ambiguousEdges':0,'consistentRelations':0,'runs':0,
                       'runs32':0,'longest':0,'multiFrameNodes':0,
                       'closedWedges':0,'wedges':0},set(),set(),set())
            else:
                snap=m484.snapshot(select(pairs,effective))
                evaluations+=1
            cache[effective]=metrics(base,snap,singles,effective,refined)
        out[mask]=cache[effective]
    for mask,t in out.items():
        for i in range(len(BANDS)):
            if mask&(1<<i):
                continue
            larger=out[mask|(1<<i)]
            require(t['directEdges']<=larger['directEdges'],'nonmonotone direct edge count')
            if refined:
                require(t['consistentRelations']<=larger['consistentRelations'],
                        'nonmonotone refined relation count')
            require(t['ambiguousEdges']<=larger['ambiguousEdges'],
                    'nonmonotone ambiguous edge count')
    return out,evaluations


def pareto(totals):
    """Maximize retained baseline relations while minimizing direct count."""
    return [mask for mask,t in totals.items() if not any(
        u['directEdges']<=t['directEdges'] and
        u['baselineRelationsRetained']>=t['baselineRelationsRetained'] and
        (u['directEdges']<t['directEdges'] or
         u['baselineRelationsRetained']>t['baselineRelationsRetained'])
        for other,u in totals.items() if other!=mask)]


def rank_key(mask,totals):
    t=totals[mask]
    return (-t['baselineRelationsRetained'],t['directEdges'],mask)


def describe(mask,t,base,min_coverage):
    return (f'mask={mask} bands={names(mask)} bandCount={mask.bit_count()} '
            f'edges={t["directEdges"]} edgePct={m482.m475.pct(t["directEdges"],base["directEdges"])} '
            f'relations={t["consistentRelations"]} '
            f'baselineRelationPct={m482.m475.pct(t["baselineRelationsRetained"],base["consistentRelations"])} '
            f'minActiveGroupRelationPct={min_coverage:.4f} '
            f'combinedOnlyRelations={t["combinedOnlyRelations"]} '
            f'ambiguousEdges={t["ambiguousEdges"]} runs32={t["runs32"]} longest={t["longest"]}')


def audit(groups,partitions,anchors,limit):
    totals={mode:{mask:Counter() for mask in range(1,FULL+1)} for mode in MODES}
    mincov={mode:{mask:100.0 for mask in range(1,FULL+1)} for mode in MODES}
    checks=Counter()
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,certificate,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        checks['certificateTrials']+=certificate
        for mode,pairs in [('original',raw),('refined',fixed)]:
            values,evaluations=group_audit(pairs,mode=='refined')
            baseline=values[FULL]
            independent,*_=m483.graph_metrics(pairs)
            require(all(baseline[a]==independent[b] for a,b in (
                ('directEdges','edges'),('consistentRelations','consistentRelations'),
                ('ambiguousEdges','ambiguousEdges'),('runs32','runs32'),
                ('longest','longest'),('closedWedges','closedWedges'))),
                'M483 baseline mismatch')
            for mask,t in values.items():
                m482.add(totals[mode][mask],t)
                if baseline['consistentRelations']:
                    mincov[mode][mask]=min(mincov[mode][mask],
                        100*t['baselineRelationsRetained']/baseline['consistentRelations'])
                m482.emit('M485_SUBSET',f'{label} mode={mode} mask={mask} bands={names(mask)}',t)
            checks['logicalEvaluations']+=len(values)
            checks['snapshotEvaluations']+=evaluations
        checks['groups']+=1
        print(f'M485_CHECK {label} modes=2 subsetsPerMode={FULL} checks=PASS',flush=True)
    for mode in MODES:
        ts=totals[mode]
        base=ts[FULL]
        for mask,t in sorted(ts.items()):
            print(f'M485_TOTAL mode={mode} '+describe(mask,t,base,mincov[mode][mask])+
                  f' baselineRelationsLost={t["baselineRelationsLost"]} '
                  f'baselineRelationsGained={t["baselineRelationsGained"]} '
                  f'standaloneRelationsLost={t["standaloneRelationsLost"]}')
        if mode=='original':
            feasible=[m for m,t in ts.items() if not t['ambiguousEdges']]
            if feasible:
                mask=min(feasible,key=lambda m:rank_key(m,ts))
                print('M485_ORIGINAL_CLEAN_BEST '+describe(mask,ts[mask],base,mincov[mode][mask]))
            continue
        for n in range(1,len(BANDS)+1):
            mask=min((m for m in ts if m.bit_count()==n),key=lambda m:rank_key(m,ts))
            print('M485_BEST_COUNT '+describe(mask,ts[mask],base,mincov[mode][mask]))
        for mask in sorted(pareto(ts),key=lambda m:(ts[m]['directEdges'],m)):
            print('M485_PARETO '+describe(mask,ts[mask],base,mincov[mode][mask]))
        # Minimum direct edge cost for stated pooled and per-resource coverage.
        for target in (70,80,90,95,98,100):
            for floor in (0,80):
                eligible=[m for m,t in ts.items()
                          if 100*t['baselineRelationsRetained']>=target*base['consistentRelations']
                          and mincov[mode][m]+1e-9>=floor]
                if not eligible:
                    print(f'M485_COVERAGE targetPct={target} minGroupPct={floor} feasible=0')
                    continue
                mask=min(eligible,key=lambda m:(ts[m]['directEdges'],
                         -ts[m]['baselineRelationsRetained'],m.bit_count(),m))
                print(f'M485_COVERAGE targetPct={target} minGroupPct={floor} feasible=1 '+
                      describe(mask,ts[mask],base,mincov[mode][mask]))
        pairs=[m for m in ts if m.bit_count()==2]
        for mask in sorted(pairs,key=lambda m:(-ts[m]['combinedOnlyRelations'],m))[:5]:
            print('M485_COMPLEMENT '+describe(mask,ts[mask],base,mincov[mode][mask]))
    m482.emit('M485_SUMMARY','checks=PASS m483Crosscheck=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M485_NOTE allNonemptyBandSubsets=1 fixedRefinementNoRematching=1 '
          'retentionRelativeToModeBaseline=1 activeGroupFloorExcludesEmptyBaselines=1 '
          'combinedOnlyMeansAbsentFromUnionOfStandaloneClosures=1 '
          'graphRelationsNotIndependentEvidence=1 noOriginalBytesTested=1')


def selftest():
    pairs={(1,2):[(0,10,32)],(2,3):[(10,20,48)]}
    values,_=group_audit(pairs,True)
    require(values[3]['combinedOnlyRelations']==32 and
            values[3]['consistentRelations']==112,'cross-band path test')
    require(values[1]['consistentRelations']==32 and values[2]['consistentRelations']==48,
            'standalone test')
    require(values[FULL]==values[3],'empty bands test')
    fake={1:dict(directEdges=10,baselineRelationsRetained=20),
          2:dict(directEdges=20,baselineRelationsRetained=10),
          3:dict(directEdges=30,baselineRelationsRetained=40)}
    require(set(pareto(fake))=={1,3},'Pareto test')
    m484.selftest()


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
        print('M485_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
