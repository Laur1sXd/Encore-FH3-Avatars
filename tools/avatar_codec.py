"""Local Xbox avatar container inspection and conversion helpers.
Format references: avatar-aura (MIT), open-avatar-lib docs, Xenia.
"""
from pathlib import Path
import struct, subprocess, json, math
import os
ROOT = Path(os.environ.get('ENCORE_BUILD_WORK', Path(__file__).resolve().parents[1] / 'build' / 'work'))
PROBE = Path(os.environ.get('ENCORE_MODEL_PROBE', ROOT / 'probe' / 'ModelProbe.dll'))
PACK = Path(os.environ.get('ENCORE_STOCK_PACK', ROOT / 'stock-pack'))
GAME = Path(os.environ.get('ENCORE_FH3_ROOT', ROOT / 'fh3'))
def align(n,a=8):return (n+a-1)&~(a-1)
def records(toc):
 n=struct.unpack_from('>I',toc,0x1c)[0]
 for i in range(n):
  at=0x30+i*0x10c; off,size=struct.unpack_from('>II',toc,at+0x104)
  nameoff=struct.unpack_from('>I',toc,at+0xc0)[0]
  e=nameoff
  while e+2<=len(toc) and toc[e:e+2]!=b'\0\0':e+=2
  yield dict(index=i,at=at,offset=off,size=size,name=toc[nameoff:e].decode('utf-16-be',errors='replace'),category=struct.unpack_from('>I',toc,at)[0])
def blocks(b):
 if b[:4]==b'YTGR':b=b[0x140:]
 assert b[:4]==b'STRB'
 a=b[26] if b[4] else 1; ids,sz=b[22:24];endian='little' if b[5] else 'big'
 p=align(30 if b[4] else 26,a);head=align(ids+sz*2,a);out=[]
 while p+head<=len(b):
  i=int.from_bytes(b[p:p+ids],endian);n=int.from_bytes(b[p+ids:p+ids+sz],endian);entry=int.from_bytes(b[p+ids+sz:p+ids+sz*2],endian)
  p+=head;assert p+n*entry<=len(b)
  out.append((i,b[p:p+n*entry]));p+=align(n,a)
 return out
def expand(data,name='asset'):
 src=ROOT/(name+'.lzx');dst=ROOT/(name+'.expanded');src.write_bytes(data)
 r=subprocess.run(['dotnet',str(PROBE),str(src),str(dst)],capture_output=True,text=True)
 if r.returncode:raise RuntimeError(r.stdout+r.stderr)
 return dst.read_bytes()
def compress(data):
 out=bytearray()
 for off in range(0,len(data),16384):
  raw=data[off:off+16384];n=len(raw)
  # LZX uses MSB-first fields in little-endian 16-bit words.
  word=((3<<24)|n)<<4
  stream=struct.pack('<HHIII',word>>16,word&65535,1,1,1)+raw
  out+=struct.pack('<III',len(stream),off,n)+stream
 return bytes(out)
class Bits:
 def __init__(self,data=b''):self.data=bytearray(data);self.pos=0
 def get(self,n):
  p=self.pos;start=p//8;shift=p%8;size=(shift+n+7)//8;self.pos+=n
  assert self.pos<=len(self.data)*8,(self.pos,len(self.data)*8)
  return (int.from_bytes(self.data[start:start+size],'little')>>shift)&((1<<n)-1)
 def signed(self,n):
  v=self.get(n);return v-(1<<n) if n and v>>(n-1) else v
 def f(self):return struct.unpack('<f',struct.pack('<I',self.get(32)))[0]
 def put(self,v,n=32):
  p=self.pos;size=(p+n+7)//8
  if size>len(self.data):self.data.extend(b'\0'*(size-len(self.data)))
  start=p//8;shift=p%8;nb=(shift+n+7)//8
  num=int.from_bytes(self.data[start:start+nb],'little')|((int(v)&((1<<n)-1))<<shift)
  self.data[start:start+nb]=num.to_bytes(nb,'little');self.pos+=n
 def pf(self,v):self.put(struct.unpack('<I',struct.pack('<f',v))[0])
 def pad(self):self.pos=align(self.pos,8)
 def take(self,n):assert self.pos%8==0;p=self.pos//8;self.pos+=n*8;return bytes(self.data[p:p+n])
 def raw(self,b):
  assert self.pos%8==0
  for v in b:self.put(v,8)
def vector(s):
 r,x,y,z=s.f(),s.f(),s.f(),s.f();width=[s.get(6) for _ in range(3)]
 return (r,x,y,z,width)
def vget(s,v):
 r,bx,by,bz,w=v;x,y,z=[s.get(a) for a in w];dx,dy,dz=r*2,r*2/3*math.sqrt(6),r*math.sqrt(3)
 return [bx+dx*x+(dx/2 if y%2!=z%2 else 0),by+dy*y,bz+dz*z+(dz/3 if y%2 else 0)]
def val(s,n=32):return (s.get(n),s.get(n))
def readmodel(data):
 s=Bits(data);hdr=[s.get(32) for _ in range(12)]; batches=[]
 for _ in range(hdr[5]):
  shader=s.get(32);pc=s.get(5);h=[s.get(32) for _ in range(7)];s.pad();params=[]
  for _ in range(pc):
   typ,usage=s.get(32),s.get(32);vals=[s.get(32) for _ in range(4)];params.append([typ,usage,vals]);s.pad()
  n=s.get(32);assert n==h[1];v=vector(s);ser=[val(s) for _ in range(4)];verts=[]
  for i in range(n):
   p=vget(s,v);vals=[(base+s.get(width))&0xffffffff for base,width in ser];uv=[[s.get(16),s.get(16)] for _ in range(h[2])];verts.append([p,vals,uv])
  s.pad();ni=s.get(32);assert ni==h[0]*3;base,width=val(s,16);indices=[base+s.get(width) for _ in range(ni)];s.pad()
  batches.append(dict(shader=shader,header=h,params=params,vertices=verts,indices=indices))
 textures=[]
 for _ in range(hdr[6]):
  gpu=[s.get(32) for _ in range(2)];h=[s.get(32) for _ in range(6)];empty,tiled=s.get(1),s.get(1);stride,rows=s.get(32),s.get(32);s.pad();raw=s.take(0 if empty else stride*rows*h[5]);s.pad()
  textures.append(dict(gpu=gpu,header=h,empty=empty,tiled=tiled,stride=stride,rows=rows,bytes=len(raw)))
 pairs=[]
 while True:
  n=s.get(32);assert n<=400;base,width=val(s);vs=[base+s.get(width) for _ in range(n)];s.pad();pairs.append(vs)
  if n&1:break
 assert s.pos==len(data)*8,(s.pos,len(data)*8)
 return dict(header=hdr,batches=batches,textures=textures,pairs=pairs)
def vwriter(points,r=0.000007071068):
 # Quantized lattice deltas are unsigned, based at a minimum point.
 dx,dy,dz=r*2,r*2/3*math.sqrt(6),r*math.sqrt(3)
 base=[min(p[i] for p in points)-r*2 for i in range(3)]
 lattice=[]
 for px,py,pz in points:
  y=round((py-base[1])/dy);z=round((pz-base[2]-(dz/3 if y%2 else 0))/dz);x=round((px-base[0]-(dx/2 if y%2!=z%2 else 0))/dx)
  lattice.append((x,y,z))
 widths=[max(v[i] for v in lattice).bit_length() for i in range(3)]
 assert all(min(v[i] for v in lattice)>=0 for i in range(3))
 def header(s):
  for f in [r,*base]:s.pf(f)
  for w in widths:s.put(w,6)
 return header,lattice,widths
def strb(items):
 h=bytearray(32);h[:4]=b'STRB';h[4:6]=bytes([1,1]);h[22:24]=bytes([4,4]);h[26]=8
 for i,b in items:
  h+=struct.pack('<III',i,len(b),1)+b'\0'*4;h+=b;h+=b'\0'*(align(len(b))-len(b))
 return bytes(h)
def writemodel(batches,textures):
 assert len(batches)<=16 and len(textures)<=18
 texsize=sum(align(len(raw),4096) for w,h,raw in textures);vsize=sum(len(b['verts'])*(36 if 'rig_marker' in b else 32) for b in batches);isize=sum(len(b['indices'])*2 for b in batches)
 s=Bits();header=[4096,texsize+vsize+isize,texsize,vsize,isize,len(batches),len(textures),texsize,texsize+vsize,256,0,0]
 for x in header:s.put(x)
 voff,ioff=texsize,texsize+vsize
 for b in batches:
  vs=b['verts'];ix=b['indices'];assert len(vs)<=8192 and len(ix)//3<=8192
  uv_count=2 if 'rig_marker' in b else 1;stride=28+4*uv_count
  params=[(3,u,[0,0,0,0x3f800000]) for u in [22,23,24,27]]+[(1,1,[b['texture'],3,0,0])]
  s.put(b.get('shader',0));s.put(len(params),5)
  for x in [len(ix)//3,len(vs),uv_count,stride,2,voff,ioff]:s.put(x)
  voff+=len(vs)*stride;ioff+=len(ix)*2;s.pad()
  for typ,usage,value in params:
   for x in [typ,usage,*value]:s.put(x)
   s.pad()
  s.put(len(vs));vh,quant,widths=vwriter([v[0] for v in vs]);vh(s)
  for _ in range(4):s.put(0);s.put(32)
  for v,q in zip(vs,quant):
   for x,w in zip(q,widths):s.put(x,w)
   for x in v[1:5]:s.put(x)
   for x in v[5]+list(b.get('rig_marker',())):s.put(struct.unpack('<H',struct.pack('<e',x))[0],16)
  s.pad();s.put(len(ix));s.put(0,16);s.put(16,16)
  for i in ix:s.put(i,16)
  s.pad()
 off=0
 for w,h,raw in textures:
  size=len(raw)
  for x in [off,align(size,4096),438304852,w,h,align(size,4096),align(size,4096),1]:s.put(x)
  s.put(0,1);s.put(0,1);s.put(max(1,w//4)*16);s.put(max(1,h//4));s.pad();s.raw(raw);s.pad();off+=align(size,4096)
 s.put(1);s.put(0);s.put(0);s.pad()
 return bytes(s.data)
if __name__=='__main__':
 toc=(PACK/'AvatarAssetPack.toc').read_bytes();rs=list(records(toc))
 print(rs[:3])
 for r in rs[:3]:
  bs=blocks(toc[r['offset']:r['offset']+r['size']]); print(r['name'],[(i,len(b)) for i,b in bs])
  model=readmodel(expand(dict(bs)[3],r['name']))
  (ROOT/(r['name']+'-decoded.json')).write_text(json.dumps(model))
  print('model header',model['header'],'batches',[(b['shader'],b['header'],b['params']) for b in model['batches']],'textures',model['textures'],'pairs',[len(p) for p in model['pairs']])
