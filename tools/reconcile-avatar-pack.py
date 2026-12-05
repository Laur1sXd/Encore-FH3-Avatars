"""Complete the isolated pack and describe its actual files in its manifest."""
from avatar_codec import ROOT,PACK
from pathlib import Path
import json,hashlib,shutil

def reconcile(pack):
 pack=Path(pack).resolve()
 if not pack.is_relative_to(ROOT.resolve()):raise ValueError('Only workspace test packs may be changed')
 path=pack/'manifest.json';manifest=json.loads(path.read_text());copied=[];updated=[]
 for entry in manifest['files']:
  relative=Path(entry['name']);target=(pack/relative).resolve();original=(PACK/relative).resolve()
  if not target.is_relative_to(pack) or not original.is_relative_to(PACK.resolve()):raise ValueError('Unsafe manifest path')
  if not target.is_file():
   target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(original,target);copied.append(entry['name'])
  size=target.stat().st_size;digest=hashlib.sha256(target.read_bytes()).hexdigest()
  if entry['size']!=size or entry['sha256']!=digest:updated.append(entry['name'])
  entry['size']=size;entry['sha256']=digest
 path.write_text(json.dumps(manifest,indent=2)+'\n')
 return copied,updated

if __name__=='__main__':
 copied,updated=reconcile(ROOT/'encore-driver-test')
 print(f'Completed {len(copied)} missing files; updated checksums for {updated}')
