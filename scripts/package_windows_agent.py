"""Package only the frozen bundle and an explicit public deployment allowlist."""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import zipfile

REPO=Path(__file__).resolve().parents[1]


def digest(path):
    value=hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda:source.read(1024*1024),b''):
            value.update(chunk)
    return value.hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--bundle',type=Path,default=REPO/'runtime/dist/OpenGuardKids')
    parser.add_argument('--output',type=Path,default=REPO/'runtime/releases/OpenGuardKids-TV2-Windows-x64.zip')
    args=parser.parse_args()
    bundle=args.bundle.resolve(strict=True)
    if not (bundle/'OpenGuardKids.exe').is_file() or not (bundle/'_internal').is_dir():
        raise ValueError('The complete PyInstaller onedir bundle is required')
    files={}
    forbidden={'credentials.dpapi','private.json','server-key.pem','network.json','guest-password.txt','child-password.txt'}
    for path in sorted(bundle.rglob('*')):
        if path.is_symlink() or path.is_junction():
            raise ValueError('Refusing redirected bundle content')
        if path.is_file():
            if path.name.casefold() in forbidden or path.suffix.casefold() in ('.sqlite','.db','.dpapi'):
                raise ValueError('Private runtime state cannot be distributed')
            files['OpenGuardKids/'+path.relative_to(bundle).as_posix()]=path
    public={
        'README.txt':'scripts/README-WINDOWS-RELEASE.txt',
        'DEPLOYMENT.md':'agent/windows/DEPLOYMENT.md',
        'network.example.json':'agent/windows/network.example.json',
        **{'scripts/'+name:'scripts/'+name for name in ('install_agent.ps1','quick_install_agent.ps1','detect_dns.ps1','enroll_agent.ps1','uninstall_agent.ps1')},
    }
    files.update({name:REPO/source for name,source in public.items()})
    manifest={'created_at':datetime.now(timezone.utc).isoformat(),'platform':'Windows x64',
        'signed_executable':False,'files':{name:{'sha256':digest(path),'bytes':path.stat().st_size} for name,path in files.items()}}
    output=args.output.resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():
        raise FileExistsError('Choose a new output name rather than replacing a reviewed release')
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,path in files.items():
            archive.write(path,name)
        archive.writestr('manifest.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(output) as archive:
        assert archive.testzip() is None
        for name,item in manifest['files'].items():
            assert hashlib.sha256(archive.read(name)).hexdigest()==item['sha256']
    sha=digest(output)
    output.with_suffix(output.suffix+'.sha256').write_text(sha+'  '+output.name+'\n',encoding='ascii')
    output.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'file':str(output),'sha256':sha,'files':len(files),'bytes':output.stat().st_size}))


if __name__=='__main__':
    main()
