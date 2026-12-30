#!/usr/bin/env python3
"""M496: component-level minimum frame separators in fixed M494 graphs.

Classify connected adaptive subcomponents by ordinary vertex cuts and by
additional cuts relative to the corresponding full graph. Search internal omission subsets in increasing size until the first
relative cut, or exhaust all subsets leaving two vertices. Aggregate
triple-omission losses by separator class; no raw bytes or decoder work.
"""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm495',Path(__file__).with_name('stafu-m495-triple-frame-stress.py'))
m495=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m495)
m494,m493,m491,m488,m485,m483,m473=m495.m494,m495.m493,m495.m491,m495.m488,m495.m485,m495.m483,m495.m473
require=m495.require
FULL=m495.FULL
TARGETS=m495.TARGETS
NONE='none'


def vertices(sig):
    return {f for a,b,_ in sig for f in (a,b)}


def components(full,selected):
    """Include isolated original vertices, even when all incident edges are removed."""
    remaining=vertices(full)
    adj={f:set() for f in remaining}
    for a,b,_ in selected:
        adj[a].add(b)
        adj[b].add(a)
    while remaining:
        root=min(remaining)
        remaining.remove(root)
        stack=[root]
        comp={root}
        while stack:
            u=stack.pop()
            for v in adj[u]&remaining:
                remaining.remove(v)
                comp.add(v)
                stack.append(v)
        yield tuple(sorted(comp)),tuple(e for e in selected if e[0] in comp)


def cut_class(full,sub,frames):
    """Smallest internal omission exposing a surviving endpoint disconnection.

    Relative cut: at least one formerly adaptive-connected pair is still
    connected in the full induced graph. Outside-subcomponent deletions
    cannot create adaptive splits and can only reduce full connectivity,
    so internal subsets suffice to find the minimum relative cut.
    """
    ordinary=relative=NONE
    n=len(frames)
    before=set(combinations(frames,2))
    require(m493.closure(sub,())[1]==before,'subcomponent not connected')
    trials=0
    witnesses=()
    for k in range(1,n-1):
        for omit in combinations(frames,k):
            trials+=1
            surviving={p for p in before if not set(omit).intersection(p)}
            after=m493.closure(sub,omit)[1]
            loss=surviving-after
            if loss and ordinary==NONE:
                ordinary=k
            if loss&m493.closure(full,omit)[1] and relative==NONE:
                relative=k
                witnesses=omit
        if relative!=NONE:
            break
    require(relative==NONE or (ordinary!=NONE and ordinary<=relative),'separator bound')
    return ordinary,relative,trials,witnesses


def class_label(key):
    n,ordinary,relative=key
    return f'size={n} ordinaryOrder={ordinary} relativeOrder={relative}'


def selected_signature(sig,source,result):
    return tuple(e for e in sig if
                 (e[2]&source['mask'] and e[:2] not in source['removed'])
                 or (e[:2] in result['restored'] and
                     (result['mode']=='fullPair' or e[2]&source['mask'])))


def classify(signatures,source,result):
    hist={}
    records=[]
    counts=Counter()
    for full,multiplicity in signatures.items():
        selected=selected_signature(full,source,result)
        subs=list(components(full,selected))
        counts['fullComponents']+=multiplicity
        counts['splitFullComponents']+=multiplicity*int(len(subs)>1)
        counts['fullVertices']+=multiplicity*len(vertices(full))
        info=[]
        for frames,sub in subs:
            ordinary,relative,trials,witness=cut_class(full,sub,frames)
            key=(len(frames),ordinary,relative)
            d=hist.setdefault(key,Counter())
            d.update(components=multiplicity,vertices=multiplicity*len(frames),
                     directEdges=multiplicity*len(sub),
                     relations=multiplicity*len(frames)*(len(frames)-1)//2)
            counts['separatorSubsetTrials']+=trials
            counts['topologySubcomponents']+=1
            info.append((key,sub,set(combinations(frames,2))))
        records.append((full,selected,multiplicity,info))
    require(sum(d['vertices'] for d in hist.values())==counts['fullVertices'],'vertex partition')
    require(sum(d['directEdges'] for d in hist.values())==result['rows'][()][0],'edge partition')
    require(sum(d['relations'] for d in hist.values())==result['rows'][()][1],'relation partition')
    return hist,records,counts


def loss_classes(records,omit):
    gap=Counter()
    affected=Counter()
    full_rel=adaptive_rel=baseline=0
    omitted=set(omit)
    for full,selected,mult,info in records:
        fr=m493.closure(full,omit)[1]
        ar=m493.closure(selected,omit)[1]
        ads=m493.closure(selected,())[1]
        baseline+=mult*len(fr-ads)
        full_rel+=mult*len(fr)
        adaptive_rel+=mult*len(ar)
        for key,sub,before in info:
            after=m493.closure(sub,omit)[1]
            loss=(fr&before)-after
            if loss:
                require(key[2]!=NONE and key[2]<=len(omit),'loss exceeds minimum relative separator')
                require(all(not omitted.intersection(p) for p in loss),'omitted endpoint counted')
                gap[key]+=len(loss)*mult
                affected[key]+=mult
    require(sum(gap.values())+baseline==full_rel-adaptive_rel,'loss partition mismatch')
    return gap,affected,dict(fullRelations=full_rel,adaptiveRelations=adaptive_rel,
                             baselineGap=baseline,additionalBridgeGap=sum(gap.values()))


def audit(groups,partitions,anchors,limit):
    checks=Counter()
    pooled={t:Counter() for t in TARGETS}
    pooled_loss={t:Counter() for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        checks.update(groups=1,certificateTrials=cert)
        if not values[FULL][None][1]:
            print(f'M496_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m491.Evaluator(frames)
        full_model=m494.Repair(signatures,frames,FULL,set())
        base=full_model.rows(set(),'fullPair')
        for target in TARGETS:
            source,result=m495.select_repair(fixed,signatures,frames,ev,values,base,target)
            name=f'{label} targetPct={target} mask={source["mask"]} mode={result["mode"]}'
            hist,records,counts=classify(signatures,source,result)
            checks.update(counts)
            checks['selections']+=1
            totals=Counter()
            for key,d in sorted(hist.items(),key=lambda t:str(t[0])):
                m488.m487.m482.emit('M496_CLASS',name+' '+class_label(key),d)
                order=key[2]
                totals['components']+=d['components']
                if key[0]==1:
                    totals['isolatedVertices']+=d['components']
                else:
                    totals['nontrivialComponents']+=d['components']
                    totals['relativeOrder'+str(order)]+=d['components']
                    totals['relativeOrder'+str(order)+'Relations']+=d['relations']
            totals.update(fullComponents=counts['fullComponents'],splitFullComponents=counts['splitFullComponents'],
                          edges=result['rows'][()][0],relations=result['rows'][()][1])
            m488.m487.m482.emit('M496_BASE',name,totals)
            pooled[target].update(totals)
            triple_loss=Counter()
            triple_affected=Counter()
            worst=None
            for omit in combinations(sorted(frames),3):
                loss,affected,d=loss_classes(records,omit)
                reference=m495.compare(signatures,source['mask'],source['removed'],
                                       result['restored'],result['mode'],omit)
                require(all(reference[k]==v for k,v in d.items()),'M495 gap crosscheck mismatch')
                checks['tripleGapChecks']+=1
                triple_loss.update(loss)
                triple_affected.update(affected)
                if d['fullRelations']:
                    frac=Fraction(d['adaptiveRelations'],d['fullRelations'])
                    if worst is None or frac<worst[0]:
                        worst=(frac,omit,loss,affected,d)
                m488.m487.m482.emit('M496_TRIPLE',name+' triple='+m493.pair_name(omit),d)
            for key,n in sorted(triple_loss.items(),key=lambda t:str(t[0])):
                print(f'M496_TRIPLE_CLASS {name} {class_label(key)} lostRelations={n} '
                      f'affectedComponentTrials={triple_affected[key]}')
                pooled_loss[target]['relativeOrder'+str(key[2])]+=n
            if worst:
                frac,omit,loss,affected,d=worst
                print(f'M496_WORST {name} triple={m493.pair_name(omit)} '
                      f'coveragePct={m488.pct(frac)} baselineGap={d["baselineGap"]} '
                      f'additionalBridgeGap={d["additionalBridgeGap"]}',flush=True)
                for key,n in sorted(loss.items(),key=lambda t:str(t[0])):
                    print(f'M496_WORST_CLASS {name} triple={m493.pair_name(omit)} {class_label(key)} '
                          f'lostRelations={n} affectedComponents={affected[key]}')
        ev.vector.cache_clear()
        full_model.vector.cache_clear()
        m493.closure.cache_clear()
        print(f'M496_CHECK {label} status=PASS',flush=True)
    for target in TARGETS:
        m488.m487.m482.emit('M496_TOTAL',f'targetPct={target}',pooled[target])
        m488.m487.m482.emit('M496_LOSS_TOTAL',f'targetPct={target}',pooled_loss[target])
    m488.m487.m482.emit('M496_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M496_NOTE separatorOrdersExhaustiveWithinSubcomponent=1 '
          'relativeNoneMeansNoExtraCutNotFullCoverage=1 isolatedVerticesSeparate=1 '
          'tripleLossCountsOverlappingScenarios=1 fixedM494Selections=1 '
          'noOriginalBytesTested=1 notIndependentPrediction=1')


def selftest():
    # Path has a cut of order one, but if it equals full graph then no
    # relative cut. In a complete full graph, it has relative order one.
    full=tuple((a,b,1) for a,b in combinations(range(1,4),2))
    path=tuple(e for e in full if e[:2]!=(1,3))
    require(cut_class(path,path,(1,2,3))[:2]==(1,NONE),'common cut test')
    require(cut_class(full,path,(1,2,3))[:2]==(1,1),'relative path cut')
    full=tuple((a,b,1) for a,b in combinations(range(1,6),2))
    sub=tuple(e for e in full if e[:2]!=(1,2))
    require(cut_class(full,sub,tuple(range(1,6)))[:2]==(3,3),'order three test')
    require(cut_class(full,full,tuple(range(1,6)))[:2]==(NONE,NONE),'complete graph test')
    records=[(full,sub,2,[((5,3,3),sub,set(combinations(range(1,6),2)))])]
    loss,affected,d=loss_classes(records,(3,4,5))
    require(loss[(5,3,3)]==2 and affected[(5,3,3)]==2 and d['baselineGap']==0,'class loss test')
    m495.selftest()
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
        print('M496_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
