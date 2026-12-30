#!/usr/bin/env python3
"""M486: choose minimum-cost length-band subsets per active resource group.

Exhaustive subset comparison on fixed M481 coordinate graphs. The global
objective is separable because no edges cross resource/marker groups.
No binary bytes or decoded assets are read or generated.
"""
import argparse
from collections import Counter, defaultdict
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location(
    'm485',Path(__file__).with_name('stafu-m485-combined-length-bands.py'))
m485=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m485)
m483,m482,m473=m485.m483,m485.m482,m485.m473
require=m485.require
FULL=m485.FULL


def eligible(t,base,target):
    return not t['ambiguousEdges'] and (
        100*t['baselineRelationsRetained']>=target*base['consistentRelations'])


def choose(values,target):
    base=values[FULL]
    candidates=[m for m,t in values.items() if eligible(t,base,target)]
    require(bool(candidates),'no feasible subset')
    # Direct edges first, then greater closure retention, then fewer bands.
    mask=min(candidates,key=lambda m:(values[m]['directEdges'],
              -values[m]['baselineRelationsRetained'],m.bit_count(),m))
    return mask,len(candidates)


def uniform(groups,target):
    """Minimum one common band mask satisfying every active group."""
    candidates=[mask for mask in range(1,FULL+1) if all(
        eligible(values[mask],values[FULL],target) for values in groups.values())]
    require(bool(candidates),'no uniform feasible subset')
    mask=min(candidates,key=lambda m:(
        sum(v[m]['directEdges'] for v in groups.values()),
        -sum(v[m]['baselineRelationsRetained'] for v in groups.values()),
        m.bit_count(),m))
    return mask,len(candidates)


def parse_m485(path):
    report=m473.read_report(path)
    groups=defaultdict(dict)
    summary=None
    fields=('directEdges','consistentRelations','baselineRelationsRetained',
            'ambiguousEdges','runs32','longest','anchors','closedWedges','wedges',
            'combinedOnlyRelations','multiFrameNodes')
    for line in report.splitlines():
        if line.startswith('M485_SUBSET '):
            d=dict(x.split('=',1) for x in line.split()[1:])
            if d['mode']!='refined':
                continue
            key=(d['resource'],d['marker'])
            mask=int(d['mask'])
            require(mask not in groups[key] and 1<=mask<=FULL,'duplicate or invalid mask')
            groups[key][mask]={k:int(d[k]) for k in fields}
        elif line.startswith('M485_SUMMARY '):
            require(summary is None,'duplicate summary')
            summary=dict(x.split('=',1) for x in line.split()[1:])
    require(summary is not None and summary['checks']=='PASS' and
            summary['m483Crosscheck']=='PASS' and summary['selftest']=='PASS','M485 checks missing')
    require(len(groups)==int(summary['groups']) and
            all(set(v)==set(range(1,FULL+1)) for v in groups.values()),'incomplete M485 report')
    return groups


def audit(groups,partitions,anchors,targets,limit,report):
    all_values={}
    fixed_pairs={}
    checks=Counter()
    for group in sorted(groups):
        label=f'resource={group[0]} marker={group[1]}'
        raw={k[2:]:v for k,v in anchors.items() if k[:2]==group}
        fixed,_,count,_,certificate,_=m483.solve(raw,limit)
        require(count==1,'nonunique refined baseline')
        values,evaluations=m485.group_audit(fixed,True)
        checks.update(dict(groups=1,certificateTrials=certificate,
                           logicalSubsets=len(values),snapshotEvaluations=evaluations))
        if report is not None:
            require(group in report,'M485 group missing')
            for mask,t in values.items():
                require(all(t[k]==v for k,v in report[group][mask].items()),
                        'M485 subset crosscheck failed')
                checks['m485Crosschecks']+=1
        if not values[FULL]['consistentRelations']:
            print(f'M486_SKIP {label} reason=noBaselineRelations')
            continue
        all_values[group]=values
        fixed_pairs[group]=fixed
        print(f'M486_BASE {label} edges={values[FULL]["directEdges"]} '
              f'relations={values[FULL]["consistentRelations"]} '
              f'runs32={values[FULL]["runs32"]} subsets={len(values)}',flush=True)
    if report is not None:
        require(set(report)==set(groups),'extra M485 group')
    require(bool(all_values),'no active resource groups')
    baseline=Counter()
    for values in all_values.values():
        m482.add(baseline,values[FULL])
    verified=set()
    for target in targets:
        common,common_count=uniform(all_values,target)
        adaptive=Counter()
        pooled_uniform=Counter()
        min_adaptive=100.0
        min_uniform=100.0
        for group,values in sorted(all_values.items()):
            label=f'resource={group[0]} marker={group[1]}'
            mask,count=choose(values,target)
            base=values[FULL]
            t=values[mask]
            u=values[common]
            require(t['directEdges']<=u['directEdges'],'adaptive optimum worse than uniform')
            # Rebuild the selected subset independently using M483 counters.
            if (group,mask) not in verified:
                selected=m485.select(fixed_pairs[group],mask)
                independent,*_=m483.graph_metrics(selected)
                for a,b in [('directEdges','edges'),('consistentRelations','consistentRelations'),
                            ('ambiguousEdges','ambiguousEdges'),('runs32','runs32'),
                            ('longest','longest'),('closedWedges','closedWedges')]:
                    require(t[a]==independent[b],'selected subset crosscheck failed')
                verified.add((group,mask))
            m482.add(adaptive,t)
            m482.add(pooled_uniform,u)
            retention=100*t['baselineRelationsRetained']/base['consistentRelations']
            min_adaptive=min(min_adaptive,retention)
            min_uniform=min(min_uniform,100*u['baselineRelationsRetained']/base['consistentRelations'])
            print(f'M486_CHOICE {label} targetPct={target} mask={mask} '
                  f'bands={m485.names(mask)} feasibleSubsets={count} '
                  f'edges={t["directEdges"]} edgePct={m482.m475.pct(t["directEdges"],base["directEdges"])} '
                  f'relations={t["baselineRelationsRetained"]} relationPct={retention:.4f} '
                  f'runs32={t["runs32"]} longest={t["longest"]} '
                  f'ambiguousEdges={t["ambiguousEdges"]}')
        for mode,t,floor in [('adaptive',adaptive,min_adaptive),('uniform',pooled_uniform,min_uniform)]:
            print(f'M486_TOTAL targetPct={target} mode={mode} '
                  f'edges={t["directEdges"]} edgePct={m482.m475.pct(t["directEdges"],baseline["directEdges"])} '
                  f'relations={t["baselineRelationsRetained"]} '
                  f'relationPct={m482.m475.pct(t["baselineRelationsRetained"],baseline["consistentRelations"])} '
                  f'minGroupRelationPct={floor:.4f} runs32={t["runs32"]} longest={t["longest"]} '
                  f'ambiguousEdges={t["ambiguousEdges"]}')
        print(f'M486_COMPARE targetPct={target} uniformMask={common} uniformBands={m485.names(common)} '
              f'uniformFeasibleSubsets={common_count} '
              f'edgesSavedVsUniform={pooled_uniform["directEdges"]-adaptive["directEdges"]} '
              f'edgesSavedVsFull={baseline["directEdges"]-adaptive["directEdges"]}')
    checks['selectedRebuildChecks']=len(verified)
    checks['activeGroups']=len(all_values)
    m482.emit('M486_SUMMARY','checks=PASS selftest=PASS readOnly=1 decoderConfirmed=0',checks)
    print('M486_NOTE optimumOverExistingBandSubsetsOnly=1 '
          'minDirectEdgesSubjectToPerGroupCoverage=1 '
          'noCrossGroupEdges=1 noRematchingOrBinaryValidation=1 '
          'emptyGroupsExcludedFromCoverage=1')


def selftest():
    # Two independent groups with different cheap feasible masks. Using
    # a common mask must retain the expensive full combination.
    def t(e,r):
        return dict(directEdges=e,baselineRelationsRetained=r,consistentRelations=r,
                    ambiguousEdges=0)
    a={m:t(100,100) for m in range(1,FULL+1)}
    b={m:t(100,100) for m in range(1,FULL+1)}
    a[1]=t(60,90)
    b[2]=t(55,95)
    a[2]=t(10,89)
    b[1]=t(10,89)
    require(choose(a,90)[0]==1 and choose(b,90)[0]==2,'adaptive choice')
    require(choose(a,95)[0]!=1,'coverage floor')
    mask,_=uniform({'a':a,'b':b},90)
    require(a[mask]['directEdges']+b[mask]['directEdges']==200,'uniform choice')
    m485.selftest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report',type=Path,nargs='?',help='M472 report')
    parser.add_argument('--m485-report',type=Path,help='optional previous report crosscheck')
    parser.add_argument('--targets',type=int,nargs='+',default=[90,95])
    parser.add_argument('--max-states',type=int,default=250000)
    parser.add_argument('--selftest',action='store_true')
    args=parser.parse_args()
    if args.max_states<1 or any(not 1<=n<=100 for n in args.targets):
        parser.error('positive max-states and targets between 1 and 100 required')
    selftest()
    if args.selftest:
        print('M486_SELFTEST status=PASS')
    if args.report:
        audit(*m473.parse(m473.read_report(args.report)),sorted(set(args.targets)),
              args.max_states,parse_m485(args.m485_report) if args.m485_report else None)
    elif not args.selftest:
        parser.error('provide an M472 report or --selftest')


if __name__=='__main__':
    main()
