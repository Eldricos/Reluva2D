#!/usr/bin/env python3
"""M471: terminal-zero decomposition and full-frame normalization.
Read-only. No pairwise optimization is used to select endpoints.
"""
from pathlib import Path
from collections import defaultdict, Counter
from itertools import combinations
import hashlib
import sys
import zipfile

NAMES=("BRDGTROI.SPR","BRDGWORF.SPR","BRDGDATA.SPR","BRDGPICA.SPR","BRDGRIKR.SPR")
EXPECTED=(9,8,9,9,9)
M469={1:1,2:5,3:0,4:5,5:3,7:4,8:3,9:1}

def read_report(p):
    b=p.read_bytes()
    if b.startswith((b"\xff\xfe",b"\xfe\xff")):
        return b.decode("utf-16")
    return b.decode("utf-16-le" if b[:256].count(b"\0")>32 else "utf-8-sig")

def locate(name,roots):
    for root in roots:
        if root.is_dir():
            for p in (root/name,root/name.lower(),root/"STTNG"/name):
                if p.is_file():
                    return p.read_bytes(),str(p)
            archives=(root/"STTNG.ZIP",root/"cd"/"STTNG.ZIP")
        elif root.is_file() and zipfile.is_zipfile(root):
            archives=(root,)
        else:
            continue
        for p in archives:
            if not p.is_file() or not zipfile.is_zipfile(p):
                continue
            with zipfile.ZipFile(p) as z:
                hits=[n for n in z.namelist() if n.replace("\\","/").split("/")[-1].upper()==name]
                if len(hits)>1:
                    raise ValueError("ambiguous archive entry "+name)
                if hits:
                    return z.read(hits[0]),str(p)+":"+hits[0]
    raise FileNotFoundError(name)

def bits(data):
    return "".join(format(x,"08b") for x in data)

def suffix(a,b):
    n=0
    for x,y in zip(reversed(a),reversed(b)):
        if x!=y:
            break
        n+=1
    return n

def trim(b,n):
    return b[:-n] if n else b

def zero_count(b):
    return len(b)-len(b.rstrip("0"))

def common_suffix(strings):
    return min(suffix(strings[0],s) for s in strings[1:]) if len(strings)>1 else None

def feasible(fs):
    return [t for t in range(min(f["z"] for f in fs)+1)
            if all(0<=f["z"]-t<=7 and f["z"]-t<len(f["b"]) for f in fs)]

def main():
    assert feasible([{"z":4,"b":"1"+"0"*4},{"z":9,"b":"1"+"0"*9}])==[2,3,4]
    assert suffix("1101","0101")==3
    if len(sys.argv)<3:
        print("Usage: python scripts/stafu-m471-terminal-zero-decomposition.py m325-record-structure.txt games/STTNG games/STAFU-CD")
        return 2
    rows=defaultdict(list)
    for line in read_report(Path(sys.argv[1])).splitlines():
        if not line.startswith("SPR_M325_IMAGE "):continue
        d=dict(x.split("=",1) for x in line.split()[1:] if "=" in x)
        name=d.get("resource","").upper()
        if name in NAMES and d.get("kind")=="direct":rows[name].append(d)
    groups=defaultdict(list)
    for name,count in zip(NAMES,EXPECTED):
        raw,source=locate(name,[Path(x) for x in sys.argv[2:]])
        print(f"M471_RESOURCE resource={name} sha256={hashlib.sha256(raw).hexdigest()} source={source}")
        seen=set()
        for d in rows[name]:
            i=int(d["ordinal"],0);s=int(d["dataOffset"],0);n=int(d["dataBytes"],0);e=int(d["chunkEnd"],0)
            marker=int(d["marker"],0)
            if i in seen or s<0 or n<=0 or s+n!=e or e>len(raw):raise ValueError(f"invalid frame {name}:{i}")
            seen.add(i)
            b=bits(raw[s:e]);z=zero_count(b)
            groups[name,marker].append(dict(name=name,i=i,marker=marker,b=b,z=z))
            print(f"M471_FRAME resource={name} marker=0x{marker:08X} frame={i} bytes={n} trailingZeros={z} final32={b[-32:]}")
        if seen!=set(range(1,count+1)):raise ValueError(f"unexpected ordinals {name}: {sorted(seen)}")
    models={}
    unique_pairs=0;model_pairs=0
    for key,fs in sorted(groups.items()):
        name,marker=key
        ts=feasible(fs)
        print(f"M471_GROUP resource={name} marker=0x{marker:08X} frames={len(fs)} feasibleT={','.join(map(str,ts)) or '-'}")
        if not ts:raise ValueError(f"no feasible model {key}")
        models[key]={}
        unique_pairs+=len(fs)*(len(fs)-1)//2
        for t in ts:
            norm=[trim(f["b"],f["z"]-t) for f in fs]
            models[key][t]=norm
            cs=common_suffix(norm)
            print(f"M471_MODEL resource={name} marker=0x{marker:08X} terminalZeros={t} commonSuffix={cs if cs is not None else 'NA'} tail32={norm[0][-min(cs,32):] if cs else '-'}")
            for f,b in zip(fs,norm):
                pad=f["z"]-t
                old=M469.get(f["i"]) if name==NAMES[0] and marker==0x1000D else None
                print(f"M471_ENDPOINT resource={name} marker=0x{marker:08X} frame={f['i']} terminalZeros={t} padding={pad} endBit={len(b)} m469Match={int(old==pad) if old is not None else 'NA'}")
            for i,j in combinations(range(len(fs)),2):
                model_pairs+=1
                print(f"M471_PAIR resource={name} marker=0x{marker:08X} terminalZeros={t} a={fs[i]['i']} b={fs[j]['i']} rawSuffix={suffix(fs[i]['b'],fs[j]['b'])} normalizedSuffix={suffix(norm[i],norm[j])}")
    for marker in sorted({k[1] for k in groups}):
        fs=[f for k,v in groups.items() if k[1]==marker for f in v]
        ts=feasible(fs)
        print(f"M471_MARKER marker=0x{marker:08X} frames={len(fs)} feasibleT={','.join(map(str,ts)) or '-'}")
    controls=defaultdict(list)
    control_models=0
    for ka,kb in combinations(sorted(groups),2):
        A=groups[ka];B=groups[kb]
        scope="within" if ka[0]==kb[0] else "cross"
        marker="same" if ka[1]==kb[1] else "different"
        for i,a in enumerate(A):
            for j,b in enumerate(B):
                vals=[suffix(na[i],nb[j]) for na in models[ka].values() for nb in models[kb].values()]
                control_models+=len(vals)
                controls[scope,marker].append((suffix(a["b"],b["b"]),min(vals),max(vals)))
        for ta,na in models[ka].items():
            for tb,nb in models[kb].items():
                vals=[suffix(a,b) for a in na for b in nb]
                print(f"M471_CONTROL_MODEL resourceA={ka[0]} markerA=0x{ka[1]:08X} resourceB={kb[0]} markerB=0x{kb[1]:08X} terminalZerosA={ta} terminalZerosB={tb} pairs={len(vals)} min={min(vals)} max={max(vals)} mean={sum(vals)/len(vals):.3f} ge64={sum(v>=64 for v in vals)}")
    for (scope,marker),v in sorted(controls.items()):
        print(f"M471_CONTROL scope={scope} marker={marker} uniquePairs={len(v)} rawMax={max(x[0] for x in v)} normalizedMaxAcrossModels={max(x[2] for x in v)} pairsAnyGE64={sum(x[2]>=64 for x in v)}")
    total=sum(map(len,groups.values()))
    control_pairs=sum(map(len,controls.values()))
    assert unique_pairs+control_pairs==total*(total-1)//2
    print(f"M471_SUMMARY resources={len(NAMES)} frames={total} uniqueWithinPairs={unique_pairs} uniqueControlPairs={control_pairs} withinModelEvaluations={model_pairs} controlModelEvaluations={control_models} readOnly=1 codecConfirmed=0 selftest=PASS")
    print("M471_NOTE fixedTerminalZerosHypothesis=1 allFeasibleModelsReported=1 suffixAlignmentDoesNotIdentifyAbsoluteEndpoint=1 markerResourceConfounded=1")
    return 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:
        print(f"M471_ERROR {e}")
        raise SystemExit(2)
