"""Disposable stdio transport for renderer/browser tests without network access."""
import tempfile, os, sys, json
from pathlib import Path
sys.stdin.reconfigure(encoding='utf8')
with tempfile.TemporaryDirectory() as temp:
    os.environ['VIKASH_HOME']=temp
    os.environ.pop('VIKASH_INTELLIGENCE',None)
    import studio as s
    try:
        for raw in sys.stdin:
            d=json.loads(raw)
            try:
                with s.lock:
                    if d['op']=='html':value=(s.HOME/'index.html').read_text('utf8').replace('NONCE_VALUE',s.nonce)
                    elif d['op']=='schemaFixture':
                        project=s.get(d['id'])
                        db=s.sqlite3.connect(Path(project['root'])/'example.sqlite')
                        try:db.executescript('create table owner(id integer primary key);create table incident(id integer primary key, title text not null, owner_id references owner(id));')
                        finally:db.close()
                        value=True
                    else:
                        s.need(d['op'] not in ('discuss','queue','run','repair','review','continue','rebuild','observe') and not d.get('path'),'Fixture only')
                        value=s.api(d)
                print(json.dumps(dict(value=value)),flush=True)
            except Exception as e:print(json.dumps(dict(error=str(e))),flush=True)
    finally:s.db.close()
