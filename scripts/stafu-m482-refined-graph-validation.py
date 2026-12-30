#!/usr/bin/env python3
"""M482: validate coordinate-graph evidence retention after anchor omissions.

Recompute M476/M477 and M481 from M472 metadata, compare aggregate direct
and transitive relations, and measure consistent multi-frame regions.
No input payloads, decoded symbols, or original binary bytes are read.
"""
import argparse
from collections import Counter
import importlib.util
from numbers import Integral
from pathlib import Path


def load_module(name,file):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(file))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


m481=load_module('m481','stafu-m481-minimal-anchor-sets.py')
m477=load_module('m477','stafu-m477-correspondence-stability.py')
m476,m475,m474,m473=m481.m476,m481.m475,m481.m474,m481.m473
require=m481.require


def snapshot(direct):
    comp=m477.classes(m477.adjacency(direct))
    require(all(len({f for f,p in c})==len(c) for c in comp),'ambiguous snapshot')
    rel=m477.relations(comp)
    require(direct<=rel,'edge not in closure')
    return direct,comp,rel


def consensus(snapshots):
    direct,_,_,closed,_,comp,common_rel=m477.consensus(snapshots)
    require(common_rel<=closed,'consensus direct graph mismatch')
    return direct,comp,closed


def path_counts(direct):
    adj=m477.adjacency(direct)
    closed=sum(len(adj[u]&adj[v]) for u,v in direct)
    wedges=sum(len(ns)*(len(ns)-1)//2 for ns in adj.values())
    require(closed<=wedges,'path count mismatch')
    return closed,wedges


def metrics(snap,clean):
    direct,comp,closed=snap
    clean_direct,clean_comp,clean_rel=clean
    r=m477.region_metrics(comp)
    direct_comp=m477.classes(m477.adjacency(direct))
    direct_rel=m477.relations(direct_comp)
    require(direct_rel<=closed,'direct graph exceeds consensus closure')
    paths,wedges=path_counts(direct)
    return dict(directEdges=len(direct),classes=len(comp),relations=len(closed),
                runs=r['runs'],runs32=r['runs32'],longest=r['longest'],
                multiFrameClasses=sum(len(c)>=3 for c in comp),
                multiFrameNodes=sum(len(c) for c in comp if len(c)>=3),
                cleanEdgesRetained=len(direct&clean_direct),
                cleanClassesRetained=len(comp&clean_comp),
                cleanRelationsRetained=len(closed&clean_rel),
                recoveredRelations=len(closed-clean_rel),
                consensusOnlyRelations=len(closed-direct_rel),
                closedWedges=paths,wedges=wedges)


def add(total,values):
    for k,v in values.items():
        require(isinstance(v,Integral),'nonintegral aggregate')
        if k=='longest':
            total[k]=max(total[k],v)
        else:
            total[k]+=v


def emit(tag,label,d):
    print(tag+' '+label+' '+' '.join(f'{k}={v}' for k,v in sorted(d.items())))


def differences(before,after):
    d0,c0,r0=before
    d1,c1,r1=after
    return dict(directGained=len(d1-d0),directLost=len(d0-d1),
                relationsGained=len(r1-r0),relationsLost=len(r0-r1),
                unchangedRelations=len(r0&r1),exactClassesShared=len(c0&c1))


def audit(groups,partitions,anchors,limit):
    modes=('originalClean','pairBest','pairConsensus','anchorBest','anchorConsensus')
    totals={mode:Counter() for mode in modes}
    comparisons={mode:Counter() for mode in ('pairBest','pairConsensus')}
    checks=Counter()
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        pairs={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        parents,edge_labels,weights,labels,graphs,constraints=m481.prepare(pairs)
        original=set(edge_labels)
        clean=snapshot({e for _,es,amb in parents if not amb for e in es})
        require(clean[1]=={tuple(nodes) for nodes,_,amb in parents if not amb},
                'original clean class mismatch')
        pp,pw,pl,pg,pc=m476.prepare(pairs)
        pair_masks,pair_min,pdone,_,_=m476.optimize(pl,pw,pg,pc,limit)
        require(pdone,'pair search incomplete')
        pair_check=m476.exhaustive_check(pp,pl,pair_min,pair_masks)
        pair_snaps=[]
        seeds=[]
        for mask in pair_masks:
            omitted={p for i,p in enumerate(pl) if mask&(1<<i)}
            direct={e for e in original if edge_labels[e][:2] not in omitted}
            require(len(original)-len(direct)==sum(pw[p] for p in omitted),'pair conservation')
            pair_snaps.append(snapshot(direct))
            seeds.append(sum(1<<i for i,p in enumerate(labels) if p[:2] in omitted))
        anchor_masks,anchor_min,adone,_,final=m481.optimize(
            labels,weights,graphs,constraints,seeds,limit)
        require(adone,'anchor search incomplete')
        cert=m481.certificate_check(parents,edge_labels,labels,anchor_min,anchor_masks,final)
        anchor_snaps=[]
        for mask in anchor_masks:
            omitted={p for i,p in enumerate(labels) if mask&(1<<i)}
            base,t=m481.evaluate(parents,edge_labels,omitted)
            direct={e for e in original if edge_labels[e] not in omitted}
            require(len(original)-len(direct)==sum(weights[p] for p in omitted)
                    and len(direct)==t['retainedEdges'],'anchor conservation')
            anchor_snaps.append(snapshot(direct))
        snaps=dict(originalClean=clean,pairBest=pair_snaps[0],
                   pairConsensus=consensus(pair_snaps),anchorBest=anchor_snaps[0],
                   anchorConsensus=consensus(anchor_snaps))
        # Deletion cannot join original parent classes. Any newly inferred
        # relation must be entirely within an originally ambiguous parent.
        parent_id={u:i for i,(nodes,es,amb) in enumerate(parents) for u in nodes}
        for mode,snap in snaps.items():
            require(all(parent_id[u]==parent_id[v] for u,v in snap[2]),'parent provenance')
            t=metrics(snap,clean)
            add(totals[mode],t)
            emit('M482_METRIC',label+' mode='+mode,t)
        for mode in comparisons:
            d=differences(snaps[mode],snaps['anchorConsensus'])
            comparisons[mode].update(d)
            emit('M482_DELTA',label+' from='+mode+' to=anchorConsensus',d)
        # Independent M474 region and path counters on the selected anchor graph.
        direct,comp,rel=snaps['anchorBest']
        classified,*_=m474.classify(m477.adjacency(direct))
        r=m477.region_metrics(comp)
        paths,wedges=path_counts(direct)
        require(classified['ambiguousComponents']==0 and
                classified['membershipRuns']==r['runs'] and
                classified['membershipRuns32']==r['runs32'] and
                classified['membershipLongest']==r['longest'] and
                classified['agree']==paths and
                classified['agree']+classified['alternative']+classified['unobserved']==wedges,
                'M474 crosscheck')
        checks.update(dict(groups=1,originalEdges=len(original),pairSolutions=len(pair_masks),
                           anchorSolutions=len(anchor_masks),pairExhaustiveTrials=pair_check,
                           anchorCertificateTrials=cert,anchorsOmitted=anchor_min))
        print(f'M482_CHECK {label} pairSolutions={len(pair_masks)} '
              f'anchorSolutions={len(anchor_masks)} pairExhaustiveTrials={pair_check} '
              f'anchorCertificateTrials={cert} m474Crosscheck=PASS')
    for mode,t in totals.items():
        emit('M482_TOTAL','mode='+mode,t)
    for mode,t in comparisons.items():
        emit('M482_TOTAL_DELTA','from='+mode+' to=anchorConsensus',t)
    emit('M482_SUMMARY','checks=PASS m474Crosscheck=PASS searchComplete=1 '
         'selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M482_NOTE consensusConditionalOnSelectedCoordinateGraph=1 '
          'recoveredRelationsAreTransitiveNotIndependentEvidence=1 '
          'noOriginalBytesTested=1 graphConsistencyNotCodecProof=1')


def selftest():
    a,b,c=(1,0),(2,10),(3,20)
    edges={(a,b),(b,c),(a,c)}
    clean=snapshot(edges)
    removed=snapshot({(a,b),(b,c)})
    t=metrics(removed,clean)
    require(t['directEdges']==2 and t['relations']==3 and
            t['cleanRelationsRetained']==3 and t['cleanEdgesRetained']==2,
            'transitive retention test')
    split=snapshot({(a,b)})
    delta=differences(clean,split)
    require(delta['relationsLost']==2 and delta['directLost']==2,'split test')
    common=consensus([removed,snapshot({(a,b),(a,c)})])
    t=metrics(common,clean)
    require(t['directEdges']==1 and t['relations']==3 and
            t['consensusOnlyRelations']==2,'alternate path consensus test')
    m481.selftest()
    m477.selftest()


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
        print('M482_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
