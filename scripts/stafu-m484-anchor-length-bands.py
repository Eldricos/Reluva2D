#!/usr/bin/env python3
"""M484: length-band evidence contributions in coordinate graphs.

Each band is tested alone and omitted from the original and fixed M481
graphs. No payloads are read or reconstructed; graph redundancy is not
independent validation of a binary match.
"""
import argparse
from collections import Counter
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm483',Path(__file__).with_name('stafu-m483-anchor-threshold-sensitivity.py'))
m483=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m483)
m482,m477,m474,m473=m483.m482,m483.m477,m483.m474,m483.m473
require=m483.require
BANDS=((32,48),(48,64),(64,96),(96,128),(128,None))


def band_name(band):
    lo,hi=band
    return f'{lo}-{hi-1}' if hi else f'{lo}+'

def split(pairs,band,keep):
    lo,hi=band
    return {p:[r for r in runs if (lo<=r[2] and (hi is None or r[2]<hi))==keep]
            for p,runs in pairs.items()}


def snapshot(pairs):
    adj=m474.graph(pairs)
    edges=m477.edges_of(adj)
    clean=set()
    amb=set()
    bad=0
    for c in m474.components(adj):
        if len({f for f,p in c})==len(c):
            clean.add(tuple(c))
        else:
            bad+=1
            amb.update((u,v) for u in c for v in adj[u] if u<v)
    closed=m477.relations(clean)
    region=m477.region_metrics(clean)
    paths,wedges=m482.path_counts(edges)
    m=dict(anchors=sum(map(len,pairs.values())),directEdges=len(edges),
           ambiguousComponents=bad,ambiguousEdges=len(amb),consistentRelations=len(closed),
           runs=region['runs'],runs32=region['runs32'],longest=region['longest'],
           multiFrameNodes=sum(len(c) for c in clean if len(c)>=3),
           closedWedges=paths,wedges=wedges)
    require(len(edges)==sum(n for runs in pairs.values() for _,_,n in runs),'edge count mismatch')
    return m,edges,amb,closed


def contribution(base,only,without,refined):
    b,be,ba,br=base
    o,oe,oa,orr=only
    w,we,wa,wr=without
    require(not oe&we and oe|we==be,'edge partition failed')
    require(wa<=ba and oa<=ba,'deletion introduced ambiguity')
    lost=br-wr
    gained=wr-br
    surviving=oe&wr
    if refined:
        require(not ba and not wa and not oa,'refined graph ambiguous')
        require(wr<=br and orr<=br,'relation monotonicity')
        require(oe-surviving<=lost,'lost direct relation mismatch')
        require(not (lost&we),'retained direct relation lost')
    return dict(bandAnchors=o['anchors'],bandEdges=len(oe),bandOnlyRelations=len(orr),
                bandOnlyAmbiguousEdges=len(oa),onlyRuns32=o['runs32'],
                withoutEdges=len(we),withoutRelations=len(wr),
                withoutAmbiguousEdges=len(wa),withoutRuns=w['runs'],withoutRuns32=w['runs32'],
                withoutLongest=w['longest'],withoutMultiFrameNodes=w['multiFrameNodes'],
                withoutClosedWedges=w['closedWedges'],withoutWedges=w['wedges'],
                baselineRelationsLost=len(lost),baselineRelationsGained=len(gained),
                removedDirectStillImplied=len(surviving),
                removedDirectNotImplied=len(oe-surviving),
                indirectBaselineRelationsLost=len(lost-oe),
                originalAmbiguousEdgesRemoved=len(ba&oe),
                survivingAmbiguousEdgesResolved=len((ba&we)-wa))


def audit(groups,partitions,anchors,limit):
    totals={(mode,band):Counter() for mode in ('original','refined') for band in BANDS}
    base_totals={mode:Counter() for mode in ('original','refined')}
    synergy=Counter()
    checks=Counter()
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,n_sets,_,cert,_=m483.solve(raw,limit)
        require(n_sets==1,'nonunique refined baseline')
        checks['certificateTrials']+=cert
        for mode,pairs in [('original',raw),('refined',fixed)]:
            base=snapshot(pairs)
            prev,*_=m483.graph_metrics(pairs)
            for a,b in [('directEdges','edges'),('consistentRelations','consistentRelations'),
                        ('ambiguousEdges','ambiguousEdges'),('runs32','runs32'),
                        ('longest','longest'),('closedWedges','closedWedges')]:
                require(base[0][a]==prev[b],'M483 baseline mismatch '+a)
            m482.add(base_totals[mode],base[0])
            m482.emit('M484_BASE',label+' mode='+mode,base[0])
            union=set()
            alone_count=Counter()
            essential_count=Counter()
            edge_total=anchor_total=0
            for band in BANDS:
                only=snapshot(split(pairs,band,True))
                without=snapshot(split(pairs,band,False))
                d=contribution(base,only,without,mode=='refined')
                edge_total+=d['bandEdges']
                anchor_total+=d['bandAnchors']
                aggregate=totals[mode,band]
                for k,v in d.items():
                    if k=='withoutLongest':
                        aggregate[k]=max(aggregate[k],v)
                    else:
                        aggregate[k]+=v
                m482.emit('M484_BAND',label+' mode='+mode+' band='+band_name(band),d)
                if mode=='refined':
                    union.update(only[3])
                    alone_count.update(only[3])
                    essential_count.update(base[3]-without[3])
                checks['comparisons']+=1
            require(edge_total==base[0]['directEdges'] and anchor_total==base[0]['anchors'],
                    'five-band partition failed')
            if mode=='refined':
                d=dict(relationships=len(base[3]),standaloneBandUnion=len(union),
                       requiresMultipleBands=len(base[3]-union),
                       presentInMultipleStandaloneBands=sum(n>1 for n in alone_count.values()),
                       essentialToAtLeastOneBand=len(essential_count),
                       essentialToMultipleBands=sum(n>1 for n in essential_count.values()))
                synergy.update(d)
                m482.emit('M484_SYNERGY',label,d)
        checks['groups']+=1
    for mode,base in base_totals.items():
        m482.emit('M484_TOTAL_BASE','mode='+mode,base)
        for band in BANDS:
            d=totals[mode,band]
            label=f'mode={mode} band={band_name(band)}'
            m482.emit('M484_TOTAL',label,d)
            print(f'M484_RETENTION {label} '
                  f'directBandPct={m482.m475.pct(d["bandEdges"],base["directEdges"])} '
                  f'removedDirectStillImpliedPct={m482.m475.pct(d["removedDirectStillImplied"],d["bandEdges"])} '
                  f'baselineRelationLossPct={m482.m475.pct(d["baselineRelationsLost"],base["consistentRelations"])}')
    m482.emit('M484_TOTAL_SYNERGY','mode=refined',synergy)
    m482.emit('M484_SUMMARY','checks=PASS m483Crosscheck=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M484_NOTE leaveOneBandOutConditionalOnSelectedGraph=1 '
          'relationLossesAcrossBandsMayOverlap=1 '
          'removedDirectStillImpliedNotIndependentEvidence=1 '
          'originalCleanRelationSetMayGrowWhenAmbiguityIsRemoved=1 noOriginalBytesTested=1')


def selftest():
    # Three edges with two lengths. Removing the short direct link leaves
    # it implied by the two long links; removing the long band breaks it
    # into a two-frame class and loses other relations.
    pairs={(1,2):[(0,10,32)],(1,3):[(0,20,48)],(2,3):[(10,20,48)]}
    base=snapshot(pairs)
    short=contribution(base,snapshot(split(pairs,BANDS[0],True)),
                       snapshot(split(pairs,BANDS[0],False)),True)
    require(short['removedDirectStillImplied']==32 and short['baselineRelationsLost']==0,
            'redundant direct link test')
    long=contribution(base,snapshot(split(pairs,BANDS[1],True)),
                      snapshot(split(pairs,BANDS[1],False)),True)
    require(long['baselineRelationsLost']==112 and long['removedDirectNotImplied']==96,
            'long band loss test')
    # A slightly shifted short link introduces ambiguity; deleting it
    # restores a clean component without ever introducing new ambiguity.
    pairs[1,2]=[(0,11,32)]
    base=snapshot(pairs)
    d=contribution(base,snapshot(split(pairs,BANDS[0],True)),
                   snapshot(split(pairs,BANDS[0],False)),False)
    require(d['survivingAmbiguousEdgesResolved']>0 and d['baselineRelationsGained']>0,
            'ambiguity removal test')
    m483.selftest()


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
        print('M484_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),args.max_states)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
