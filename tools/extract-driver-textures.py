from avatar_codec import *
import zipfile,sys
from PIL import Image
driver=sys.argv[1] if len(sys.argv)>1 else 'md1'
d=json.loads((ROOT/(driver+'-extract.json')).read_text());out=ROOT/'textures';out.mkdir(exist_ok=True)
paths=sorted({p['Value']['Path'] for b in d['blobs'] for p in (b.get('parameters') or []) if isinstance(p.get('Value'),dict) and 'Path' in p['Value']})
with zipfile.ZipFile(GAME/'media/_library/Textures.zip') as z:
 lookup={n.lower():n for n in z.namelist()}
 for path in paths:
  rel=path.lower().split('textures\\',1)[1].replace('\\','/');name=Path(rel).name
  if rel not in lookup:print('MISSING',rel);continue
  src=out/name;raw=src.with_suffix('.raw');src.write_bytes(z.read(lookup[rel]))
  if src.with_suffix('.png').is_file():continue
  r=subprocess.run(['dotnet',str(PROBE),str(src),str(raw)],capture_output=True,text=True)
  if r.returncode:raise RuntimeError(r.stdout+r.stderr)
  meta=json.loads(Path(str(raw)+'.json').read_text());h=meta['PCHeader'] or meta['DurangoHeader']
  sl=h.get('Slices',[{}])[0];encoding=sl.get('Encoding',h.get('Encoding'));dxgi={0:71,1:74,2:77,3:80,4:81,5:83,6:84,7:95,8:96,9:98,13:28,19:61,20:65,21:49,22:98}.get(encoding)
  if dxgi is None:print('UNSUPPORTED',name,encoding);continue
  mip=sl.get('Mips',[{'BlobOffset':0,'BlobSize':raw.stat().st_size}])[0];blob=raw.read_bytes()[mip['BlobOffset']:mip['BlobOffset']+mip['BlobSize']]
  hdr=[124,0x81007,h['Height'],h['Width'],len(blob),0,1]+[0]*11+[32,4,0x30315844,0,0,0,0,0,0x1000,0,0,0,0]
  dds=b'DDS '+struct.pack('<31I',*hdr)+struct.pack('<5I',dxgi,3,0,1,0)+blob
  ddsfile=src.with_suffix('.dds');ddsfile.write_bytes(dds)
  try:im=Image.open(ddsfile).convert('RGBA');im.save(src.with_suffix('.png'))
  except Exception as e:print('FAILED',name,str(e));continue
  print(name.split('_')[0:5],im.size,encoding)
