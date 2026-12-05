"""Bake cloth base colour, pattern, logo and AO for additional FH3 drivers."""
from avatar_codec import *
import sys
import numpy as np
from PIL import Image
driver=sys.argv[1];D=json.loads((ROOT/(driver+'-extract.json')).read_text());out=ROOT/'baked-materials'/driver;out.mkdir(parents=True,exist_ok=True)
def uv(m,ch):
 vals=m['UvChannels'][str(ch)];t=m['SourceMesh']['TexCoordTransforms'][ch]
 return np.array([[v['X']*t['Y']+t['X'],(1-v['Y'])*t['W']+t['Z']] for v in vals])
def srgb(a):
 a=np.array(a);return np.where(a<=.0031308,12.92*a,1.055*np.maximum(a,0)**(1/2.4)-.055)
cache={}
def sample(im,uv,clamp=False):
 if id(im) not in cache:cache[id(im)]=(im,np.asarray(im,dtype=np.float32)/255)
 a=cache[id(im)][1];h,w,_=a.shape;coords=np.clip(uv,0,1-1e-8) if clamp else uv%1
 x=np.minimum((coords[:,0]*w).astype(int),w-1);y=np.minimum((coords[:,1]*h).astype(int),h-1);return a[y,x]
def image(value):
 name=value['Path'].split('\\')[-1];return Image.open(ROOT/'textures'/Path(name).with_suffix('.png')).convert('RGBA')
materials={b['name']:{p['NameHash']:p['Value'] for p in (b.get('parameters') or [])} for b in D['blobs'] if b['type']=='MaterialBlob'}
groups=[[name] for name,p in materials.items() if name in {m['MaterialName'] for m in D['meshes']} and (0xb02f5705 in p or 0x7009e3cc in p)]
for group in groups:
 size=1024 if len(group)>1 else 512;canvas=np.ones((size,size,4),dtype=np.float32);mask=np.zeros((size,size),bool)
 for material in group:
  m=next(m for m in D['meshes'] if m['MaterialName']==material);params={p['NameHash']:p['Value'] for b in D['blobs'] if b['type']=='MaterialBlob' and b['name']==material for p in (b['parameters'] or [])}
  color=params.get(0x7009e3cc,dict(X=1,Y=1,Z=1));base=srgb([color[a] for a in 'XYZ']);ao=image(params[0xfea383b]) if 0xfea383b in params and 'flatblack' not in params[0xfea383b]['Path'] else Image.new('RGBA',(4,4),'white');pattern=image(params[0xb02f5705]) if 0xb02f5705 in params else None
  baseimage=image(params[0x226c98e9]) if 0x226c98e9 in params and not any(s in params[0x226c98e9]['Path'] for s in ['greyscale_grey128','flatblack']) else None
  logo=image(params[0x7647d0d3]) if 0x7647d0d3 in params and 'flatblack' not in params[0x7647d0d3]['Path'] else None
  meshes=[x for x in D['meshes'] if x['MaterialName']==material]
  u0=np.concatenate([uv(x,0) for x in meshes]);u1=np.concatenate([uv(x,1) for x in meshes]) if pattern else None;u2=np.concatenate([uv(x,2) for x in meshes]) if logo else None;tile=params.get(0x3a3b65a2,dict(X=1,Y=1));tile=np.array([tile['X'],tile['Y']]);pan=params.get(0x8922d2be,dict(X=0,Y=0));pan=np.array([pan['X'],pan['Y']]);scale=params.get(0xf9183a99,1);tint=params.get(0x77412853,dict(X=1,Y=1,Z=1));tint=srgb([tint[a] for a in 'XYZ'])
  ix=[];offset=0
  for x in meshes:ix.extend(i+offset for i in x['Indices']);offset+=len(x['UvChannels']['0'])
  for at in range(0,len(ix),3):
   ids=ix[at:at+3];p=u0[ids]*size;d1=p[1]-p[0];d2=p[2]-p[0];area=d1[0]*d2[1]-d1[1]*d2[0]
   if abs(area)<1e-9:continue
   lo=np.maximum(np.floor(p.min(0)).astype(int),0);hi=np.minimum(np.ceil(p.max(0)).astype(int),size-1)
   if np.any(hi<lo):continue
   yy,xx=np.mgrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1];x=xx+.5;y=yy+.5;a=((p[1,0]-x)*(p[2,1]-y)-(p[2,0]-x)*(p[1,1]-y))/area;b=((p[2,0]-x)*(p[0,1]-y)-(p[0,0]-x)*(p[2,1]-y))/area;c=1-a-b;inside=(a>=0)&(b>=0)&(c>=0)
   if not inside.any():continue
   a,b,c=a[inside,None],b[inside,None],c[inside,None];coords=np.column_stack(((x/size)[inside],(y/size)[inside]));rgb=np.broadcast_to(base,(len(coords),3)).copy()
   if baseimage:rgb*=sample(baseimage,coords)[:,:3]
   if pattern:rgb*=sample(pattern,(a*u1[ids[0]]+b*u1[ids[1]]+c*u1[ids[2]])*tile)[:,:3]
   if logo:
    lu=(a*u2[ids[0]]+b*u2[ids[1]]+c*u2[ids[2]])*scale+pan;l=sample(logo,lu,True);alpha=l[:,3:4]*np.all((lu>=0)&(lu<=1),axis=1)[:,None];rgb=rgb*(1-alpha)+l[:,:3]*tint*alpha
   rgb*=.35+.65*sample(ao,coords)[:,0:1];ys,xs=yy[inside],xx[inside];canvas[ys,xs,:3]=rgb;mask[ys,xs]=True
 for _ in range(3):
  sums=np.zeros_like(canvas);counts=np.zeros((size,size))
  for dy,dx in [(0,1),(0,-1),(1,0),(-1,0)]:
   near=np.roll(mask,(dy,dx),(0,1));sums+=np.roll(canvas,(dy,dx),(0,1))*near[:,:,None];counts+=near
  fill=(~mask)&(counts>0);canvas[fill]=sums[fill]/counts[fill,None];mask|=fill
 im=Image.fromarray(np.uint8(np.clip(canvas,0,1)*255+.5))
 for material in group:im.save(out/(material+'.png'))
 print(driver,group,'baked',flush=True)
