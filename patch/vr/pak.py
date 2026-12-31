"""读虚幻 4 的 .pak（版本 3，zlib，没加密）"""
import struct,zlib,sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from env import GAME
P=GAME/"ArkhamVR/Content/Paks/ArkhamVR-WindowsNoEditor.pak"
f=open(P,"rb")
def foot():
    f.seek(0,2); n=f.tell(); f.seek(n-300); b=f.read()
    i=b.rfind(struct.pack("<I",0x5A6F12E1)); v,=struct.unpack_from("<I",b,i+4); o,s=struct.unpack_from("<QQ",b,i+8); return n,v,o,s,b[i-1],len(b)-i
def fstr(b,q):
    n,=struct.unpack_from("<i",b,q); q+=4
    if n>=0: return b[q:q+n-1].decode("latin1") if n else "",q+n
    return b[q:q-2*n-2].decode("utf-16le"),q-2*n
def entry(b,q,v):
    o,cs,us,cm=struct.unpack_from("<QQQI",b,q); q+=28
    if v<=1: q+=8
    q+=20; bl=[]
    if v>=3:
        if cm: n,=struct.unpack_from("<I",b,q); q+=4; bl=[struct.unpack_from("<QQ",b,q+16*k) for k in range(n)]; q+=16*n
        enc=b[q]; bs,=struct.unpack_from("<I",b,q+1); q+=5
    else: enc=0
    return (o,cs,us,cm,bl,enc),q
def index():
    n,v,o,s,e,_=foot(); f.seek(o); b=f.read(s); m,q=fstr(b,0); c,=struct.unpack_from("<I",b,q); q+=4; R={}
    for _ in range(c): nm,q=fstr(b,q); R[nm],q=entry(b,q,v)
    return v,m,R
def read(R,nm,v):
    o,cs,us,cm,bl,enc=R[nm]; assert not enc,"加密"; f.seek(o); h=f.read(200000 if len(bl)>1000 else 65536); _,q=entry(h,0,v)
    if not cm: f.seek(o+q); return f.read(us)
    r=b""
    for a,z in bl: f.seek((o if v>=5 else 0)+a); r+=zlib.decompress(f.read(z-a))
    assert len(r)==us; return r
