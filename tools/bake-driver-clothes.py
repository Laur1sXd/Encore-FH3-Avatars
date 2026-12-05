"""Bake FH3's cloth UV layers and material colours into a single avatar texture.
UV/pattern bindings come from cloth2CarLightScenario.pc.pso reflection/disassembly.
"""
from avatar_codec import *
import sys
import numpy as np
from PIL import Image
D=json.loads((ROOT/'md1-extract.json').read_text());OUT=ROOT/'baked-materials';OUT.mkdir(exist_ok=True)
def load(prefix):
 path=next((ROOT/'textures').glob(prefix+'*.png'));return Image.open(path).convert('RGBA')
def uv(m,channel):
 vals=m['UvChannels'][str(channel)];t=m['SourceMesh']['TexCoordTransforms'][channel]
 return np.array([[v['X']*t['Y']+t['X'],(1-v['Y'])*t['W']+t['Z']] for v in vals],dtype=np.float64)
def sample(image,coords):
 image=np.asarray(image,dtype=np.float32)/255;h,w,_=image.shape
 x=coords[...,0]*w-.5;y=coords[...,1]*h-.5;xx=np.floor(x).astype(np.int32);yy=np.floor(y).astype(np.int32);fx=(x-xx)[...,None];fy=(y-yy)[...,None]
 return (image[yy%h,xx%w]*(1-fx)+image[yy%h,(xx+1)%w]*fx)*(1-fy)+(image[(yy+1)%h,xx%w]*(1-fx)+image[(yy+1)%h,(xx+1)%w]*fx)*fy
def srgb(v):return np.where(v<=.0031308,12.92*v,1.055*np.maximum(v,0)**(1/2.4)-.055)
for material,pattern in [('Checkedshirt','graphicpatterns_diffuseg_'),('ClothSleeves','graphicpatterns_diffusei_'),('trousers',None)]:
 m=next(x for x in D['meshes'] if x['MaterialName']==material);size=1024 if pattern else 512
 ao=load('male_driver_01_shirt_ao_' if pattern else 'male_driver_01_trousers_ao_');parameters=next(b['parameters'] for b in D['blobs'] if b['type']=='MaterialBlob' and b['name']==material)
 params={p['NameHash']:p['Value'] for p in parameters}
 base=params.get(0x7009e3cc,dict(X=1,Y=1,Z=1));base=srgb(np.array([base[a] for a in 'XYZ']))
 tiling=params.get(0x3a3b65a2,dict(X=1,Y=1));tile=np.array([tiling['X'],tiling['Y']]);pyramid=[]
 if pattern:
  im=load(pattern)
  while True:
   pyramid.append(im)
   if min(im.size)<=1:break
   im=im.resize((max(1,im.width//2),max(1,im.height//2)),Image.Resampling.BOX)
 output=np.zeros((size,size,4),dtype=np.float32);output[:,:,:3]=base;output[:,:,3]=1;covered=np.zeros((size,size),dtype=bool)
 u0=uv(m,0);u1=uv(m,1)*tile if pattern else None;ix=m['Indices'];painted=0
 for at in range(0,len(ix),3):
  ids=ix[at:at+3];p=u0[ids]*size;e1=p[1]-p[0];e2=p[2]-p[0];area=e1[0]*e2[1]-e1[1]*e2[0]
  if abs(area)<1e-9:continue
  lo=np.maximum(np.floor(p.min(axis=0)).astype(int),0);hi=np.minimum(np.ceil(p.max(axis=0)).astype(int),size-1)
  if np.any(hi<lo):continue
  yy,xx=np.mgrid[lo[1]:hi[1]+1,lo[0]:hi[0]+1];x=xx+.5;y=yy+.5
  a=((p[1,0]-x)*(p[2,1]-y)-(p[2,0]-x)*(p[1,1]-y))/area
  b=((p[2,0]-x)*(p[0,1]-y)-(p[0,0]-x)*(p[2,1]-y))/area;c=1-a-b
  inside=(a>=-1e-6)&(b>=-1e-6)&(c>=-1e-6)
  if not inside.any():continue
  coords=np.stack(((x/size)[inside],(y/size)[inside]),axis=-1);ambient=sample(ao,coords)[:,0:1]
  color=np.broadcast_to(base,(len(coords),3)).copy()
  if pattern:
   puv=u1[ids];patternuv=a[inside,None]*puv[0]+b[inside,None]*puv[1]+c[inside,None]*puv[2]
   jac=np.column_stack((p[1]-p[0],p[2]-p[0]));grad=np.column_stack((puv[1]-puv[0],puv[2]-puv[0]))@np.linalg.inv(jac)
   density=max(np.linalg.norm(grad[:,0]*pyramid[0].size),np.linalg.norm(grad[:,1]*pyramid[0].size));lod=max(0,min(len(pyramid)-1,round(math.log2(max(1,density)))))
   color*=sample(pyramid[lod],patternuv)[:,:3]
  color*=.35+.65*ambient
  output[yy[inside],xx[inside],:3]=color;covered[yy[inside],xx[inside]]=True;painted+=int(inside.sum())
 # Fill narrow UV seams without changing the mapped texture interiors.
 for _ in range(4):
  neighbours=np.zeros_like(output);counts=np.zeros((size,size),dtype=np.float32)
  for dy,dx in [(0,1),(0,-1),(1,0),(-1,0)]:
   mask=np.roll(covered,(dy,dx),(0,1));neighbours+=np.roll(output,(dy,dx),(0,1))*mask[:,:,None];counts+=mask
  fill=(~covered)&(counts>0);output[fill]=neighbours[fill]/counts[fill,None];covered|=fill
 result=Image.fromarray(np.uint8(np.clip(output,0,1)*255+.5),'RGBA');result.save(OUT/(material+'.png'))
 print(material,'pattern tiling',tile.tolist(),'source colour',base.tolist(),'covered texels',int(covered.sum()),'size',size)
