#!/usr/bin/env python3
"""M483: filter existing coordinate observations by anchor length.

Compare raw, fixed M481-refined, and threshold-specific minimum omissions.
Filtering is not a new anchor search and does not test original bytes.
"""
import argparse
from collections import Counter
from pathlib import Path
import importlib.util

spec=importlib.util.spec_from_file_location(
    'm482',Path(__file__).with_name('stafu-m482-refined-graph-validation.py'))
m482=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m482)
m481,m477,m474,m473=m482.m481,m482.m477,m482.m474,m482.m473
require=m482.require
THRESHOLDS=(32,48,64,96,128)
MODES=('original','fixedRefined','thresholdRefined')


def filter_pairs(pairs,threshold,omitted=frozenset()):
    return {p:[run for i,run in enumerate(runs,1)
               if run[2]>=threshold and (*p,i) not in omitted]
            for p,runs in pairs.items()}


def graph_metrics(pairs):
    adj=m474.graph(pairs)
    t,*_=m474.classify(adj)
    clean={tuple(c) for c in m474.components(adj)
           if len({f for f,p in c})==len(c)}
    relations=m477.relations(clean)
    edges=m477.edges_of(adj)
    result=dict(anchors=sum(map(len,pairs.values())),
                edges=len(edges),nodes=t['nodes'],ambiguousComponents=t['ambiguousComponents'],
                ambiguousEdges=t['ambiguousEdges'],consistentRelations=len(relations),
                multiFrameClasses=t['multiFrameComponents'],multiFrameNodes=t['multiFrameNodes'],
                runs=t['membershipRuns'],runs32=t['membershipRuns32'],
                longest=t['membershipLongest'],closedWedges=t['agree'],
                wedges=t['agree']+t['alternative']+t['unobserved'])
    require(result['edges']==sum(n for runs in pairs.values() for _,_,n in runs),
            'anchor edge conservation')
    return result,edges,relations


def solve(pairs,limit,seed_omitted=None):
    parents,edge_labels,weights,labels,graphs,constraints=m481.prepare(pairs)
    if seed_omitted is None:
        seeds=[(1<<len(labels))-1]
    else:
        # Candidate labels may exclude anchors in already-clean components.
        seeds=[sum(1<<i for i,p in enumerate(labels) if p in seed_omitted)]
    solutions,best,complete,visited,final=m481.optimize(
        labels,weights,graphs,constraints,seeds,limit)
    require(complete,'minimum search incomplete')
    cert=m481.certificate_check(parents,edge_labels,labels,best,solutions,final)
    omitted={p for i,p in enumerate(labels) if solutions[0]&(1<<i)}
    base,t=m481.evaluate(parents,edge_labels,omitted)
    refined=filter_pairs(pairs,0,omitted)
    require(t['retainedEdges']==sum(n for runs in refined.values() for _,_,n in runs),
            'solution edge count mismatch')
    return refined,omitted,len(solutions),best,cert,visited


def audit(groups,partitions,anchors,limit):
    totals={(threshold,mode):Counter() for threshold in THRESHOLDS for mode in MODES}
    opt_totals={t:Counter() for t in THRESHOLDS}
    comparisons={t:Counter() for t in THRESHOLDS}
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        _,fixed_omitted,n_sets,minimum,cert,visited=solve(pairs,limit)
        require(n_sets==1,'fixed refined baseline is not unique')
        prev_edges={}
        prev_rel=None
        for threshold in THRESHOLDS:
            raw=filter_pairs(pairs,threshold)
            fixed=filter_pairs(pairs,threshold,fixed_omitted)
            # Filtering reindexes anchors; remap the fixed omission set
            # into the threshold-specific ordinals for a feasible seed.
            seed=set()
            for p,runs in pairs.items():
                j=0
                for i,run in enumerate(runs,1):
                    if run[2]>=threshold:
                        j+=1
                        if (*p,i) in fixed_omitted:
                            seed.add((*p,j))
            adaptive,omitted,count,best,certificate,states=solve(raw,limit,seed)
            if threshold==32:
                require(omitted==fixed_omitted and best==minimum,
                        '32-bit baseline solution mismatch')
            opt_totals[threshold].update(dict(groups=1,minimumOmissions=best,
                                              solutionSets=count,certificateTrials=certificate,
                                              searchStates=states))
            observed={}
            for mode,filtered in zip(MODES,(raw,fixed,adaptive)):
                t,edges,relations=graph_metrics(filtered)
                observed[mode]=(t,edges,relations)
                if mode!='original':
                    require(t['ambiguousEdges']==0,'refined ambiguity')
                if mode in ('original','fixedRefined'):
                    if mode in prev_edges:
                        require(edges<=prev_edges[mode],'non-nested threshold edges')
                    prev_edges[mode]=edges
                if mode=='fixedRefined':
                    if prev_rel is not None:
                        require(relations<=prev_rel,'non-nested fixed relationships')
                    prev_rel=relations
                m482.add(totals[threshold,mode],t)
                m482.emit('M483_METRIC',f'{label} threshold={threshold} mode={mode}',t)
            raw_t,raw_e,_=observed['original']
            fix_t,fix_e,fix_r=observed['fixedRefined']
            ada_t,ada_e,ada_r=observed['thresholdRefined']
            require(fix_e<=raw_e and ada_e<=raw_e,'refinement exceeds input')
            delta=dict(directGained=len(ada_e-fix_e),directLost=len(fix_e-ada_e),
                       relationsGained=len(ada_r-fix_r),relationsLost=len(fix_r-ada_r),
                       originalAmbiguousEdges=raw_t['ambiguousEdges'],
                       fixedOmissions=len(seed),adaptiveOmissions=best)
            comparisons[threshold].update(delta)
            m482.emit('M483_OPT',f'{label} threshold={threshold}',
                      dict(minimumOmissions=best,minimumSets=count,certificateTrials=certificate,
                           searchStates=states,**delta))
    for threshold in THRESHOLDS:
        for mode in MODES:
            t=totals[threshold,mode]
            base=totals[32,mode]
            label=f'threshold={threshold} mode={mode} edgeRetentionVs32Pct='+m482.m475.pct(
                t['edges'],base['edges'])+' consistentRelationRetentionVs32Pct='+m482.m475.pct(
                t['consistentRelations'],base['consistentRelations'])
            m482.emit('M483_TOTAL',label,t)
        m482.emit('M483_TOTAL_OPT',f'threshold={threshold}',opt_totals[threshold])
        m482.emit('M483_TOTAL_DELTA',f'threshold={threshold}',comparisons[threshold])
    print(f'M483_SUMMARY groups={len(groups)} thresholds={len(THRESHOLDS)} '
          f'modes={len(MODES)} graphChecks={len(groups)*len(THRESHOLDS)*len(MODES)} '
          'checks=PASS searchComplete=1 selftest=PASS readOnly=1 decoderConfirmed=0')
    print('M483_NOTE selectedAnchorsOnlyNoRematching=1 '
          'fixedRefinedNestedByConstruction=1 adaptiveMinimumCardinalityFirst=1 '
          'adaptivePreferredSetNotConsensusIfMultiple=1 '
          'originalConsistentRelationsExcludeAmbiguousComponents=1 '
          'noOriginalBytesTested=1')


def selftest():
    pairs={(1,2):[(0,10,32),(100,110,64)],
           (2,3):[(10,20,32),(110,120,64)],
           (1,3):[(0,21,32),(100,120,64)]}
    _,omitted,count,best,_,_=solve(pairs,1000)
    require(best==1 and count==3,'minimum test')
    raw=filter_pairs(pairs,64)
    fixed=filter_pairs(pairs,64,omitted)
    adaptive,_,_,best,_,_=solve(raw,1000)
    require(best==0 and raw==fixed==adaptive,'threshold removes conflict test')
    t,_,_=graph_metrics(raw)
    require(t['ambiguousEdges']==0 and t['edges']==192 and t['runs32']==1,'threshold metrics')
    m482.selftest()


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
        print('M483_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
