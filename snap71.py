"""Opt-in deduplicated SQLite snapshots. No writes to registered projects."""
import hashlib,json,sqlite3,tempfile,uuid,zlib,time
from pathlib import Path

def snapshot(db,folder):
    folder.mkdir(exist_ok=True)
    blocks=[]
    added=0
    with tempfile.TemporaryDirectory() as td:
        image=Path(td)/'state.db'
        dest=sqlite3.connect(image)
        try:
            db.backup(dest)
            if dest.execute('pragma integrity_check').fetchone()!=('ok',):raise ValueError('Invalid database snapshot')
        finally:dest.close()
        with image.open('rb') as f:
            while data:=f.read(65536):
                key=hashlib.sha256(data).hexdigest()
                path=folder/key
                if not path.exists():
                    temp=folder/(uuid.uuid4().hex+'.tmp')
                    temp.write_bytes(zlib.compress(data))
                    temp.replace(path)
                    added+=1
                if zlib.decompress(path.read_bytes())!=data:raise ValueError('Corrupt backup block')
                blocks.append(key)
    name=folder/(str(time.time_ns())+'.json')
    with name.open('x') as fp:json.dump(blocks,fp)
    return dict(manifest=str(name),blocks=len(blocks),added=added)

def restore(manifest,output):
    with output.open('xb') as f:
        for key in json.loads(manifest.read_text()):
            if len(key)!=64 or not all(k in '0123456789abcdef' for k in key):raise ValueError('Invalid block')
            data=zlib.decompress((manifest.parent/key).read_bytes())
            if hashlib.sha256(data).hexdigest()!=key:raise ValueError('Corrupt backup block')
            f.write(data)
    db=sqlite3.connect(output)
    try:
        if db.execute('pragma integrity_check').fetchone()!=('ok',):raise ValueError('Invalid restored database')
    finally:db.close()
if __name__=='__main__':
    import sys
    restore(Path(sys.argv[1]),Path(sys.argv[2]))
