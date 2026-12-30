#!/usr/bin/env python3
"""M488: minimum-cost band subsets satisfying full and single-frame coverage.

Only coordinate graph topology is analyzed. No payloads, rematching,
reconstruction, rendering, or decoder inference.
"""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm487',Path(__file__).with_name('stafu-m487-frame-robustness.py'))
m487=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m487)
m486,m485,m483,m484,m473=m487.m486,m487.m485,m487.m483,m487.m484,m487.m473
require=m487.require
FULL=m485.FULL
TARGETS=(90,95)


def topology(pairs):
    """Collapse identical band-labelled frame topologies with multiplicity."""
    adj=m484.m474.graph(pairs)
    labels={}
    for (a,b),runs in pairs.items():
        for x,y,n in runs:
            bit=1<<m485.band_index(n)
            for i in range(n):
                e=tuple(sorted(((a,x+i),(b,y+i))))
                require(e not in labels,'duplicate direct edge')
                labels[e]=bit
    counts=Counter()
    for c in m484.m474.components(adj):
        require(len({f for f,_ in c})==len(c),'ambiguous component')
        signature=tuple(sorted((u[0],v[0],labels[u,v])
                               for u in c for v in adj[u] if u<v))
        counts[signature]+=1
    require(sum(len(s)*n for s,n in counts.items())==len(labels),'edge conservation')
    return counts


def closure(signature,mask,omit):
    parent={}
    def root(f):
        while parent[f]!=f:
            f=parent[f]
        return f
    edges=0
    for a,b,bit in signature:
        if not mask&bit or omit in (a,b):
            continue
        edges+=1
        parent.setdefault(a,a)
        parent.setdefault(b,b)
        parent[root(a)]=root(b)
    sizes=Counter(root(f) for f in parent)
    return edges,sum(n*(n-1)//2 for n in sizes.values())


def evaluate(pairs,frames):
    signatures=topology(pairs)
    cases=(None,*sorted(frames))
    values={}
    for mask in range(1,FULL+1):
        rows={}
        for frame in cases:
            e=r=0
            for sig,n in signatures.items():
                a,b=closure(sig,mask,frame)
                e+=a*n
                r+=b*n
            rows[frame]=(e,r)
        values[mask]=rows
    for mask,rows in values.items():
        for f,(e,r) in rows.items():
            require(e<=r and r<=values[FULL][f][1],'closure bound')
            for bit in range(len(m485.BANDS)):
                bigger=values[mask|(1<<bit)][f]
                require(e<=bigger[0] and r<=bigger[1],'subset monotonicity')
    return values,len(signatures)


def eligible(rows,base,target,robust):
    return all(100*rows[f][1]>=target*base[f][1]
               for f in base if robust or f is None)


def choose(values,target,robust):
    candidates=[m for m,t in values.items() if eligible(t,values[FULL],target,robust)]
    require(bool(candidates),'no feasible subset')
    # Identical objective/ties to M486; only feasible set changes.
    mask=min(candidates,key=lambda m:(values[m][None][0],-values[m][None][1],
                                     m.bit_count(),m))
    return mask,len(candidates)


def coverage(rows,base,frames):
    return [(f,Fraction(rows[f][1],base[f][1])) for f in frames if base[f][1]]


def pct(frac):
    return f'{100*float(frac):.4f}'


def validate(pairs,values,masks,frames):
    checks=0
    # Independent coordinate snapshot counts for chosen complete graphs
    # and each omission. Topology aggregation is only an optimization.
    for mask in sorted(set(masks)):
        chosen=m485.select(pairs,mask)
        for frame in (None,*sorted(frames)):
            snap=m484.snapshot(chosen if frame is None else m487.omit(chosen,frame))
            require(not snap[2] and (len(snap[1]),len(snap[3]))==values[mask][frame],
                    'independent snapshot mismatch')
            checks+=1
    return checks


def audit(groups,partitions,anchors,limit):
    totals={t:Counter() for t in TARGETS}
    checks=Counter()
    for group,frames in sorted(groups.items()):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,certificate,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,signatures=evaluate(fixed,frames)
        base=values[FULL]
        checks.update(groups=1,certificateTrials=certificate,
                      logicalSubsets=len(values),logicalScenarios=len(values)*len(base),
                      topologySignatures=signatures)
        if not base[None][1]:
            print(f'M488_SKIP {label} reason=noBaselineRelations',flush=True)
            continue
        checks['activeGroups']+=1
        chosen={t:(choose(values,t,False),choose(values,t,True)) for t in TARGETS}
        masks={FULL}
        for t,((old,_),(new,_)) in chosen.items():
            masks.update([old,new])
        # Verify every chosen mask plus full graph by previous method.
        checks['independentSnapshotChecks']+=validate(fixed,values,masks,frames)
        for mask,rows in sorted(values.items()):
            cov=coverage(rows,base,sorted(frames))
            print(f'M488_SUBSET {label} mask={mask} bands={m485.names(mask)} '
                  f'edges={rows[None][0]} relations={rows[None][1]} '
                  f'minFramePct={pct(min((v for _,v in cov),default=Fraction(1)))} '
                  f'eligible90={int(eligible(rows,base,90,True))} '
                  f'eligible95={int(eligible(rows,base,95,True))}')
        for t,((old,old_count),(new,new_count)) in chosen.items():
            o,n=values[old],values[new]
            require(n[None][0]>=o[None][0] and new_count<=old_count,'optimum cost bound')
            old_cov=coverage(o,base,sorted(frames))
            new_cov=coverage(n,base,sorted(frames))
            worst,low=min(new_cov,key=lambda v:v[1],default=(None,Fraction(1)))
            require(low>=Fraction(t,100),'robust floor')
            old_worst,old_low=min(old_cov,key=lambda v:v[1],default=(None,Fraction(1)))
            for frame,v in new_cov:
                print(f'M488_OMIT {label} targetPct={t} frame={frame} fullRelations={base[frame][1]} '
                      f'oldRelations={o[frame][1]} robustRelations={n[frame][1]} coveragePct={pct(v)}')
            print(f'M488_CHOICE {label} targetPct={t} oldMask={old} robustMask={new} '
                  f'bands={m485.names(new)} oldFeasible={old_count} robustFeasible={new_count} '
                  f'fullEdges={base[None][0]} oldEdges={o[None][0]} robustEdges={n[None][0]} '
                  f'addedEdges={n[None][0]-o[None][0]} savedEdges={base[None][0]-n[None][0]} '
                  f'fullCoveragePct={pct(Fraction(n[None][1],base[None][1]))} '
                  f'oldWorstPct={pct(old_low)} oldWorstFrame={old_worst} '
                  f'robustWorstPct={pct(low)} worstFrame={worst}',flush=True)
            totals[t].update(fullEdges=base[None][0],oldEdges=o[None][0],
                             robustEdges=n[None][0],fullRelations=base[None][1],
                             oldRelations=o[None][1],robustRelations=n[None][1],
                             nonemptyTrials=len(new_cov),
                             oldPass=sum(v>=Fraction(t,100) for _,v in old_cov),
                             robustPass=sum(v>=Fraction(t,100) for _,v in new_cov))
        print(f'M488_CHECK {label} status=PASS',flush=True)
    for target,counts in totals.items():
        counts['addedEdges']=counts['robustEdges']-counts['oldEdges']
        counts['savedEdges']=counts['fullEdges']-counts['robustEdges']
        m487.m482.emit('M488_TOTAL',f'targetPct={target}',counts)
    m487.m482.emit('M488_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M488_NOTE optimumOverExistingBandSubsetsOnly=1 fixedRefinement=1 '
          'frameOmissionsUsedForSelectionNotIndependentValidation=1 '
          'emptyDenominatorsExcluded=1 noOriginalBytesTested=1')


def selftest():
    # Two long path edges and one shorter redundant bridge. The path
    # covers every complete-graph relation but fails on center removal.
    pairs={(1,2):[(0,10,48)],(2,3):[(10,20,48)],(1,3):[(0,20,32)]}
    frames=(1,2,3)
    values,_=evaluate(pairs,frames)
    require(choose(values,100,False)[0]==2,'full-only path optimum')
    require(choose(values,100,True)[0]==3,'robust optimum')
    validate(pairs,values,range(1,FULL+1),frames)
    m487.selftest()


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
        print('M488_SELFTEST status=PASS')
    if a.report:
        audit(*m473.parse(m473.read_report(a.report)),a.max_states)
    elif not a.selftest:
        p.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
