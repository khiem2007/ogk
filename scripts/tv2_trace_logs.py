"""Read complete timing suffixes across rotated lab logs, excluding history."""
from pathlib import Path
import time


def log_position(path):
    path=Path(path)
    try:
        value=path.stat()
        return {'identity':(value.st_dev,value.st_ino),'offset':value.st_size,'started':time.time()}
    except FileNotFoundError:
        return {'identity':None,'offset':0,'started':time.time()}


def read_rotated_trace(path, position, *, backups=3):
    path=Path(path)
    candidates=[]
    for candidate in [Path(str(path)+'.'+str(index)) for index in range(backups,0,-1)]+[path]:
        try:
            value=candidate.stat()
            candidates.append((candidate,(value.st_dev,value.st_ino),value.st_mtime))
        except FileNotFoundError:
            pass
    identity=position['identity']
    index=next((i for i,item in enumerate(candidates) if item[1]==identity),None) if identity else None
    complete=identity is None or index is not None
    if index is not None:
        candidates=candidates[index:]
    elif identity is None:
        candidates=[item for item in candidates if item[2]>=position['started']]
    lines=[]
    for candidate,file_id,_ in candidates:
        with candidate.open('rb') as stream:
            stream.seek(position['offset'] if file_id==identity else 0)
            raw=stream.read(2*1024*1024+1)
        if len(raw)>2*1024*1024:
            complete=False
            raw=raw[:2*1024*1024]
        lines.extend(raw.decode('utf-8',errors='replace').splitlines())
    return lines,complete
