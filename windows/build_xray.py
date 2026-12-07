"""Build the exact Xray source used by ArasClient v1.9.0, without UI changes."""
import argparse,hashlib,json,os,shutil,subprocess,tarfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
SPEC=json.loads((ROOT/'upstream.json').read_text(encoding='utf-8'))['xray']
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--target',choices=['linux','windows'],required=True);args=parser.parse_args()
 target=ROOT/'cores'/('xray.exe' if args.target=='windows' else 'xray')
 manifest=target.with_name('xray-build.json')
 if target.is_file() and manifest.is_file():
  old=json.loads(manifest.read_text())
  if old.get('source_commit')==SPEC['commit'] and old.get('binary_sha256')==digest(target) and old.get('goos')==args.target:return
 go=shutil.which('go')
 if not go:raise SystemExit('Go '+SPEC['go_version']+' is required to build the pinned upstream core.')
 cache=Path(os.environ.get('TESLA_CORE_CACHE',str(Path.home()/'.cache/tesla-vpn/build-core')));cache.mkdir(parents=True,exist_ok=True)
 archive=cache/(SPEC['commit']+'.tar.gz')
 if not archive.is_file() or digest(archive)!=SPEC['archive_sha256']:
  temp=archive.with_suffix('.partial')
  with urllib.request.urlopen(SPEC['archive_url'],timeout=120) as r,temp.open('wb') as w:shutil.copyfileobj(r,w)
  if digest(temp)!=SPEC['archive_sha256']:raise ValueError('Xray source archive checksum mismatch')
  temp.replace(archive)
 source=cache/('xray-core-'+SPEC['commit'])
 if not source.exists():
  with tarfile.open(archive) as t:
   # All members must remain within the expected top-level source directory.
   for member in t.getmembers():
    p=Path(member.name)
    if p.is_absolute() or '..' in p.parts or p.parts[0]!=source.name or member.issym() or member.islnk():raise ValueError('Unsafe source archive member')
   t.extractall(cache,filter='data')
 env=dict(os.environ,GOOS=args.target,GOARCH='amd64',GOAMD64='v1',CGO_ENABLED='0',GOTOOLCHAIN='go'+SPEC['go_version'])
 target.parent.mkdir(exist_ok=True)
 command=[go,'build','-trimpath','-buildvcs=false','-mod=readonly','-gcflags=all=-l=4',
  '-ldflags=-s -w -buildid= -X github.com/xtls/xray-core/core.build='+SPEC['commit'][:7],'-o',str(target),'./main']
 subprocess.run(command,cwd=source,env=env,check=True)
 if args.target == ('windows' if os.name == 'nt' else 'linux'):
  version=subprocess.check_output([str(target),'version'],text=True)
  if '26.11.21' not in version:raise ValueError('Unexpected Xray version after build')
 record={'source_commit':SPEC['commit'],'source_archive_sha256':SPEC['archive_sha256'],
  'go_version':SPEC['go_version'],'goos':args.target,'goarch':'amd64','goamd64':'v1','binary_sha256':digest(target)}
 manifest.write_text(json.dumps(record,indent=2)+'\n')
 print('Built pinned Xray:',record)
if __name__=='__main__':main()
