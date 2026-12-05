"""Experimental MD1 -> Encore Xbox avatar asset pack converter. Local assets only."""
from avatar_codec import *
import sys,base64,shutil,io,hashlib
from PIL import Image,ImageChops
DRIVER=sys.argv[1] if len(sys.argv)>1 else 'md1'
D=json.loads((ROOT/(DRIVER+'-extract.json')).read_text());OUT=ROOT/'encore-driver-addons'
ASSETS_ONLY='--assets-only' in sys.argv
EXACT_SHAPE='--exact-shape' in sys.argv
RETARGETED='--retargeted' in sys.argv
DRIVER_OUT=ROOT/('drivers-retargeted' if RETARGETED else 'drivers-exact' if EXACT_SHAPE else 'drivers')/DRIVER;DRIVER_OUT.mkdir(parents=True,exist_ok=True)
OUT.mkdir(exist_ok=True)
for path in ([] if ASSETS_ONLY else PACK.iterdir()):
 if path.is_file():shutil.copy2(path,OUT/path.name)
 elif path.is_dir():shutil.copytree(path,OUT/path.name,dirs_exist_ok=True)
XYZ='XYZ'
def xyz(d):return [d[a] for a in XYZ]
def add(a,b):return [x+y for x,y in zip(a,b)]
def sub(a,b):return [x-y for x,y in zip(a,b)]
def scale(a,s):return [x*s for x in a]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def length(a):return math.sqrt(dot(a,a))
def unit(a):return scale(a,1/max(length(a),1e-12))
def rotation(a,b):
 a,b=unit(a),unit(b);v=cross(a,b);c=dot(a,b)
 def rot(p):return add(add(p,cross(v,p)),scale(cross(v,cross(v,p)),1/(1+c)))
 return rot
def mul(a,b):return [[sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
bones=next(b['data']['Bones'] for b in D['blobs'] if b['type']=='SkeletonBlob');world=[]
for b in bones:
 m=[[b['Matrix'][f'M{i}{j}'] for j in range(1,5)] for i in range(1,5)]
 world.append(mul(m,world[b['ParentId']]) if b['ParentId']>=0 else m)
points=[[w[3][0],w[3][1],-w[3][2]] for w in world];byname={b['Name']:i for i,b in enumerate(bones)}
# The game's arms start in an A pose. Straighten each limb for Xbox avatar animations.
arm={};targetpoints={}
for side in ['Left','Right']:
 shoulder,elbow,wrist=[byname[side+n] for n in ['ArmRollA','ForeArmPoint','Hand']]
 direction=[1 if side=='Left' else -1,0,0];sp,ep,wp=[points[i] for i in [shoulder,elbow,wrist]]
 upper=rotation(sub(ep,sp),direction);lower=rotation(sub(wp,ep),direction)
 te=add(sp,scale(direction,length(sub(ep,sp))));tw=add(te,scale(direction,length(sub(wp,ep))))
 for i,bone in enumerate(bones):
  if not bone['Name'].startswith(side) or not any(k in bone['Name'][len(side):] for k in ['Arm','Hand','Cup','Pinky','Ring','Index','Middle','Thumb']):continue
  useupper=i<elbow
  pivot,to,rot=(sp,sp,upper) if useupper else (ep,te,lower)
  arm[i]=(pivot,to,rot);targetpoints[i]=add(to,rot(sub(points[i],pivot)))
def point(i):return targetpoints.get(i,points[i])
# Xbox's fixed joint order and hierarchy, retained so its stock animations remain usable.
s=Bits((PACK/'tables/skeleton.bin').read_bytes());count=s.get(32);ps,qs=vector(s),vector(s);parents=[];stock=[]
for i in range(count):parents.append(s.get(8));stock.append(vget(s,ps));vget(s,qs)
named={0:'Hips',1:'Spine',2:'LeftUpLeg',3:'RightUpLeg',5:'Spine2',6:'LeftLeg',8:'RightLeg',10:'Spine1',11:'LeftFoot',12:'LeftShoulder',14:'Neck',15:'RightFoot',16:'RightShoulder',19:'Head',20:'LeftArmRollA',21:'LeftToeBase',22:'RightArmRollA',23:'RightToeBase',24:'Neck1',25:'LeftForeArmPoint',28:'RightForeArmPoint',33:'LeftHand',36:'RightHand'}
for side,start in [('Left',37),('Right',44)]:
 for finger,j in [('Index',0),('Middle',1),('Ring',2),('Pinky',3),('Thumb',6)]:
  for num,off in [(1,0),(2,14 if side=='Left' else 12),(3,24 if side=='Left' else 22)]:
   # Second/third phalanges occupy ten-entry ranges, thumb last.
   idx=start+j if num==1 else (51 if side=='Left' else 56)+(4 if finger=='Thumb' else j)+(10 if num==3 else 0)
   named[idx]=f'{side}{finger}{num}'
target=[None]*71
for i,name in named.items():target[i]=point(byname[name])
helpers={4:(0,0,0),7:(2,6,.5),9:(3,8,.5),13:(6,11,.5),17:(8,15,.5),18:(5,14,.4),26:(20,25,.5),27:(20,25,.75),29:(22,28,.5),30:(22,28,.75),31:(25,33,.75),32:(25,33,.5),34:(28,36,.75),35:(28,36,.5),41:(33,33,0),42:(33,33,0),48:(36,36,0),49:(36,36,0)}
for i,(a,b,t) in helpers.items():target[i]=add(scale(target[a],1-t),scale(target[b],t))
assert all(p is not None for p in target)
avmap={name:i for i,name in named.items()}
avmap.update({'<root>':0,'LeftUpLegHelper':2,'RightUpLegHelper':3,'LeftPec':18,'RightPec':18,'LeftCup':33,'RightCup':36,'LeftShoulderHelper':12,'RightShoulderHelper':16,'boneSteeringWheelSpindle':0})
avmap.update({'RightToeBaseCounter':23,'LeftToeBaseCounter':21})
for side,offset in [('Left',0),('Right',3)]:
 for suffix in ['B','B1','B2']:avmap[side+'ArmRoll'+suffix]=27+offset
 for num in range(1,5):avmap[side+'ForeArmRoll'+str(num)]=(32 if num<3 else 31)+(0 if side=='Left' else 3)
 if RETARGETED:
  elbow,wrist=(25,33) if side=='Left' else (28,36)
  for suffix,index in [('ArmRollB',27+offset),('ArmRollB1',26+offset),('ArmRollB2',26+offset),('ForeArmRoll1',elbow),('ForeArmRoll2',32+offset),('ForeArmRoll3',31+offset),('ForeArmRoll4',wrist)]:
   avmap[side+suffix]=index
  for index,suffix in [(27+offset,'ArmRollB'),(26+offset,'ArmRollB1'),(32+offset,'ForeArmRoll2'),(31+offset,'ForeArmRoll3')]:
   target[index]=point(byname[side+suffix])
  avmap[side+'UpLegHelper']=7 if side=='Left' else 9
  target[7 if side=='Left' else 9]=point(byname[side+'UpLegHelper'])
assert all(b['Name'] in avmap for b in bones)
AVATAR_SCALE=.75
GROUND_SHIFT=0.
if RETARGETED:
 # Match the stock Encore body and head's combined height, using one scale for the entire driver.
 ys=[mesh['RawPositions'][i]['Y']*mesh['SourceMesh']['PositionScale']['Y']+mesh['SourceMesh']['PositionTranslate']['Y']
     for mesh in D['meshes'] if mesh['MaterialName']!='HaircapFlip' for i in set(mesh['Indices'])]
 AVATAR_SCALE=(1.49701857-.005)/(max(ys)-min(ys));GROUND_SHIFT=.005-AVATAR_SCALE*min(ys)
 rig=[[p[0]*AVATAR_SCALE,p[1]*AVATAR_SCALE+GROUND_SHIFT,p[2]*AVATAR_SCALE] for p in target]
 (DRIVER_OUT/'rig.json').write_text(json.dumps({'stock':stock,'parents':parents,'target':rig,'scale':AVATAR_SCALE,'ground':GROUND_SHIFT}))
def scaled_position(p):return [p[0]*AVATAR_SCALE,p[1]*AVATAR_SCALE+GROUND_SHIFT,p[2]*AVATAR_SCALE]
skin={b['identifier']:(base64.b64decode(b['raw']),b['data']['Header']['Stride']) for b in D['blobs'] if b['type']=='SkinBufferBlob'}
def texture(pattern):
 paths=list((ROOT/'textures').glob(pattern+'*.png'));assert paths,pattern
 return Image.open(paths[0]).convert('RGBA')
def tex_for(material):
 if DRIVER!='md1':
  baked=ROOT/'baked-materials'/DRIVER/(material+'.png')
  if baked.is_file():return Image.open(baked).convert('RGBA')
  params=next(b['parameters'] for b in D['blobs'] if b['type']=='MaterialBlob' and b['name']==material)
  paths=[p['Value']['Path'] for p in params if isinstance(p['Value'],dict) and 'Path' in p['Value']]
  candidates=[p for p in paths if any(k in Path(p).name.lower() for k in ['diff','diffuse']) and not any(k in p.lower() for k in ['flatblack','skincurvature','detail_','shared_'])]
  if material.lower()=='eyeao':return Image.open(ROOT/'textures'/Path(next(p for p in paths if 'diffao' in p).split('\\')[-1]).with_suffix('.png')).convert('RGBA')
  if candidates:
   filename=candidates[0].split('\\')[-1];return Image.open(ROOT/'textures'/Path(filename).with_suffix('.png')).convert('RGBA')
  color=next((p['Value'] for p in params if p['NameHash'] in [0x7009e3cc,0x2bd2b0cc,0xb5a8d175]),dict(X=.1,Y=.1,Z=.1))
  rgb=[round((12.92*color[a] if color[a]<=.0031308 else 1.055*color[a]**(1/2.4)-.055)*255) for a in 'XYZ']
  return Image.new('RGBA',(4,4),tuple(rgb)+((48 if material=='lenses' else 255),))
 baked=ROOT/'baked-materials'/(material+'.png')
 if baked.is_file():return Image.open(baked).convert('RGBA')
 names={'body':'male_driver_01_body_diff_','face':'male_driver_01_head_diff_','haircap':'male_driver_01_haircap_diff_','HaircapFlip':'male_driver_01_haircap_diff_','hairplanes':'male_driver_01_hairplanes_diff_','eyes':'eyes_var01_diffuseb_','eyeao':'eye_diffao_','shoes':'male_driver_01_shoes_diff_','nails':'male_nails_diff_','laces':'things_laces_flat_diffusea_','Checkedshirt':'graphicpatterns_diffuseg_','ClothSleeves':'graphicpatterns_diffusei_'}
 if material=='trousers':
  ao=texture('male_driver_01_trousers_ao_').convert('L');im=Image.new('RGBA',ao.size,(200,171,139,255));rgb=Image.merge('RGBA',(ao,ao,ao,Image.new('L',ao.size,255)));return ImageChops.multiply(im,rgb)
 if material in ['Buttons','earphones']:return Image.new('RGBA',(4,4),(139,132,119,255) if material=='Buttons' else (178,178,178,255))
 return texture(names[material])
def shader_for(name):
 n=name.lower()
 return 3 if n in ['lenses','watchglass','ringgem'] else 1 if n.startswith(('hairplane','hairsheet')) or n in ['eyeao','frays','jeanfray'] else 0

def atlas_batches(batches,names):
 # Atlas only when required by Xbox's sixteen-batch limit. Preserve every triangle.
 atlases=[];mapping={}
 for shader in sorted({b['shader'] for b in batches}):
  ids=sorted({b['texture'] for b in batches if b['shader']==shader},key=lambda i:-Image.open(DRIVER_OUT/'textures'/(names[i]+'.png')).height)
  current=None
  for idx in ids:
   im=Image.open(DRIVER_OUT/'textures'/(names[idx]+'.png')).convert('RGBA');cell=1024 if max(im.size)>512 else 512 if max(im.size)>128 else 128
   if current is None or current['y']+cell>2048:
    current=dict(image=Image.new('RGBA',(2048,2048),(0,0,0,0)),x=0,y=0,row=0,shader=shader);atlases.append(current)
   if current['x']+cell>2048:current['x']=0;current['y']+=current['row'];current['row']=0
   if current['y']+cell>2048:
    current=dict(image=Image.new('RGBA',(2048,2048),(0,0,0,0)),x=0,y=0,row=0,shader=shader);atlases.append(current)
   x,y=current['x']+4,current['y']+4;size=cell-8;im=im.resize((size,size),Image.Resampling.LANCZOS);current['image'].paste(im,(x,y));
   # Extrude texture borders for bilinear filtering.
   current['image'].paste(im.crop((0,0,1,size)).resize((4,size)),(x-4,y));current['image'].paste(im.crop((size-1,0,size,size)).resize((4,size)),(x+size,y));current['image'].paste(im.crop((0,0,size,1)).resize((size,4)),(x,y-4));current['image'].paste(im.crop((0,size-1,size,size)).resize((size,4)),(x,y+size))
   mapping[shader,idx]=(len(atlases)-1,x,y,size);current['x']+=cell;current['row']=max(current['row'],cell)
 result=[];textures=[];newnames=[]
 for ai,atlas in enumerate(atlases):
  vs=[];ix=[]
  for b in batches:
   loc=mapping[b['shader'],b['texture']]
   if loc[0]!=ai:continue
   _,x,y,size=loc;offset=len(vs)
   for v in b['verts']:
    v=v.copy();u,w=v[5];v[5]=[(x+max(0,min(1,u))*size)/2048,(y+max(0,min(1,w))*size)/2048];vs.append(v)
   ix.extend(i+offset for i in b['indices'])
  for v,i in split(vs,ix):result.append(dict(verts=v,indices=i,texture=ai,shader=atlas['shader']))
  name=f'atlas-{ai}';im=atlas['image'];im.save(DRIVER_OUT/'textures'/(name+'.png'));stream=io.BytesIO();im.save(stream,format='DDS',pixel_format='DXT5');raw=bytearray(stream.getvalue()[128:]);raw[0::2],raw[1::2]=raw[1::2],raw[0::2];textures.append((2048,2048,bytes(raw)));newnames.append(name)
 return result,textures,newnames

def packednormal(n):
 n=unit(n);return (round(n[0]*1023)&2047)|((round(n[1]*1023)&2047)<<11)|((round(n[2]*511)&1023)<<22)
def vertices(m):
 src=m['SourceMesh'];raw,stride=skin[src['SkinningDataBufferIndex']];scalev,trans=xyz(src['PositionScale']),xyz(src['PositionTranslate']);indices=sorted(set(m['Indices']));verts=[]
 for local in indices:
  p=add([m['RawPositions'][local][a]*scalev[k] for k,a in enumerate(XYZ)],trans);n=xyz(m['Normals'][local]);p[2]=-p[2];n[2]=-n[2];k=m['MinVertexIndex']+local+src['IndexedVertexOffset'];assert 0<=k<len(raw)//stride
  if EXACT_SHAPE:
   # One joint moves the entire original mesh together. This keeps the FH3
   # vertices in their source stance and avoids bending them around Xbox pivots.
   channel=0 if '0' in m['UvChannels'] else int(next(iter(m['UvChannels'])))
   uv=m['UvChannels'][str(channel)][local];t=src['TexCoordTransforms'][channel]
   uv=[uv['X']*t['Y']+t['X'],(1-uv['Y'])*t['W']+t['Z']]
   verts.append([scale(p,.75),packednormal(n),255,0,0xffffffff,uv])
   continue
  weights={};rp=[0,0,0];rn=[0,0,0];total=0
  for at in range(k*stride,(k+1)*stride,4):
   weight,bone=struct.unpack_from('<ee',raw,at);bone=round(bone)
   if weight<=0:continue
   assert 0<=bone<len(bones)
   idx=avmap[bones[bone]['Name']];weights[idx]=weights.get(idx,0)+weight;total+=weight
   if bone in arm:
    pivot,to,rot=arm[bone]
    pp=scaled_position(add(to,rot(sub(p,pivot))));nn=rot(n)
   else:pp,nn=scaled_position(p),n
   rp=add(rp,scale(pp,weight));rn=add(rn,scale(nn,weight))
  assert abs(total-1)<.01,(m['Name'],k,total)
  rp=scale(rp,1/total);rn=scale(rn,1/total)
  ws=sorted(weights.items(),key=lambda x:-x[1])[:4];quant=[round(w/total*255) for _,w in ws];quant[0]+=255-sum(quant);ids=[i for i,_ in ws]
  quant+= [0]*(4-len(quant));ids+=[0]*(4-len(ids))
  channel=0
  if str(channel) not in m['UvChannels']:channel=int(next(iter(m['UvChannels'])))
  uv=m['UvChannels'][str(channel)][local];t=src['TexCoordTransforms'][channel];uv=[uv['X']*t['Y']+t['X'],(1-uv['Y'])*t['W']+t['Z']]
  verts.append([rp,packednormal(rn),sum(w<<(8*i) for i,w in enumerate(quant)),sum(j<<(8*i) for i,j in enumerate(ids)),0xffffffff,uv])
 remap={v:i for i,v in enumerate(indices)};ix=[remap[i] for i in m['Indices']]
 for at in range(0,len(ix),3):ix[at+1],ix[at+2]=ix[at+2],ix[at+1]
 return verts,ix
def split(vs,ix):
 batch=[];used={};verts=[]
 for at in range(0,len(ix),3):
  tri=ix[at:at+3]
  if len(batch)//3>=8192 or len(used|dict.fromkeys(tri))>8192:
   yield verts,batch;used={};verts=[];batch=[]
  for i in tri:
   if i not in used:used[i]=len(verts);verts.append(vs[i])
   batch.append(used[i])
 if batch:yield verts,batch
original=(PACK/'AvatarAssetPack.toc').read_bytes();rs=list(records(original));stats=[];newassets=[]
for component,index in [('body',1 if DRIVER.startswith('f') else 0),('head',2)]:
 batches=[];textures=[];texture_names=[]
 for m in D['meshes']:
  ishead=m['MaterialName'] in ['face','eyes','eyeao','haircap','HaircapFlip','hairplanes']
  if component=='head' or m['MaterialName']=='HaircapFlip':continue
  im=tex_for(m['MaterialName']);w,h=im.size
  preview=DRIVER_OUT/'textures';preview.mkdir(exist_ok=True);im.save(preview/(m['MaterialName']+'.png'))
  # Use the same BC3 texture format Encore uses for stock avatar assets.
  stream=io.BytesIO();im.save(stream,format='DDS',pixel_format='DXT5');pixels=bytearray(stream.getvalue()[128:]);pixels[0::2],pixels[1::2]=pixels[1::2],pixels[0::2];tex=len(textures);textures.append((w,h,bytes(pixels)))
  texture_names.append(m['MaterialName'])
  vs,ix=vertices(m)
  for v,i in split(vs,ix):batches.append(dict(verts=v,indices=i,texture=tex,shader=shader_for(m['MaterialName'])))
  stats.append(dict(name=m['Name'],vertices=len(vs),triangles=len(ix)//3))
 # Identical baked atlases can share a texture and one triangle batch.
 unique=[];remap={};seen={};unique_names=[]
 for k,t in enumerate(textures):
  digest=hashlib.sha256(t[2]).digest()
  if digest not in seen:seen[digest]=len(unique);unique.append(t);unique_names.append(texture_names[k])
  remap[k]=seen[digest]
 merged=[]
 for b in batches:
  b['texture']=remap[b['texture']]
  candidate=next((x for x in merged if (x['texture'],x['shader'])==(b['texture'],b['shader']) and len(x['verts'])+len(b['verts'])<=8192 and len(x['indices'])+len(b['indices'])<=8192*3),None)
  if candidate is None:merged.append(b)
  else:
   offset=len(candidate['verts']);candidate['verts'].extend(b['verts']);candidate['indices'].extend(i+offset for i in b['indices'])
 batches,textures=merged,unique
 if len(batches)>16 or len(textures)>18:batches,textures,unique_names=atlas_batches(batches,unique_names)
 if RETARGETED:
  index=(0 if DRIVER.startswith('f') else 7)+int(DRIVER[2:])-1
  for b in batches:b['rig_marker']=(-1234.,float(index))
 if component=='body':(DRIVER_OUT/'texture-names.json').write_text(json.dumps(unique_names))
 model=writemodel(batches,textures);decoded=readmodel(model)
 if EXACT_SHAPE and component=='body':
  error=max(length(sub(actual[0],source[0])) for val,wire in zip(batches,decoded['batches'])
            for source,actual in zip(val['verts'],wire['vertices']))
  assert error < .00002,(DRIVER,error)
  assert all(v[1][1:3]==[255,0] for b in decoded['batches'] for v in b['vertices'])
  (DRIVER_OUT/'shape-check.json').write_text(json.dumps({'max_position_error_m':error,'skinning':'root only','scale':.75}))
 encoded=compress(model);assert expand(encoded,'roundtrip-'+component)==model
 old=original[rs[index]['offset']:rs[index]['offset']+rs[index]['size']];metadata=dict(blocks(old))[8]
 asset=strb([(8,metadata),(3,encoded)]);newassets.append((index,'FH3 Driver '+DRIVER[2:]+' '+component.title(),asset))
 (DRIVER_OUT/(component+'.asset')).write_bytes(asset)
 print(component,'batches',len(batches),'textures',len(textures),'asset bytes',len(asset))
 (DRIVER_OUT/(component+'-converted.json')).write_text(json.dumps(decoded))
if ASSETS_ONLY:
 (DRIVER_OUT/'stats.json').write_text(json.dumps(stats,indent=2));sys.exit(0)
# Extend the TOC record table. Relocate existing absolute pointers, preserving every stock payload.
n=len(rs);delta=len(newassets)*0x10c;insert=0x30+n*0x10c
toc=bytearray(original[:insert]+b'\0'*delta+original[insert:])
struct.pack_into('>I',toc,0x1c,n+len(newassets))
for record in rs:
 for at in [record['at']+0xbc+j*4 for j in range(18)]+[record['at']+0x104]:
  pointer=struct.unpack_from('>I',toc,at)[0]
  if pointer:struct.pack_into('>I',toc,at,pointer+delta)
for j,(source,name,asset) in enumerate(newassets):
 at=insert+j*0x10c;template=rs[source]
 toc[at:at+0x10c]=original[template['at']:template['at']+0x10c]
 toc[at+5]=0 # Exclude addon parts from random stock outfits.
 nameoffset=len(toc);toc+=name.encode('utf-16-be')+b'\0\0'
 for locale in range(18):struct.pack_into('>I',toc,at+0xbc+locale*4,nameoffset)
 offset=len(toc);toc+=asset;struct.pack_into('>II',toc,at+0x104,offset,len(asset))
for record in list(records(toc))[:n]:
 before=rs[record['index']];assert toc[record['offset']:record['offset']+record['size']]==original[before['offset']:before['offset']+before['size']]
(OUT/'AvatarAssetPack.toc').write_bytes(toc)
# New preset references only the appended body/head. All original presets remain intact.
manifest=bytearray(1000)
struct.pack_into('>I',manifest,0,0)
for i in range(9):struct.pack_into('>I',manifest,0xfc+i*4,0xffffffff)
tail=bytes.fromhex('c1c8f109a19cb2e0')
for off,category,index in [(0x120,2,n),(0x140,1,n+1)]:manifest[off:off+32]=struct.pack('>IHH',category,index,1)+tail+struct.pack('>HHIII',category,0,0,0,0)
(OUT/'avatar.bin').write_bytes(manifest)
for j in range(12):shutil.copy2(PACK/f'presets/avatar_metadata{j:02}.bin',OUT/f'presets/avatar_metadata{j+1:02}.bin')
(OUT/'presets/avatar_metadata00.bin').write_bytes(manifest)
import runpy
runpy.run_path(str(Path(__file__).with_name('reconcile-avatar-pack.py')))['reconcile'](OUT)
meta=json.loads((OUT/'manifest.json').read_text());path=OUT/'presets/avatar_metadata12.bin';meta['files'].append(dict(name='presets/avatar_metadata12.bin',size=1000,sha256=hashlib.sha256(path.read_bytes()).hexdigest()));(OUT/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
(ROOT/'conversion-stats.json').write_text(json.dumps(stats,indent=2));print('Converted driver vertices',sum(x['vertices'] for x in stats),'triangles',sum(x['triangles'] for x in stats))
