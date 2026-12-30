#!/usr/bin/env python3
"""M497: minimum relative separator recurrence in fixed M494 graph topology.

Count all minimum witness sets, with component-instance multiplicity.
Witness incidences and overlapping omission losses are not independent
samples. Report aggregate anonymous topology-pattern counts only.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm496',Path(__file__).with_name('stafu-m496-component-separators.py'))
m496=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m496)
m495,m494,m493,m491,m488,m485,m483,m473=(m496.m495,m496.m494,m496.m493,m496.m491,
                                      m496.m488,m496.m485,m496.m483,m496.m473)
require=m496.require
FULL=m496.FULL
TARGETS=m496.TARGETS
NONE=m496.NONE


def all_witnesses(full,sub,before,order):
    if order==NONE:
        return {},0
    frames=sorted(m496.vertices(sub))
    witnesses={}
    trials=0
    for omit in combinations(frames,order):
        trials+=1
        loss=(m493.closure(full,omit)[1]&before)-m493.closure(sub,omit)[1]
        if loss:
            witnesses[omit]=loss
    require(bool(witnesses),'classified minimum has no witness')
    return witnesses,trials


def topology_key(full,sub):
    # Labelled frame adjacency, ignoring length band. Not an isomorphism
    # class under frame relabelling. Never print the underlying edge lists.
    return tuple(e[:2] for e in full),tuple(e[:2] for e in sub)


def enumerate_records(records,hist):
    output=[]
    by_witness=defaultdict(Counter)
    patterns=defaultdict(set)
    multiplicity_hist=Counter()
    counts=Counter()
    order_instances=Counter()
    for full,selected,mult,info in records:
        enriched=[]
        for key,sub,before in info:
            order=key[2]
            witnesses,trials=all_witnesses(full,sub,before,order)
            counts['witnessSubsetTrials']+=trials
            pattern=topology_key(full,sub)
            if order!=NONE:
                order_instances[order]+=mult
                multiplicity_hist[order,len(witnesses)]+=mult
                counts['componentsWithWitness']+=mult
                counts['witnessIncidences']+=mult*len(witnesses)
            for omit,loss in witnesses.items():
                by_witness[omit].update(instances=mult,lostRelations=mult*len(loss))
                patterns[omit].add(pattern)
            enriched.append((key,sub,before,witnesses,pattern))
        output.append((full,selected,mult,enriched))
    require(sum(d['instances'] for d in by_witness.values())==counts['witnessIncidences'],
            'witness incidence conservation')
    require(sum(order_instances.values())==sum(d['components'] for key,d in hist.items()
                                               if key[2]!=NONE),'component incidence conservation')
    return output,by_witness,patterns,multiplicity_hist,order_instances,counts


def analyze_triple(records,omit):
    full_rel=adaptive_rel=baseline=additional=explained=0
    by_pattern=defaultdict(Counter)
    for full,selected,mult,info in records:
        fr=m493.closure(full,omit)[1]
        ar=m493.closure(selected,omit)[1]
        ads=m493.closure(selected,())[1]
        full_rel+=mult*len(fr)
        adaptive_rel+=mult*len(ar)
        baseline+=mult*len(fr-ads)
        omitted=set(omit)
        for key,sub,before,witnesses,pattern in info:
            lost=(fr&before)-m493.closure(sub,omit)[1]
            if not lost:
                continue
            covered=set()
            for w,loss in witnesses.items():
                if omitted.issuperset(w):
                    covered.update(loss&lost)
            n=mult*len(lost)
            e=mult*len(covered)
            additional+=n
            explained+=e
            by_pattern[key,pattern].update(affectedInstances=mult,lostRelations=n,
                                           minWitnessCovered=e)
    require(baseline+additional==full_rel-adaptive_rel,'triple gap partition')
    require(explained<=additional,'witness coverage exceeds loss')
    return dict(fullRelations=full_rel,adaptiveRelations=adaptive_rel,baselineGap=baseline,
                additionalBridgeGap=additional,minWitnessCovered=explained,
                otherBridgeLoss=additional-explained),by_pattern


def audit(groups,partitions,anchors,limit):
    checks=Counter()
    pooled={t:Counter() for t in TARGETS}
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        checks.update(groups=1,certificateTrials=cert)
        if not values[FULL][None][1]:
            print(f'M497_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m491.Evaluator(frames)
        full_model=m494.Repair(signatures,frames,FULL,set())
        base=full_model.rows(set(),'fullPair')
        for target in TARGETS:
            source,result=m495.select_repair(fixed,signatures,frames,ev,values,base,target)
            name=f'{label} targetPct={target} mask={source["mask"]} mode={result["mode"]}'
            hist,raw_records,_=m496.classify(signatures,source,result)
            records,witnesses,patterns,multi,orders,c=enumerate_records(raw_records,hist)
            checks.update(c)
            checks['selections']+=1
            for omit,d in sorted(witnesses.items(),key=lambda t:(len(t[0]),t[0])):
                m488.m487.m482.emit('M497_WITNESS',name+f' order={len(omit)} frames={m493.pair_name(omit)}',
                                    dict(d,topologyPatterns=len(patterns[omit])))
            for (order,n),instances in sorted(multi.items()):
                print(f'M497_MULTIPLICITY {name} order={order} witnessesPerComponent={n} instances={instances}')
            for order,instances in sorted(orders.items()):
                entries=[(p,d) for p,d in witnesses.items() if len(p)==order]
                top_p,top=max(entries,key=lambda t:(t[1]['lostRelations'],t[1]['instances'],t[0]))
                top_i,top_count=max(entries,key=lambda t:(t[1]['instances'],t[1]['lostRelations'],t[0]))
                total=sum(d['lostRelations'] for _,d in entries)
                incidences=sum(d['instances'] for _,d in entries)
                print(f'M497_ORDER {name} order={order} components={instances} '
                      f'distinctWitnesses={len(entries)} incidences={incidences} totalWitnessLoss={total} '
                      f'topLossWitness={m493.pair_name(top_p)} topLoss={top["lostRelations"]} '
                      f'topLossPct={m488.pct(Fraction(top["lostRelations"],total))} '
                      f'topRecurrenceWitness={m493.pair_name(top_i)} topRecurrence={top_count["instances"]} '
                      f'topRecurrencePct={m488.pct(Fraction(top_count["instances"],instances))}',flush=True)
            worst=None
            for omit in combinations(sorted(frames),3):
                d,by_pattern=analyze_triple(records,omit)
                ref,_,ref_counts=m496.loss_classes(raw_records,omit)
                require(all(d[k]==v for k,v in ref_counts.items()),'M496 triple reference mismatch')
                require(sum(ref.values())==d['additionalBridgeGap'],'M496 class total mismatch')
                checks['tripleGapChecks']+=1
                pooled[target].update(d)
                m488.m487.m482.emit('M497_TRIPLE',name+' triple='+m493.pair_name(omit),d)
                if d['fullRelations']:
                    frac=Fraction(d['adaptiveRelations'],d['fullRelations'])
                    if worst is None or frac<worst[0]:
                        worst=(frac,omit,d,by_pattern)
            if worst:
                frac,omit,d,by_pattern=worst
                print(f'M497_WORST {name} triple={m493.pair_name(omit)} coveragePct={m488.pct(frac)} '
                      f'additionalBridgeGap={d["additionalBridgeGap"]} minWitnessCovered={d["minWitnessCovered"]} '
                      f'otherBridgeLoss={d["otherBridgeLoss"]} affectedTopologyPatterns={len(by_pattern)}',flush=True)
                ranked=sorted(by_pattern.items(),key=lambda t:(-t[1]['lostRelations'],str(t[0])))
                for rank,((key,_),p) in enumerate(ranked[:5],1):
                    print(f'M497_WORST_PATTERN {name} triple={m493.pair_name(omit)} rank={rank} '
                          f'{m496.class_label(key)} affectedInstances={p["affectedInstances"]} '
                          f'lostRelations={p["lostRelations"]} minWitnessCovered={p["minWitnessCovered"]} '
                          f'lossPct={m488.pct(Fraction(p["lostRelations"],d["additionalBridgeGap"]))}')
        ev.vector.cache_clear()
        full_model.vector.cache_clear()
        m493.closure.cache_clear()
        print(f'M497_CHECK {label} status=PASS',flush=True)
    for target,d in pooled.items():
        m488.m487.m482.emit('M497_TOTAL',f'targetPct={target}',d)
    m488.m487.m482.emit('M497_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M497_NOTE allMinimumRelativeWitnesses=1 labelledTopologyIgnoringBands=1 '
          'anonymousPatternRanksOnly=1 componentWitnessIncidencesCanOverlap=1 '
          'tripleWitnessCoverageUsesUnionOfLostPairs=1 fixedM494Selections=1 noOriginalBytesTested=1')


def selftest():
    # Cycle with two opposite minimum cuts. Each leaves one missing
    # diagonal; the two witnesses count separately for each instance.
    full=tuple((a,b,1) for a,b in combinations(range(1,5),2))
    sub=tuple(e for e in full if e[:2] not in {(1,3),(2,4)})
    before=set(combinations(range(1,5),2))
    witnesses,_=all_witnesses(full,sub,before,2)
    require(set(witnesses)=={(1,3),(2,4)},'all tied witnesses')
    records=[(full,sub,3,[((4,2,2),sub,before,witnesses,topology_key(full,sub))])]
    d,_=analyze_triple(records,(1,3))
    require(d['additionalBridgeGap']==3 and d['minWitnessCovered']==3,'witness union')
    m496.selftest()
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
        print('M497_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
