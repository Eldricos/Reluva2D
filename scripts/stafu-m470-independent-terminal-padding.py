#!/usr/bin/env python3
"""M470: independently infer candidate endpoints from terminal zero runs.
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

def selftest():
    assert zero_count("101000")==3
    assert zero_count("101")==0
    assert suffix("1101","0101")==3
    assert trim("101000",3)=="101"
    assert trim("101",0)=="101"
    assert common_suffix(["101","1101","001"])==2

def main():
    selftest()
    if len(sys.argv)<3:
        print("Usage: python scripts/stafu-m470-independent-terminal-padding.py m325-record-structure.txt games/STTNG games/STAFU-CD")
        return 2
    rows=defaultdict(list)
    for line in read_report(Path(sys.argv[1])).splitlines():
        if not line.startswith("SPR_M325_IMAGE "):
            continue
        d=dict(x.split("=",1) for x in line.split()[1:] if "=" in x)
        name=d.get("resource","").upper()
        if name in NAMES and d.get("kind")=="direct":
            rows[name].append(d)
    frames=[]
    for name,count in zip(NAMES,EXPECTED):
        raw,source=locate(name,[Path(x) for x in sys.argv[2:]])
        print(f"M470_RESOURCE resource={name} sha256={hashlib.sha256(raw).hexdigest()} source={source}")
        seen=set()
        for d in rows[name]:
            i=int(d["ordinal"],0);s=int(d["dataOffset"],0);n=int(d["dataBytes"],0);e=int(d["chunkEnd"],0)
            marker=int(d["marker"],0)
            if i in seen or s<0 or n<=0 or s+n!=e or e>len(raw):
                raise ValueError(f"invalid frame {name}:{i}")
            seen.add(i)
            b=bits(raw[s:e]);z=zero_count(b)
            # Candidate rule: last set bit is the final meaningful bit.
            # Reject zero runs longer than a single byte's possible padding.
            pad=z if z<=7 and z<len(b) else None
            normalized=trim(b,pad) if pad is not None else None
            f=dict(name=name,i=i,marker=marker,b=b,z=z,pad=pad,norm=normalized)
            frames.append(f)
            print(f"M470_FRAME resource={name} frame={i} marker=0x{marker:08X} bytes={n} lastByte=0x{raw[e-1]:02X} trailingZeros={z} candidatePad={pad} candidateEndBit={len(normalized) if normalized is not None else 'NA'} final32={b[-32:]} normalizedTail32={normalized[-32:] if normalized is not None else 'NA'} fileEnd={e}")
            if name==NAMES[0] and i in M469:
                old=M469[i]
                print(f"M470_M469 frame={i} fittedTrim={old} independentTrim={pad} difference={pad-old if pad is not None else 'NA'} fittedRemovedAllZero={int(set(b[-old:] if old else '')<= {'0'})}")
        if seen!=set(range(1,count+1)):
            raise ValueError(f"unexpected frame ordinals {name}: {sorted(seen)}")
    groups=defaultdict(list)
    for f in frames:
        groups[f["name"],f["marker"]].append(f)
    pair_count=0
    for (name,marker),fs in sorted(groups.items()):
        valid=[f for f in fs if f["norm"] is not None]
        cs=common_suffix([f["norm"] for f in valid])
        print(f"M470_GROUP resource={name} marker=0x{marker:08X} frames={len(fs)} valid={len(valid)} commonNormalizedSuffix={cs if cs is not None else 'NA'} commonTail32={valid[0]['norm'][-min(cs,32):] if cs else '-'}")
        for a,b in combinations(valid,2):
            raw=suffix(a["b"],b["b"]);norm=suffix(a["norm"],b["norm"])
            pair_count+=1
            print(f"M470_PAIR resource={name} marker=0x{marker:08X} a={a['i']} b={b['i']} rawSuffix={raw} normalizedSuffix={norm} trimA={a['pad']} trimB={b['pad']} improvement={norm-raw}")
    for marker in sorted({f["marker"] for f in frames}):
        fs=[f for f in frames if f["marker"]==marker]
        valid=[f for f in fs if f["norm"] is not None]
        hist=Counter(f["z"] for f in fs)
        tails=Counter(f["norm"][-16:] for f in valid)
        print(f"M470_MARKER marker=0x{marker:08X} frames={len(fs)} valid={len(valid)} zeroHistogram={','.join(f'{k}:{v}' for k,v in sorted(hist.items()))} normalizedTail16Histogram={','.join(f'{k}:{v}' for k,v in sorted(tails.items()))}")
    controls=defaultdict(list)
    for a,b in combinations(frames,2):
        if a["norm"] is None or b["norm"] is None:
            continue
        if a["name"]==b["name"] and a["marker"]==b["marker"]:
            continue
        key=("within" if a["name"]==b["name"] else "cross","same" if a["marker"]==b["marker"] else "different")
        controls[key].append((suffix(a["b"],b["b"]),suffix(a["norm"],b["norm"])))
    for (scope,marker),values in sorted(controls.items()):
        print(f"M470_CONTROL scope={scope} marker={marker} pairs={len(values)} rawMax={max(x[0] for x in values)} normalizedMax={max(x[1] for x in values)} normalizedMean={sum(x[1] for x in values)/len(values):.3f} normalizedGE64={sum(x[1]>=64 for x in values)}")
    print(f"M470_SUMMARY resources={len(NAMES)} frames={len(frames)} withinGroupPairs={pair_count} validCandidates={sum(f['norm'] is not None for f in frames)} readOnly=1 codecConfirmed=0 selftest=PASS")
    print("M470_NOTE lastSetBitRuleIsHypothesis=1 noPairwiseEndpointOptimization=1 finalOneForcedByRule=1 zeroRunMayIncludeMeaningfulBits=1 markerAndResourceConfounded=1")
    return 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:
        print(f"M470_ERROR {e}")
        raise SystemExit(2)
