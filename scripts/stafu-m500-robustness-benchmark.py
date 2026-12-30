#!/usr/bin/env python3
"""M500: closing benchmark of fixed M499 topology selections.

Reproduce all seven per-group selection policies using complete/single/
double constraints only. Test all triple omissions, compare edge costs,
and report nondominated observed outcomes. No resource bytes, decoding,
or reconstruction. Post-hoc rankings are not independent validation.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm499',Path(__file__).with_name('stafu-m499-coverage-matched-alternatives.py'))
m499=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m499)
m498,m495,m494,m493,m491,m488,m483,m473=(m499.m498,m499.m495,m499.m494,m499.m493,
                                        m499.m491,m499.m488,m499.m483,m499.m473)
require=m499.require
FULL=m499.FULL
TARGETS=m499.TARGETS
STRATEGIES=('M494',*('prune'+p for p in m499.PRUNE),*('repair'+p for p in m499.REPAIR))


class TripleCounts:
    def __init__(self,signatures,frames):
        self.signatures=signatures
        self.cases=tuple(combinations(sorted(frames),3))
        self.vector=lru_cache(maxsize=30000)(self._vector)

    def _vector(self,sig):
        return tuple((e,len(r)) for e,r in (m493.closure(sig,p) for p in self.cases))

    def rows(self,selection):
        sums=[[0,0] for _ in self.cases]
        for sig,n in self.signatures.items():
            chosen=m498.selected_sig(sig,selection)
            for i,(a,b) in enumerate(self.vector(chosen)):
                sums[i][0]+=n*a
                sums[i][1]+=n*b
        return {p:tuple(t) for p,t in zip(self.cases,sums)}


def metrics(rows,base,target):
    require(rows.keys()==base.keys(),'scenario coverage mismatch')
    require(all(0<=rows[p][0]<=base[p][0] and 0<=rows[p][1]<=base[p][1]
                for p in base),'induced graph bound')
    coverage={p:Fraction(rows[p][1],base[p][1]) for p in base if base[p][1]}
    require(bool(coverage),'no nonempty triple scenarios')
    worst=min(coverage,key=lambda p:(coverage[p],p))
    return dict(trials=len(coverage),passes=sum(v>=Fraction(target,100) for v in coverage.values()),
                worst=coverage[worst],worstPair=worst,
                mean=sum(coverage.values())/len(coverage),
                numerator=sum(rows[p][1] for p in coverage),
                denominator=sum(base[p][1] for p in coverage))


def dominates(a,b):
    return (a['edges']<=b['edges'] and a['worst']>=b['worst'] and a['passes']>=b['passes']
            and (a['edges']<b['edges'] or a['worst']>b['worst'] or a['passes']>b['passes']))


def front(profiles):
    return [s for s,d in profiles.items() if not any(dominates(o,d) for t,o in profiles.items() if t!=s)]


def picks(profiles):
    return dict(bestEdges=min(profiles,key=lambda s:(profiles[s]['edges'],-profiles[s]['relations'],s)),
                bestWorst=min(profiles,key=lambda s:(-profiles[s]['worst'],profiles[s]['edges'],s)),
                bestPass=min(profiles,key=lambda s:(-profiles[s]['passes'],-profiles[s]['worst'],
                                                    profiles[s]['edges'],s)))


def parse_previous(path):
    if path is None:
        return None
    profiles={}
    summary=None
    for line in path.read_text(encoding='utf-8').splitlines():
        if line.startswith('M499_PROFILE '):
            d=dict(x.split('=',1) for x in line.split()[1:])
            key=(d['resource'],d['marker'],int(d['targetPct']),d['strategy'])
            require(key not in profiles,'duplicate previous profile')
            profiles[key]=d
        elif line.startswith('M499_SUMMARY '):
            summary=dict(x.split('=',1) for x in line.split()[1:])
    require(summary and summary['checks']=='PASS' and int(summary['profiles'])==len(profiles),
            'incomplete M499 report')
    return profiles


def audit(groups,partitions,anchors,limit,previous):
    checks=Counter()
    totals={(s,t):Counter() for s in (*STRATEGIES,'bestEdges','bestWorst','bestPass') for t in TARGETS}
    floors={k:Fraction(1) for k in totals}
    mean_sums=defaultdict(Fraction)
    seen=set()
    def add(s,t,d):
        k=s,t
        totals[k].update(edges=d['edges'],relations=d['relations'],trials=d['trials'],
                         passes=d['passes'],numerator=d['numerator'],denominator=d['denominator'])
        floors[k]=min(floors[k],d['worst'])
        mean_sums[k]+=d['mean']*d['trials']
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        checks.update(groups=1,certificateTrials=cert)
        if not values[FULL][None][1]:
            print(f'M500_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m499.Evaluator(frames)
        base=ev.rows(signatures)
        single_ev=m491.Evaluator(frames)
        costs={p:sum(n for _,_,n in runs) for p,runs in fixed.items() if runs}
        require(sum(costs.values())==base[()][0],'full pair cost partition')
        triple=TripleCounts(signatures,frames)
        full=triple.rows(m498.make_selection())
        full_adj=m491.m484.m474.graph(fixed)
        for p,row in full.items():
            require(m493.coordinate_counts(full_adj,p)==row,'full triple traversal mismatch')
            checks['independentFullChecks']+=1
        for target in TARGETS:
            name=f'{label} targetPct={target}'
            source,best=m495.select_repair(fixed,signatures,frames,single_ev,values,base,target)
            results={'M494':dict(selection=m498.make_selection(source['mask'],source['removed'],
                      best['restored'],best['mode']),rows=best['rows'])}
            for strategy in m499.PRUNE:
                results['prune'+strategy]=m499.prune(signatures,ev,costs,base,target,strategy)
            model=m494.Repair(signatures,frames,source['mask'],source['removed'])
            for strategy in m499.REPAIR:
                results['repair'+strategy]=m499.repair(model,source,base,target,strategy)
            profiles={}
            for strategy,out in results.items():
                sel=out['selection']
                lower=out['rows']
                require(not m494.deficit(lower,base,target),'lower-order threshold failure')
                rows=triple.rows(sel)
                d=metrics(rows,full,target)
                d.update(edges=lower[()][0],relations=lower[()][1])
                profiles[strategy]=d
                selected=m494.selected_pairs(fixed,sel['mask'],sel['removed'],sel['restored'],sel['mode'])
                adj=m491.m484.m474.graph(selected)
                # Independently check complete graph and worst triple plus
                # a deterministic first triple. All triple counts also
                # obey the full induced reference bounds.
                require(m493.coordinate_counts(adj,())==lower[()],'complete graph mismatch')
                checks['independentAdaptiveChecks']+=1
                for p in {d['worstPair'],next(iter(rows))}:
                    require(m493.coordinate_counts(adj,p)==rows[p],'adaptive triple traversal mismatch')
                    checks['independentAdaptiveChecks']+=1
                _,s_low=m494.quality(lower,base,1)
                _,d_low=m494.quality(lower,base,2)
                key=(*group,target,strategy)
                if previous is not None:
                    require(key in previous,'missing M499 profile')
                    old=previous[key]
                    require(int(old['edges'])==d['edges'] and int(old['relations'])==d['relations']
                            and old['minSinglePct']==m488.pct(s_low)
                            and old['minDoublePct']==m488.pct(d_low),'M499 lower profile mismatch')
                    focal=m498.FOCAL
                    if focal in rows and full[focal][1]:
                        require(old['focalTriplePct']==m488.pct(Fraction(rows[focal][1],full[focal][1])),
                                'M499 focal triple mismatch')
                    seen.add(key)
                    checks['m499ProfileChecks']+=1
                checks['profiles']+=1
                checks['tripleTrials']+=len(rows)
                add(strategy,target,d)
                print(f'M500_PROFILE {name} strategy={strategy} edges={d["edges"]} '
                      f'relations={d["relations"]} minSinglePct={m488.pct(s_low)} minDoublePct={m488.pct(d_low)} '
                      f'tripleTrials={d["trials"]} triplePass={d["passes"]} '
                      f'worstTriplePct={m488.pct(d["worst"])} worstTriple={m493.pair_name(d["worstPair"])} '
                      f'meanTriplePct={m488.pct(d["mean"])} '
                      f'weightedTriplePct={m488.pct(Fraction(d["numerator"],d["denominator"]))}',flush=True)
                for p,(_,r) in rows.items():
                    den=full[p][1]
                    print(f'M500_TRIPLE {name} strategy={strategy} triple={m493.pair_name(p)} '
                          f'fullRelations={den} adaptiveRelations={r} '
                          f'coveragePct={m488.pct(Fraction(r,den)) if den else "NA"}')
            for s in front(profiles):
                d=profiles[s]
                print(f'M500_FRONT {name} strategy={s} edges={d["edges"]} '
                      f'triplePass={d["passes"]} worstTriplePct={m488.pct(d["worst"])}')
            for policy,s in picks(profiles).items():
                d=profiles[s]
                add(policy,target,d)
                print(f'M500_PICK {name} policy={policy} strategy={s} edges={d["edges"]} '
                      f'triplePass={d["passes"]} worstTriplePct={m488.pct(d["worst"])}',flush=True)
            feasible=[s for s,d in profiles.items() if d['passes']==d['trials']]
            print(f'M500_TRIPLE_FEASIBLE {name} profiles={len(feasible)}',flush=True)
            model.vector.cache_clear()
        ev.vector.cache_clear()
        single_ev.vector.cache_clear()
        triple.vector.cache_clear()
        m493.closure.cache_clear()
        print(f'M500_CHECK {label} status=PASS',flush=True)
    if previous is not None:
        require(seen==set(previous),'extra M499 profiles')
    for (s,t),d in totals.items():
        print(f'M500_TOTAL strategy={s} targetPct={t} edges={d["edges"]} '
              f'relations={d["relations"]} triplePass={d["passes"]} tripleTrials={d["trials"]} '
              f'worstTriplePct={m488.pct(floors[s,t])} '
              f'meanTriplePct={m488.pct(mean_sums[s,t]/d["trials"])} '
              f'weightedTriplePct={m488.pct(Fraction(d["numerator"],d["denominator"]))}')
    m488.m487.m482.emit('M500_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M500_NOTE fixedM499Policies=1 triplesNotUsedInOriginalSelection=1 '
          'postHocRankingsNotIndependentValidation=1 paretoOverTestedProfilesOnly=1 '
          'overlappingScenariosNotIndependentSamples=1 noOriginalBytesTested=1')


def selftest():
    frames=tuple(range(1,6))
    fixed={p:[(0,0,32)] for p in combinations(frames,2)}
    sig=m488.topology(fixed)
    t=TripleCounts(sig,frames)
    base=t.rows(m498.make_selection())
    selected=t.rows(m498.make_selection(FULL,{(1,2)}))
    d=metrics(selected,base,100)
    require(d['trials']==10 and d['passes']==9 and d['worst']==0,'triple stress synthetic test')
    profiles={'a':dict(edges=10,relations=20,worst=Fraction(1,2),passes=4),
              'b':dict(edges=11,relations=20,worst=Fraction(1,2),passes=3),
              'c':dict(edges=12,relations=20,worst=Fraction(3,4),passes=5)}
    require(set(front(profiles))=={'a','c'} and picks(profiles)['bestWorst']=='c','Pareto test')
    m499.selftest()
    m493.closure.cache_clear()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path,nargs='?')
    p.add_argument('--m499-report',type=Path,help='optional completed M499 output for crosscheck')
    p.add_argument('--selftest',action='store_true')
    p.add_argument('--max-states',type=int,default=250000)
    a=p.parse_args()
    if a.max_states<1:
        p.error('--max-states must be positive')
    selftest()
    if a.selftest:
        print('M500_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states,parse_previous(a.m499_report))
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
