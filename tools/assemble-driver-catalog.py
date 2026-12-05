from avatar_codec import *
import sys,shutil,hashlib,runpy
exact='--exact-shape' in sys.argv;retargeted='--retargeted' in sys.argv
drivers=[x for x in sys.argv[1:] if not x.startswith('--')] or ['fd'+str(i) for i in range(1,8)]+['md'+str(i) for i in range(1,8)];out=ROOT/('encore-driver-addons-retargeted' if retargeted else 'encore-driver-addons-exact' if exact else 'encore-driver-addons-v2');out.mkdir(exist_ok=True)
for path in PACK.iterdir():
 if path.is_file():shutil.copy2(path,out/path.name)
 elif path.is_dir():shutil.copytree(path,out/path.name,dirs_exist_ok=True)
original=(PACK/'AvatarAssetPack.toc').read_bytes();rs=list(records(original));n=len(rs);delta=len(drivers)*2*0x10c;insert=0x30+n*0x10c;toc=bytearray(original[:insert]+bytes(delta)+original[insert:]);struct.pack_into('>I',toc,0x1c,n+len(drivers)*2)
for record in rs:
 for at in [record['at']+0xbc+j*4 for j in range(18)]+[record['at']+0x104]:
  pointer=struct.unpack_from('>I',toc,at)[0]
  if pointer:struct.pack_into('>I',toc,at,pointer+delta)
catalog=[]
for di,driver in enumerate(drivers):
 gender=1 if driver.startswith('m') else 2;first=n+di*2
 for j,(component,source) in enumerate([('body',gender-1),('head',2)]):
  asset=(ROOT/('drivers-retargeted' if retargeted else 'drivers-exact' if exact else 'drivers')/driver/(component+'.asset')).read_bytes();at=insert+(di*2+j)*0x10c;template=rs[source];toc[at:at+0x10c]=original[template['at']:template['at']+0x10c];toc[at+4]=gender;toc[at+5]=0
  pointer=len(toc);toc+=(f'FH3 {driver.upper()} '+component).encode('utf-16-be')+bytes(2)
  for locale in range(18):struct.pack_into('>I',toc,at+0xbc+locale*4,pointer)
  pointer=len(toc);toc+=asset;struct.pack_into('>II',toc,at+0x104,pointer,len(asset))
 manifest=bytearray(1000)
 for i in range(9):struct.pack_into('>I',manifest,0xfc+i*4,0xffffffff)
 for off,category,index in [(0x120,2,first),(0x140,1,first+1)]:manifest[off:off+32]=struct.pack('>IHH',category,index,gender)+bytes.fromhex('c1c8f109a19cb2e0')+struct.pack('>HHIII',category,0,0,0,0)
 filename=f'presets/avatar_metadata{12+di:02}.bin';(out/filename).write_bytes(manifest);catalog.append(dict(id=driver,label=f'FH3 Character {di+1:02} ({driver.upper()})',selection_id=di,gender=gender,metadata=filename))
 if di==0:(out/'avatar.bin').write_bytes(manifest)
(out/'AvatarAssetPack.toc').write_bytes(toc);(out/'catalog.json').write_text(json.dumps(catalog,indent=2))
reconcile=runpy.run_path(str(Path(__file__).with_name('reconcile-avatar-pack.py')))['reconcile'];reconcile(out)
m=json.loads((out/'manifest.json').read_text())
for name in ['catalog.json']+[c['metadata'] for c in catalog]:
 b=(out/name).read_bytes();m['files'].append(dict(name=name,size=len(b),sha256=hashlib.sha256(b).hexdigest()))
(out/'manifest.json').write_text(json.dumps(m,indent=2)+'\n')
updated=list(records(toc))
for r,old in zip(updated,rs):assert toc[r['offset']:r['offset']+r['size']]==original[old['offset']:old['offset']+old['size']]
assert (out/'tables/skeleton.bin').read_bytes()==(PACK/'tables/skeleton.bin').read_bytes()
print('Added',drivers,'and preserved all',n,'stock assets and the original skeleton')
