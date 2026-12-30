#!/usr/bin/env python3
"""M498: compare frame-separator recurrence across graph selections.

Use full refined, M488, M491, M494 and seeded whole-pair removal controls
nearest in edge budget to M491/M494. Controls are not coverage-selected.
Only aggregate graph topology counts are produced, not payloads or assets.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations
import importlib.util
from pathlib import Path
import random

spec=importlib.util.spec_from_file_location(
    'm497',Path(__file__).with_name('stafu-m497-separator-recurrence.py'))
m497=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m497)
m496,m495,m494,m493,m492,m491,m488,m485,m483,m473=(m497.m496,m497.m495,m497.m494,m497.m493,
    m497.m495.m492,m497.m491,m497.m488,m497.m485,m497.m483,m497.m473)
require=m497.require
FULL=m497.FULL
TARGETS=m497.TARGETS
FOCAL=(2,5,7)
SEEDS=(49801,49802,49803,49804,49805,49806,49807,49808,49809,49810,49811,49812)


def budget_control(costs,budget,seed):
    """Exact nearest attainable whole-pair edge budget via subset-sum bitset."""
    total=sum(costs.values())
    require(0<=budget<=total,'invalid control budget')
    wanted=total-budget
    pairs=sorted(costs)
    random.Random(seed).shuffle(pairs)
    bits=1
    history=[bits]
    for p in pairs:
        bits|=bits<<costs[p]
        history.append(bits)
    # In a tie prefer retaining more edges. No coverage data used.
    removed_cost=next(n for d in range(total+1)
                      for n in (wanted-d,wanted+d) if 0<=n<=total and (bits>>n)&1)
    left=removed_cost
    removed=set()
    for i in range(len(pairs)-1,-1,-1):
        if (history[i]>>left)&1:
            continue
        p=pairs[i]
        removed.add(p)
        left-=costs[p]
        require(left>=0 and (history[i]>>left)&1,'subset-sum traceback')
    require(left==0 and sum(costs[p] for p in removed)==removed_cost,'budget conservation')
    return removed,total-removed_cost


def make_selection(mask=FULL,removed=(),restored=(),mode='fixedBand'):
    return dict(mask=mask,removed=frozenset(removed),restored=frozenset(restored),mode=mode)


def selected_sig(sig,sel):
    return m496.selected_signature(sig,sel,sel)


@lru_cache(maxsize=40000)
def witnesses(full,sub,frames):
    """All minimum ordinary and relative witnesses, searched by order."""
    before=set(combinations(frames,2))
    require(m493.closure(sub,())[1]==before,'subcomponent closure')
    ordinary={}
    relative={}
    for k in range(1,len(frames)-1):
        for omit in combinations(frames,k):
            loss={p for p in before if not set(p).intersection(omit)}-m493.closure(sub,omit)[1]
            if not loss:
                continue
            if not ordinary or len(next(iter(ordinary)))==k:
                ordinary[omit]=len(loss)
            rel=loss&m493.closure(full,omit)[1]
            if rel:
                relative[omit]=len(rel)
        if relative:
            break
    require(not relative or len(next(iter(ordinary)))<=len(next(iter(relative))),'separator order')
    return ordinary,relative


def profile(signatures,sel):
    hist=defaultdict(Counter)
    recurrence=defaultdict(Counter)
    counts=Counter()
    for full,mult in signatures.items():
        chosen=selected_sig(full,sel)
        for frames,sub in m496.components(full,chosen):
            counts['components']+=mult
            counts['edges']+=mult*len(sub)
            counts['relations']+=mult*len(frames)*(len(frames)-1)//2
            if len(frames)<2:
                counts['isolated']+=mult
                continue
            counts['nontrivial']+=mult
            # Strip band labels for cache and topology equivalence.
            f=tuple((a,b,1) for a,b,_ in full)
            s=tuple((a,b,1) for a,b,_ in sub)
            for kind,ws in zip(('ordinary','relative'),witnesses(f,s,frames)):
                order=len(next(iter(ws))) if ws else 'none'
                hist[kind,order]['components']+=mult
                for omit,loss in ws.items():
                    recurrence[kind,order][omit]+=mult
                    hist[kind,order]['incidences']+=mult
                    hist[kind,order]['witnessLoss']+=loss*mult
    require(sum(v['components'] for (kind,_),v in hist.items() if kind=='relative')==counts['nontrivial'],
            'component partition')
    require(sum(v['components'] for (kind,_),v in hist.items() if kind=='ordinary')==counts['nontrivial'],
            'ordinary component partition')
    return counts,hist,recurrence


class Counts:
    def __init__(self,signatures,frames):
        self.signatures=signatures
        self.cases=((),*((f,) for f in sorted(frames)),*combinations(sorted(frames),2))
        self.vector=lru_cache(maxsize=30000)(self._vector)

    def _vector(self,sig):
        return tuple((a,len(b)) for a,b in (m493.closure(sig,p) for p in self.cases))

    def rows(self,sel):
        sums=[[0,0] for _ in self.cases]
        for sig,n in self.signatures.items():
            selected=selected_sig(sig,sel)
            for i,(e,r) in enumerate(self.vector(selected)):
                sums[i][0]+=e*n
                sums[i][1]+=r*n
        return {p:tuple(v) for p,v in zip(self.cases,sums)}


def emit_profile(label,signatures,counts_engine,sel,base,target,budget=None):
    counts,hist,recurrence=profile(signatures,sel)
    rows=counts_engine.rows(sel)
    require((counts['edges'],counts['relations'])==rows[()],'profile vs closure mismatch')
    for orders in ('ordinary','relative'):
        for (kind,order),d in sorted(hist.items(),key=lambda x:str(x[0])):
            if kind!=orders:
                continue
            ws=recurrence[kind,order]
            top=max(ws,key=lambda p:(ws[p],p),default=())
            print(f'M498_ORDER {label} kind={kind} order={order} components={d["components"]} '
                  f'incidences={d["incidences"]} distinctWitnesses={len(ws)} '
                  f'topWitness={m493.pair_name(top) or "none"} topRecurrence={ws[top]} '
                  f'topRecurrencePct={m488.pct(Fraction(ws[top],d["components"]))} '
                  f'focalRecurrence={ws[FOCAL]}')
    d=dict(counts)
    for n in (1,2):
        cov=[Fraction(rows[f][1],base[f][1]) for f in base if len(f)==n and base[f][1]]
        d['minSinglePct' if n==1 else 'minDoublePct']=m488.pct(min(cov,default=Fraction(1)))
        d['singlePass' if n==1 else 'doublePass']=sum(v>=Fraction(target,100) for v in cov)
        d['singleTrials' if n==1 else 'doubleTrials']=len(cov)
    for kind in ('ordinary','relative'):
        d[kind+'Order3']=hist[kind,3]['components']
        d[kind+'Focal']=recurrence[kind,3][FOCAL]
    if budget is not None:
        d['budget']=budget
        d['budgetDelta']=counts['edges']-budget
    m488.m487.m482.emit('M498_PROFILE',label,d)
    return d,rows


def audit(groups,partitions,anchors,limit):
    checks=Counter()
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,cert,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,_=m488.evaluate(fixed,frames)
        checks.update(groups=1,certificateTrials=cert)
        if not values[FULL][None][1]:
            print(f'M498_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        signatures=m488.topology(fixed)
        ev=m491.Evaluator(frames)
        engine=Counts(signatures,frames)
        full=make_selection()
        base=engine.rows(full)
        costs={p:sum(n for _,_,n in runs) for p,runs in fixed.items() if runs}
        require(sum(costs.values())==base[()][0],'full pair cost mismatch')
        for target in TARGETS:
            name=f'{label} targetPct={target}'
            robust=m488.choose(values,target,True)[0]
            _,start=m492.start_selection(fixed,signatures,ev,values,target)
            source,best=m495.select_repair(fixed,signatures,frames,ev,values,base,target)
            selections={'full':full,'M488':make_selection(robust),
                        'M491':make_selection(start['mask'],start['removed']),
                        'M494':make_selection(source['mask'],source['removed'],best['restored'],best['mode'])}
            expected={'full':base[()][0],'M488':values[robust][None][0],
                      'M491':start['rows'][None][0],'M494':best['rows'][()][0]}
            for mode,sel in selections.items():
                d,rows=emit_profile(name+f' selection={mode}',signatures,engine,sel,base,target)
                require(d['edges']==expected[mode],'prior selection crosscheck')
                if mode=='M494':
                    require(rows==best['rows'],'M494 scenario crosscheck')
                checks['priorProfiles']+=1
            for mode in ('M491','M494'):
                budget=expected[mode]
                seen=set()
                for seed in SEEDS:
                    removed,edges=budget_control(costs,budget,seed)
                    token=frozenset(removed)
                    if token in seen:
                        continue
                    seen.add(token)
                    sel=make_selection(FULL,removed)
                    d,_=emit_profile(name+f' selection=control matchedTo={mode} seed={seed}',
                                     signatures,engine,sel,base,target,budget)
                    require(d['edges']==edges,'control budget crosscheck')
                    checks['controlProfiles']+=1
                    if len(seen)==3:
                        break
                print(f'M498_CONTROL_COUNT {name} matchedTo={mode} distinctControls={len(seen)}',flush=True)
        ev.vector.cache_clear()
        engine.vector.cache_clear()
        witnesses.cache_clear()
        m493.closure.cache_clear()
        print(f'M498_CHECK {label} status=PASS',flush=True)
    m488.m487.m482.emit('M498_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M498_NOTE fullRelativeNoneByDefinition=1 ordinaryCutIncludesFullGraph=1 '
          'controlsNearestWholePairBudgetNotCoverageSelected=1 '
          'seededControlsNotStatisticalSample=1 frameLabelsRetained=1 '
          'noOriginalBytesTested=1 notDecoderEvidence=1')


def selftest():
    costs={(1,2):4,(1,3):6,(2,3):9}
    removed,edges=budget_control(costs,9,49801)
    require(edges==9 and sum(costs[p] for p in removed)==10,'exact budget test')
    # Full path has an ordinary cut; relative to itself no extra cut.
    path=((1,2,1),(2,3,1))
    ordinary,relative=witnesses(path,path,(1,2,3))
    require(ordinary=={(2,):1} and not relative,'full comparator ordinary cut')
    full=((1,2,1),(1,3,1),(2,3,1))
    ordinary,relative=witnesses(full,path,(1,2,3))
    require(relative=={(2,):1},'relative path cut')
    m497.selftest()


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
        print('M498_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
