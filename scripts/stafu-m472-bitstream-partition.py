#!/usr/bin/env python3
"""M472: model-invariant partition and internal divergence mapping.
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

def prefix(a,b):
    return suffix(a[::-1],b[::-1])

def longest(a,b):
    # Exact longest common substring, deterministic earliest tie.
    prev=[0]*(len(b)+1)
    best=(0,0,0)
    for i,x in enumerate(a,1):
        cur=[0]*(len(b)+1)
        for j,y in enumerate(b,1):
            if x==y:
                n=prev[j-1]+1
                cur[j]=n
                if n>best[0]:best=(n,i-n,j-n)
        prev=cur
    return best

def fragments(a,b,amin,bmin,threshold=32):
    # Recursive noncrossing anchors, not an exhaustive fragment inventory.
    stack=[(a,b,amin,bmin)]
    while stack:
        x,y,ax,by=stack.pop()
        if min(len(x),len(y))<threshold:continue
        n,i,j=longest(x,y)
        if n<threshold:continue
        yield ax+i,by+j,n
        stack.append((x[i+n:],y[j+n:],ax+i+n,by+j+n))
        stack.append((x[:i],y[:j],ax,by))

def context(b,p):
    return b[max(0,p-16):p]+"|"+b[p:p+16]

def main():
    assert longest("001101","111010")== (4,2,1)
    assert prefix("110","111")==2
    assert suffix("101","001")==2
    assert list(fragments("001101","111010",0,0,4))==[(2,1,4)]
    if len(sys.argv)<3:
        print("Usage: python scripts/stafu-m472-bitstream-partition.py m325-record-structure.txt games/STTNG games/STAFU-CD")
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
        print(f"M472_RESOURCE resource={name} sha256={hashlib.sha256(raw).hexdigest()} source={source}")
        seen=set()
        for d in rows[name]:
            i=int(d["ordinal"],0);s=int(d["dataOffset"],0);n=int(d["dataBytes"],0);e=int(d["chunkEnd"],0);marker=int(d["marker"],0)
            if i in seen or s<0 or n<=0 or s+n!=e or e>len(raw):raise ValueError(f"invalid frame {name}:{i}")
            seen.add(i)
            rawbits=bits(raw[s:e]);b=rawbits.rstrip("0")
            if not b:raise ValueError("all-zero payload has no set-bit anchor")
            groups[name,marker].append((i,b))
            print(f"M472_FRAME resource={name} marker=0x{marker:08X} frame={i} rawBits={len(rawbits)} anchorEnd={len(b)} trailingZeros={len(rawbits)-len(b)}")
        if seen!=set(range(1,count+1)):raise ValueError(f"unexpected ordinals {name}: {sorted(seen)}")
    pairs=anchors=0
    recurrent=defaultdict(set)
    for (name,marker),fs in sorted(groups.items()):
        fs.sort()
        tag=f"resource={name} marker=0x{marker:08X}"
        if len(fs)<2:
            print(f"M472_GROUP {tag} frames=1 prefix=NA suffix=NA")
            continue
        gp=min(prefix(fs[0][1],b) for _,b in fs[1:])
        gs=min(suffix(fs[0][1],b) for _,b in fs[1:])
        print(f"M472_GROUP {tag} frames={len(fs)} prefix={gp} suffix={gs}")
        for i,b in fs:
            end=len(b)-min(gs,len(b)-gp)
            print(f"M472_GROUP_PARTITION {tag} frame={i} prefixEnd={gp} middleStart={gp} middleEnd={end} suffixStart={end} suffixEnd={len(b)} overlapClipped={int(gp+gs>len(b))}")
        for (i,a),(j,b) in combinations(fs,2):
            pairs+=1
            p=prefix(a,b);s0=suffix(a,b);s=min(s0,min(len(a),len(b))-p)
            ae=len(a)-s;be=len(b)-s
            assert 0<=p<=ae<=len(a) and 0<=p<=be<=len(b)
            pairtag=f"{tag} a={i} b={j}"
            print(f"M472_PARTITION {pairtag} prefix={p} suffix={s} rawSuffix={s0} middleA={p}:{ae} middleB={p}:{be} middleDelta={be-ae} overlapClipped={int(s!=s0)}")
            for label,x,y in (("prefixEnd",p,p),("suffixStart",ae,be)):
                print(f"M472_BOUNDARY {pairtag} kind={label} posA={x} posB={y} contextA={context(a,x)} contextB={context(b,y)}")
            found=sorted(fragments(a[p:ae],b[p:be],p,p))
            lasta=lastb=p
            for x,y,n in found:
                assert lasta<=x and lastb<=y and x+n<=ae and y+n<=be and a[x:x+n]==b[y:y+n]
                lasta=x+n;lastb=y+n;anchors+=1
                print(f"M472_INTERNAL {pairtag} startA={x} endA={x+n} startB={y} endB={y+n} bits={n} delta={y-x} phase={(y-x)%8} anchorRelativeA={x-len(a)} anchorRelativeB={y-len(b)}")
                for label,xx,yy in (("internalStart",x,y),("internalEnd",x+n,y+n)):
                    print(f"M472_BOUNDARY {pairtag} kind={label} posA={xx} posB={yy} contextA={context(a,xx)} contextB={context(b,yy)}")
                    for frame,stream,pos in ((i,a,xx),(j,b,yy)):
                        if pos>=8 and pos+8<=len(stream):
                            recurrent[name,marker,label,stream[pos-8:pos+8]].add((frame,pos))
            print(f"M472_PAIR_SUMMARY {pairtag} anchors={len(found)} anchorBits={sum(n for _,_,n in found)}")
    for (name,marker,label,sig),occ in sorted(recurrent.items()):
        if len({i for i,p in occ})>=2:
            print(f"M472_RECURRENT resource={name} marker=0x{marker:08X} kind={label} signature16={sig} uniqueLocations={len(occ)} locations={','.join(f'{i}:{p}' for i,p in sorted(occ))}")
    controls=defaultdict(list)
    for ka,kb in combinations(sorted(groups),2):
        key=("within" if ka[0]==kb[0] else "cross","same" if ka[1]==kb[1] else "different")
        for _,a in groups[ka]:
            for _,b in groups[kb]:
                controls[key].append((prefix(a,b),suffix(a,b)))
    for (scope,marker),v in sorted(controls.items()):
        print(f"M472_CONTROL scope={scope} marker={marker} pairs={len(v)} prefixMax={max(x[0] for x in v)} suffixMax={max(x[1] for x in v)}")
    total=sum(map(len,groups.values()));cp=sum(map(len,controls.values()))
    assert pairs+cp==total*(total-1)//2
    print(f"M472_SUMMARY resources={len(NAMES)} frames={total} withinPairs={pairs} controlPairs={cp} internalAnchors={anchors} partitionChecks=PASS selftest=PASS readOnly=1 codecConfirmed=0")
    print("M472_NOTE finalSetBitIsCoordinateAnchorOnly=1 trailingZerosExcludedNotDeclaredPadding=1 minimumInternalBits=32 greedyNoncrossingAnchors=1 notExhaustive=1 controlsPrefixSuffixOnly=1 recurringContextNotCommandProof=1")
    return 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except (OSError,ValueError,KeyError,zipfile.BadZipFile) as e:
        print(f"M472_ERROR {e}")
        raise SystemExit(2)
