#!/usr/bin/env python3
"""Install the verified native core actually shipped by the pinned upstream release.

The upstream Git AAR predates its CI-built release AAR. Keep its Java bindings,
replace the four native implementations with the published, checksum-verified ones.
Never extract application settings, certificates or user identities.
"""
import argparse,hashlib,json,os,shutil,tempfile,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):
 with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--apk',type=Path);p.add_argument('--record',action='store_true');args=p.parse_args()
 spec=json.loads((ROOT/'upstream.json').read_text())
 output=ROOT/'app/build/upstream/aras-core.aar'
 output.parent.mkdir(parents=True,exist_ok=True)
 original_aar=ROOT/'app/libs/aras-core.aar'
 if sha(original_aar)!=spec['core']['bindings_aar_sha256']:raise ValueError('Update upstream.json: Java bindings AAR changed')
 if not args.record and output.is_file() and sha(output)==spec['core'].get('aar_sha256'):
  print('Verified generated release core AAR');return
 apk=args.apk or (Path(os.environ['TESLA_UPSTREAM_APK']) if os.environ.get('TESLA_UPSTREAM_APK') else None) or Path.home()/'.cache/tesla-vpn/upstream'/('ArasClient-'+spec['upstream']['tag']+'-universal.apk')
 if not apk.exists() or sha(apk)!=spec['release_apk']['sha256']:
  if args.apk:raise ValueError('Upstream release APK checksum mismatch')
  apk.parent.mkdir(parents=True,exist_ok=True);part=apk.with_suffix('.partial')
  with urllib.request.urlopen(spec['release_apk']['url'],timeout=120) as r,part.open('wb') as w:shutil.copyfileobj(r,w)
  if sha(part)!=spec['release_apk']['sha256']:raise ValueError('Upstream release APK checksum mismatch')
  part.replace(apk)
 aar=original_aar
 with zipfile.ZipFile(apk) as published,zipfile.ZipFile(aar) as original:
  abis=['armeabi-v7a','arm64-v8a','x86','x86_64']
  libraries={f'jni/{abi}/libgojni.so':published.read(f'lib/{abi}/libgojni.so') for abi in abis}
  assets={i.filename:published.read(i.filename) for i in original.infolist() if i.filename.startswith('assets/') and not i.is_dir() and i.filename in published.namelist()}
  if not all(data[:4]==b'\x7fELF' for data in libraries.values()):raise ValueError('Invalid native library')
  fd,name=tempfile.mkstemp(suffix='.aar',dir=output.parent)
  os.close(fd)
  temp=Path(name)
  try:
   with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as out:
    for entry in original.infolist():out.writestr(entry,libraries.get(entry.filename,assets.get(entry.filename,original.read(entry.filename))))
   record={key:hashlib.sha256(data).hexdigest() for key,data in libraries.items()}
  except Exception:temp.unlink(missing_ok=True);raise
 temp.replace(output)
 spec['core']['native_sha256']=record
 spec['core']['asset_sha256']={name:hashlib.sha256(data).hexdigest() for name,data in assets.items()}
 expected=spec['core'].get('aar_sha256')
 if expected and sha(output)!=expected and not args.record:raise ValueError('Generated AAR checksum mismatch')
 spec['core']['aar_sha256']=sha(output)
 if args.record:(ROOT/'upstream.json').write_text(json.dumps(spec,indent=2)+'\n')
 print('Generated four verified release core ABIs; AAR SHA256:',sha(output))
if __name__=='__main__':main()
