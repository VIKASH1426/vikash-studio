"""Local intelligence v1. Workflow labels are application policy, not OS identities."""
import hashlib,json,os,re,sqlite3,time,uuid,fnmatch,math,collections
from pathlib import Path
from contextlib import contextmanager
import codemap as cm

DEFAULT=dict(mode='PRIVATE',share=[],include=['*'],exclude=[],sensitive=[],days=30,docs=True,context=True,cache=True,limit=3000,vectors=True)
def fingerprint(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True).encode()).hexdigest()

def policy(values):
    cfg={**DEFAULT,**values}
    if set(cfg)!=set(DEFAULT) or cfg['mode'] not in ('PRIVATE','SHARED','COMPETITION'):
        raise ValueError('Unknown privacy setting')
    for k,v in DEFAULT.items():
        if type(cfg[k])!=type(v) or isinstance(v,list) and not all(isinstance(x,str) and x for x in cfg[k]):
            raise ValueError('Invalid '+k)
    if not 1<=cfg['days']<=365 or not 1<=cfg['limit']<=3000:raise ValueError('Use 1–365 days and 1–3000 files')
    if cfg['mode']!='SHARED':cfg['share']=[]
    return cfg

@contextmanager
def connect(home):
    home=Path(os.environ.get('VIKASH_INTELLIGENCE') or Path(home)/'Intelligence72')
    home.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(home/'local-v1.db',timeout=10)
    try:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS registry(id TEXT PRIMARY KEY, owner TEXT, root TEXT, policy TEXT, approved TEXT);
        CREATE TABLE IF NOT EXISTS records(pid TEXT,k TEXT,v TEXT,PRIMARY KEY(pid,k));
        CREATE TABLE IF NOT EXISTS chunks(pid TEXT,path TEXT,stamp TEXT,body TEXT,PRIMARY KEY(pid,path));
        """)
        try:db.execute('CREATE VIRTUAL TABLE IF NOT EXISTS words USING fts5(pid UNINDEXED,path UNINDEXED,body)')
        except sqlite3.OperationalError:pass
        with db:yield db
    finally:db.close()

def read(db,i,k,default=None):
    row=db.execute('select v from records where pid=? and k=?',(i,k)).fetchone()
    return json.loads(row[0]) if row else default

def put(db,i,k,v):
    db.execute('replace into records values(?,?,?)',(i,k,json.dumps(v)))

def clear(db,i):
    for table in ('chunks','records','words'):
        if db.execute('select 1 from sqlite_master where name=?',(table,)).fetchone():
            db.execute('delete from '+table+' where pid=?',(i,))

def register(db,p,owner='studio'):
    i=p['id']
    root=Path(p['root']).resolve(strict=True)
    if root==root.parent or root==Path.home() or not root.is_dir():raise ValueError('Select a project directory')
    cfg=policy(p.get('privacy72',{}))
    if Path(db.execute('pragma database_list').fetchone()[2]).is_relative_to(root):raise ValueError('Keep intelligence outside the project')
    old=db.execute('select owner,root,policy from registry where id=?',(i,)).fetchone()
    if old and old[0]!=owner:raise PermissionError('Private project')
    if owner!='studio':
        for other,location in db.execute('select id,root from registry where id<>?',(i,)):
            if root.is_relative_to(location) or Path(location).is_relative_to(root):raise PermissionError('Overlapping project')
        if not old and root.is_relative_to(Path.home()/'VikashStudio6'):raise PermissionError('Use Studio for managed roots')
    if old and json.loads(old[2])!=cfg:clear(db,i)
    elif old and old[1]!=str(root):
        # Worktree switches must retain owner-confirmed history.
        saved={k:read(db,i,k) for k in ('solutions','counters')}
        clear(db,i)
        for k,v in saved.items():
            if v:put(db,i,k,v)
    approved={k:v for k,v in p.get('memory',{}).items() if v.get('source')=='owner' and cm.safe_text(k+' '+v['value']) and (not v.get('expires') or v['expires']>time.time())}
    db.execute('replace into registry values(?,?,?,?,?)',(i,owner,str(root),json.dumps(cfg),json.dumps(approved)))
    return cfg

def external(db,d):
    who=d['workflow']
    if not re.fullmatch('[a-z][a-z0-9_-]{0,39}',who) or who=='studio':raise PermissionError('Use a distinct workflow')
    if d['action']=='register':
        p=dict(id=uuid.uuid4().hex,root=d['root'],privacy72=d.get('policy',{}))
        register(db,p,who)
        return p['id']
    i=d['id']
    row=db.execute('select owner,root,policy,approved from registry where id=?',(i,)).fetchone()
    if not row:raise PermissionError('Unknown or private project')
    owner,root,cfg,memory=row
    cfg=json.loads(cfg)
    memory={k:v for k,v in json.loads(memory).items() if not v.get('expires') or v['expires']>time.time()}
    if owner!=who:
        if cfg['mode']=='SHARED' and who in cfg['share'] and d['action']=='decisions':return memory
        raise PermissionError('Private project')
    p=dict(id=i,root=root,privacy72=cfg,memory=memory,tasks=[],events=[],name=Path(root).name)
    if d['action']=='decisions':
        if 'key' in d:
            memory[d['key']]=dict(value=d['value'],source='owner',updated=time.time())
            register(db,p,who)
        return memory
    return run(db,p,d)

def main():
    import sys
    with connect(Path.home()/'VikashStudio6') as db:
        print(json.dumps(dict(version=1,result=external(db,json.load(sys.stdin)))))

GROUPS='login sign authenticate authentication session auth identity|expiry expiration expire timeout ttl|incident incidents ticket tickets issue defect bug|old stale outdated previous history|dashboard overview display render view|store storage persist database sqlite db save|expense expenses cost spending|delete remove clear|test tests testing verify regression'.split('|')
ALIASES={word:g.split()[0] for g in GROUPS for word in g.split()}
def terms(s):
    return re.findall('[a-z0-9]{2,}',re.sub('([a-z])([A-Z])',r'\1 \2',s).lower())

def vector(s):
    counts=collections.Counter(ALIASES.get(x,x) for x in terms(s) if x not in 'what does how the are for and this where why add with depend depends from'.split())
    norm=math.sqrt(sum(n*n for n in counts.values())) or 1
    return {x:round(n/norm,5) for x,n in counts.items()}

def cosine(a,b):
    return sum(n*b.get(x,0) for x,n in a.items())

def split(path,text,nodes):
    lines=text.splitlines()
    starts={1:dict(name=Path(path).name,kind='source')}
    for n in nodes:
        if n.get('line'):starts[n['line']]=n
    if path.lower().endswith('.md'):
        for j,line in enumerate(lines,1):
            if j==1 or line.startswith('#'):starts[j]=dict(name=line.strip('# ')[:100],kind='documentation')
    bounds=sorted(starts)+[len(lines)+1]
    for a,b in zip(bounds,bounds[1:]):
        n=starts[a]
        for j in range(a,b,35):
            body='\n'.join(lines[j-1:min(j+34,b-1)])
            for k in range(0,len(body),1800):
                excerpt=body[k:k+1800]
                if excerpt.strip():
                    yield dict(file=path,line=j,name=n['name'],kind=n['kind'],calls=n.get('calls',[]),text=excerpt,hash=fingerprint(excerpt))

def sync(db,p,g,cfg):
    i=p['id']
    root=Path(p['root'])
    manifest=dict(g['manifest'])
    if cfg['docs']:
        doc_size=0
        for f in cm.files(root,cfg,{'.md','.txt'}):
            if f.suffix.lower() not in ('.md','.txt'):continue
            doc_size+=f.stat().st_size
            if doc_size>8000000 or len(manifest)>=cfg['limit']:break
            data=f.read_bytes()
            try:txt=data.decode('utf8')
            except UnicodeError:continue
            if cm.safe_text(txt):manifest[f.relative_to(root).as_posix()]=hashlib.sha256(data).hexdigest()
    extra={'@decision/'+k:v['value'] for k,v in p.get('memory',{}).items() if (not v.get('expires') or v['expires']>time.time()) and cm.safe_text(k+' '+v['value'])}
    for k,v in solutions(db,p).items():
        if cm.safe_text(json.dumps(v)):extra['@solution/'+k]=json.dumps(v)
    for t in p['tasks']:
        if t.get('defect') and cm.safe_text(t['defect']):extra['@defect/'+t['id']]=t['defect'][:1200]
    manifest.update({k:fingerprint(v) for k,v in extra.items()})
    old=dict(db.execute('select path,stamp from chunks where pid=?',(i,)))
    fts=bool(db.execute("select 1 from sqlite_master where name='words'").fetchone())
    changed=ops=md=0
    for path in old.keys()|manifest.keys():
        if old.get(path)==manifest.get(path):continue
        if fts:db.execute('delete from words where pid=? and path=?',(i,path))
        if path not in manifest:
            db.execute('delete from chunks where pid=? and path=?',(i,path))
            continue
        if path in extra:text=extra[path]
        else:
            f=root/path
            if not f.resolve().is_relative_to(root) or f.is_symlink():raise ValueError('Unsafe source')
            raw=f.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=manifest[path]:raise ValueError('Source changed during indexing')
            text=raw.decode('utf-8-sig')
        if path.lower().endswith('.md'):md+=len(text)
        chunks=list(split(path,text,g['parts'].get(path,[])))
        if cfg['vectors']:
            for c in chunks:c['v']=vector(c['name']+' '+c['text'])
            ops+=len(chunks)
        if fts:db.execute('insert into words values(?,?,?)',(i,path,text))
        db.execute('replace into chunks values(?,?,?,?)',(i,path,manifest[path],json.dumps(chunks)))
        changed+=1
    rev=fingerprint(manifest)
    put(db,i,'revision',rev)
    for key,n in [('embeddings',ops),('markdownIndexedChars',md),('reparsedFiles',changed)]:count(db,i,key,n)
    return dict(project=i,revision=rev,files=len(manifest),updated=changed,embeddings=ops,markdownChars=md,fts=fts)

def search(db,p,g,q,limit=10):
    i=p['id']
    exact=set(re.findall(r'\w+',q.lower()))
    v=vector(q)
    anchors={j for j,n in enumerate(g['nodes']) if n['name'].lower() in exact}
    adjacent={}
    for a,b,label in g['links']:
        if a in anchors or b in anchors:
            n=g['nodes'][b if a in anchors else a]
            adjacent[n['file'],n['line']]=label
    top=set()
    if v:
        try:top={r[0] for r in db.execute('select path from words where pid=? and words match ? order by rank limit 20',(i,' OR '.join(list(v)[:16])))}
        except sqlite3.OperationalError:pass
    hits=[]
    reverse=bool(re.search('depend|impact|caller|protect',q,re.I))
    for path,stamp,data in db.execute('select path,stamp,body from chunks where pid=? order by path',(i,)):
        for c in json.loads(data):
            sim=cosine(v,c.pop('v',{}))
            edge=adjacent.get((path,c['line']))
            direct=c['name'].lower() in exact
            score=10*direct+(12 if reverse else 3)*bool(edge)+2*sim+0.1*(path in top)+len(v.keys()&set(terms(path+' '+c['name'])))+0.25*len(v.keys()&set(terms(c['text'])))
            if score>0.12:hits.append(dict(**c,stamp=stamp,score=round(score,3),reason=edge or ('symbol' if direct else 'text / concepts')))
    result=[]
    seen=set()
    for c in sorted(hits,key=lambda x:-x['score']):
        if c['hash'] in seen:continue
        seen.add(c['hash'])
        result.append(c)
        if len(result)>=limit:break
    return result

def solutions(db,p):
    return {k:v for k,v in read(db,p['id'],'solutions',{}).items() if v['expires']>time.time()}

def worker(home,p,g,q):
    cfg=policy(p.get('privacy72',{}))
    if not cfg['context']:return [],{}
    with connect(home) as db:
        register(db,p)
        stats=sync(db,p,g,cfg)
        return search(db,p,g,q,8),stats

def knowledge(db,p,g):
    rows=[]
    def add(section,value,source,quality='Confirmed'):
        if value:rows.append(dict(section=section,value=str(value)[:1200],source=source,quality=quality))
    for k,v in p.get('memory',{}).items():
        if (not v.get('expires') or v['expires']>time.time()) and cm.safe_text(k+' '+v['value']):
            add(k.title() if k in ('purpose','stack','setup','limitations','conventions') else 'Decisions',k+' = '+v['value'],v.get('source','owner')+' · '+time.strftime('%Y-%m-%d',time.localtime(v['updated'])),'Confirmed' if v.get('source')=='owner' else 'Inferred')
    for path,body in db.execute('select path,body from chunks where pid=? and lower(path) like "%.md"',(p['id'],)):
        for c in json.loads(body)[:30]:
            section='Setup' if re.search('setup|install|running',c['name'],re.I) else 'Conventions' if path.endswith('AGENTS.md') else 'Purpose' if path.lower().endswith('readme.md') and c['line']==1 else 'Documentation'
            add(section,c['text'][:420],path+':'+str(c['line']),'Inferred')
    for t in p['tasks']:
        add('Completed' if t['state']=='Done' else 'Pending',t['title']+' · '+t['state'],t['id'])
        if t.get('defect'):add('Defects',t['defect'],t['id'])
    for k,v in solutions(db,p).items():add('Solutions',v['resolution'],v['evidence'])
    add('Stack',', '.join(sorted(set(Path(k).suffix for k in g['manifest']))),'Code Map extensions','Inferred')
    for n in g['nodes'][:600]:
        section={'table':'Database','endpoint':'Architecture','import':'Dependencies','class':'Architecture','function':'Architecture'}.get(n['kind'])
        if section:add(section,n['name'],n['file']+':'+str(n['line']),'Confirmed' if n.get('origin')=='Python AST' else 'Inferred')
    for rule in p.get('rules',[]):add('Conventions',rule,'Project rules')
    for name,cmd in p.get('profile',{}).get('commands',{}).items():add('Tests',str(cmd),'Trusted profile · '+name)
    for row in p['events'][:12]:add('Timeline',row[2],row[0])
    for section in 'Purpose Stack Completed Pending Decisions Conventions Architecture Database Dependencies Setup Tests Defects Solutions Limitations Timeline'.split():
        if not any(r['section']==section for r in rows):add(section,'No evidence yet','—','Unavailable')
    return dict(summary=[next(r for r in rows if r['section']==s) for s in ('Purpose','Completed','Pending','Timeline','Decisions')],entries=rows)

def markdown(title,rows):
    return '# '+title+'\n\n'+'\n'.join('- '+str(k)+' — '+(json.dumps(v,ensure_ascii=False) if not isinstance(v,str) else v) for k,v in rows.items())+'\n'


def architecture(p,g):
    nodes=[]
    for j,n in enumerate(g['nodes']):
        path=n['file']
        tags=[]
        for label,pattern in [('Frontend',r'\.(jsx?|tsx?|vue|css|html)$'),('Backend',r'\.(py|go|rs|java|php)$'),('Authentication','auth|login|session'),('Database','sqlite|database|query|execute|model|table'),('Integration','http|fetch|requests|axios'),('Service','service|handler'),('Entry point',r'\b(main|app|server|index)\b')]:
            if re.search(pattern,' '.join([n['kind'],n['name'],*n['calls'],path]),re.I):tags.append(label)
        if n['kind']=='endpoint':tags.append('API')
        if n.get('test'):tags.append('Test')
        nodes.append(dict(id=j,name=n['name'],file=path,line=n['line'],tags=tags,kind=n['kind'],detail=n.get('doc') or n['kind'],calls=n['calls']))
    return dict(nodes=nodes,links=g['links'],engine=g['engine'])

def sqlite_schema(f):
    if any(Path(str(f)+suffix).exists() for suffix in ('-wal','-journal')):raise ValueError('Active journal. Inspect a closed, consistent copy.')
    db=sqlite3.connect(f.as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        db.execute('pragma query_only=on')
        db.execute('pragma trusted_schema=off')
        deadline=time.monotonic()+2
        db.set_progress_handler(lambda:time.monotonic()>deadline,1000)
        tables={}
        for name,sql in db.execute("select name,sql from sqlite_schema where type='table' and name not like 'sqlite_%' limit 201"):
            if len(tables)==200:raise ValueError('Schema limit of 200 tables exceeded')
            if not sql or re.search('virtual table',sql,re.I):continue
            cols=[dict(name=r[1],type=r[2],required=bool(r[3]),pk=r[5]) for r in db.execute('select * from pragma_table_info(?)',(name,))]
            keys=[dict(table=r[2],column=r[3],target=r[4],update=r[5],delete=r[6]) for r in db.execute('select * from pragma_foreign_key_list(?)',(name,))]
            indexes=[dict(name=r[1],unique=bool(r[2]),columns=[x[2] for x in db.execute('select * from pragma_index_info(?)',(r[1],))]) for r in db.execute('select * from pragma_index_list(?)',(name,))]
            tables[name]=dict(columns=cols,foreign=keys,indexes=indexes,constraints=re.findall(r'(?i)\b(?:check|unique|default|not null|primary key|foreign key)\b',sql),definitionHash=fingerprint(sql))
        return tables
    finally:db.close()

INSPECTORS={'.sqlite':sqlite_schema,'.db':sqlite_schema,'.sqlite3':sqlite_schema}
def schema(db,p,d,cfg):
    root=Path(p['root'])
    choices={f.relative_to(root).as_posix():f for f in cm.files(root,cfg,INSPECTORS) if f.suffix.lower() in INSPECTORS}
    result=dict(choices=list(choices))
    if not d.get('file'):return result
    name=d['file']
    if name not in choices:raise ValueError('Select an allowed SQLite file')
    f=choices[name]
    tables=INSPECTORS[f.suffix.lower()](f)
    previous=read(db,p['id'],'schema:'+name,{})
    diff={k:('added' if k not in previous else 'removed' if k not in tables else 'changed') for k in previous.keys()|tables.keys() if previous.get(k)!=tables.get(k)}
    if d.get('snapshot'):put(db,p['id'],'schema:'+name,tables)
    return dict(**result,tables=tables,diff=diff,baseline=bool(previous),saved=bool(d.get('snapshot')))


def signature(text):
    return re.sub(r'\b(?:[a-f0-9]{8,}|\d+)\b','?', ' '.join(text.lower().split()))[:500]

def remember_fix(db,p,d,cfg):
    import platform
    t=next((t for t in p['tasks'] if t['id']==d['task']),None)
    if not t or t['state']!='Done' or not t.get('defect'):raise ValueError('Select an accepted repaired task')
    rows=[x for x in p.get('executions',[]) if x.get('task')==t['id']]
    repair=next((x for x in reversed(rows) if x['stage']=='repair' and x['status']=='Completed' and x['type']=='independent'),None)
    test=next((x for x in reversed(rows) if x['stage']=='verify' and x['status']=='PASS' and x.get('tests')),None)
    if not repair or not test or repair['revision']!=test['revision'] or test['started']<repair['finished']:
        raise ValueError('A real repair with matching passing regression evidence is required')
    sig=signature(t['defect'])
    cause=d['cause'].strip()[:500]
    if not cause or not cm.safe_text(sig+cause+repair['handoff']):raise ValueError('Provide a non-sensitive confirmed cause')
    fixes=solutions(db,p)
    key=fingerprint(sig)[:16]
    fixes[key]=dict(signature=sig,category=d.get('category','Regression')[:60],environment=platform.platform(),files=repair['files'],cause=cause,resolution=repair['handoff'][:900],regression=[r['name'] for r in test['tests']],evidence=test['id'],revision=test['revision'],confidence='Owner confirmed · regression passed',date=time.time(),expires=time.time()+86400*cfg['days'])
    put(db,p['id'],'solutions',dict(list(fixes.items())[-200:]))
    return key

def similar(db,p,q):
    v=vector(signature(q))
    return sorted([dict(**r,similarity=round(s,3),applicability='Recheck revision, files and environment before repair') for r in solutions(db,p).values() if (s:=cosine(v,vector(r['signature'])))>.25],key=lambda r:-r['similarity'])[:3]

def cacheable(q):
    return cm.safe_text(q) and not re.search('approv|status|secur|safe|current|latest|pass|fail|verif|vulnerab|permission|today|now|trust|running|deploy|ready|audit|access|budget|health|result',q,re.I)

def answer(db,p,d,cfg,stats,hits):
    i=p['id']
    q=d['q'].strip()
    level=d.get('level','Beginner')
    intent=d.get('intent','Purpose')
    key=fingerprint([q.lower(),level,intent])
    cache={k:x for k,x in read(db,i,'cache',{}).items() if x['expires']>time.time() and x['revision']==stats['revision']}
    sources=[(x['file'],x['stamp'],x['hash'],x['calls']) for x in hits]
    support=fingerprint(sources)
    safe=cfg['cache'] and hits and cacheable(q)
    if safe and not d.get('refresh'):
        for k,x in cache.items():
            if x['support']==support and (k==key or cfg['vectors'] and x['intent']==intent and level==x['level'] and cosine(vector(q),x['v'])>.98):
                count(db,i,'hits',1)
                return dict(cached='exact' if k==key else 'similar',answer=x['answer'],sources=hits)
    result=teach(hits,level,intent)
    if safe and d.get('accept'):
        cache[key]=dict(answer=result,support=support,revision=stats['revision'],v=vector(q),intent=intent,level=level,expires=time.time()+86400*cfg['days'])
    elif d.get('refresh'):cache.pop(key,None)
    put(db,i,'cache',dict(list(cache.items())[-80:]))
    return dict(cached=False,answer=result,sources=hits)


def replay(p,cfg):
    import subprocess
    events=[]
    for row in p['events']:
        events.append(dict(time=row[3] if len(row)>3 else None,date=row[0],task=row[1],kind='Studio',title=row[2]))
    for t in p['tasks']:
        if t.get('checkpoint'):events.append(dict(time=t['checkpoint']['time'],kind='Checkpoint',title=t['title'],task=t['id'],stage=t['checkpoint'].get('next')))
    for key,r in p.get('memory',{}).items():
        events.append(dict(time=r['updated'],kind='Decision',title=key+' = '+r['value']))
    for x in p.get('executions',[]):
        item={k:x.get(k) for k in ('id','task','agent','tests','files','tokens','type','handoff','revision','parent')}
        events.append(dict(**item,time=x['started'],kind=x['stage'],title=x['agent']+' · '+x['status'],duration=round(x['finished']-x['started'],2) if x.get('finished') else None))
    if (Path(p['root'])/'.git').exists():
        try:
            raw=subprocess.run(['git','--no-pager','log','-60','--no-ext-diff','--no-textconv','--format=%x1e%ct%x09%h%x09%s','--stat=80,40,20'],cwd=p['root'],capture_output=True,encoding='utf8',errors='replace',timeout=5,check=True).stdout
            for line in raw.split('\x1e')[1:]:
                header,_,diff=line.partition('\n')
                stamp,key,subject=header.split('\t',2)
                if cm.safe_text(subject+diff):events.append(dict(time=int(stamp),kind='Git',title=subject,id=key,diff=diff[:1600]))
        except (ValueError,OSError,subprocess.SubprocessError):events.append(dict(time=None,kind='Git',title='History unavailable'))
    return sorted(events,key=lambda r:r['time'] or 0,reverse=True)[:600]

def report(p,days):
    cutoff=time.time()-days*86400 if days else 0
    rows=[x for x in p.get('executions',[]) if x['started']>=cutoff]
    def total(xs,key='total'):
        vals=[x.get('tokens',{}).get(key) for x in xs]
        return sum(v for v in vals if v is not None) if any(v is not None for v in vals) else None
    tasks=p['tasks']
    by_agent={a:[x for x in rows if x['agent']==a] for a in sorted(set(x['agent'] for x in rows))}
    return dict(period=f'Last {days} days' if days else 'All retained runs',executions=len(rows),agents={a:dict(starts=len(xs),outcomes=collections.Counter(x['status'] for x in xs),reported=total(xs)) for a,xs in by_agent.items()},
      reportedTokens={k:total(rows,k) for k in ('total','uncached','cached','output')},unreportedWorkers=sum(x['type']=='independent' and not x.get('tokens') for x in rows),
      repairTokens=total([x for x in rows if x['stage']=='repair']),checks=collections.Counter(x['status'] for x in rows if x['stage'] in ('verify','baseline')),
      currentHealth=collections.Counter(t['state'] for t in tasks),milestones=[t['title'] for t in tasks if t['state']=='Done'],pendingApproval=[t['title'] for t in tasks if t['state']=='Review'],defects=[t['defect'] for t in tasks if t.get('defect')])


def teach(hits,level,intent):
    if not hits:return 'No matching local evidence. Try a symbol, decision key or file name.'
    x=hits[0]
    name=x['name']
    calls=', '.join(x['calls'][:10]) or 'No direct calls identified'
    tests=', '.join(c['file'] for c in hits if 'test' in c['file'].lower()) or 'No matching tests in this selection'
    why=next((c['text'] for c in hits if c['file'].startswith('@decision/')),'No matching decision. Ask in DISCUSS before inferring intent.')
    title=f"{name} · {x['kind']} in {x['file']} at line {x['line']}"
    body=x['text'].splitlines()
    evidence=next((line.strip() for line in body if line.strip().startswith(('"""','return ','raise ','//','# '))),body[0])
    notes={'Purpose':'Read the declaration and this operation together — '+evidence,
           'Why':why,'Flow':'Follow possible calls in source order. Static targets include '+calls,
           'Impact':'Check callers and tests before changing the contract. '+tests,
           'Tests':tests,'Alternatives':'Compare an injected dependency with a direct call to '+(x['calls'] or [name])[0]+'. Consider test isolation and complexity.',
           'Practice':'Write a boundary test for '+name+'. Predict the result first, then compare with the source.',
           'Interview':'Which invariant must '+name+' preserve? Explain how you would demonstrate a violation.',
           'Next':'Trace '+(x['calls'] or [name])[0]+' and identify its inputs, outputs and failure path.'}
    details={'Beginner':'Start with the first line. Follow one input to the operation below.',
             'Intermediate':'Possible dependencies — '+calls,
             'Advanced':'Check error propagation and side effects at these boundaries — '+calls+'\n'+tests}
    return '\n'.join([title,notes[intent],details[level],x['text'][:650]])


def run(db,p,d,scan=None):
    i=p['id']
    cfg=policy(p.get('privacy72',{}))
    op=d['action']
    q=d.get('q','')[:500]
    if op=='privacy':return cfg
    if op=='schema':return schema(db,p,d,cfg)
    if op=='timeline':return replay(p,cfg)
    if op=='report':
        count(db,i,'reports',1)
        result=report(p,int(d.get('days',0)))
        if d.get('export'):
            doc=markdown(p['name'],result)
            count(db,i,'markdownGeneratedChars',len(doc))
            return doc
        return result
    if op=='solutions':return similar(db,p,q) if q else solutions(db,p)
    if op=='confirm':return remember_fix(db,p,d,cfg)
    if op=='forget':
        fixes=solutions(db,p)
        fixes.pop(d['key'],None)
        put(db,i,'solutions',fixes)
        put(db,i,'cache',{})
        return True
    if op=='usage':return usage(db,p)
    if op=='clear':
        put(db,i,'cache',{})
        return True
    if op not in ('index','search','symbol','dependencies','architecture','knowledge','teach','reference'):raise ValueError('Unknown intelligence action')
    if scan:g=scan(p)
    else:
        g=cm.index(Path(p['root']),read(db,i,'graph'),cfg=cfg)
        put(db,i,'graph',g)
    if op=='architecture':return architecture(p,g)
    if op=='reference':
        path,_,line=d['source'].rpartition(':')
        if not line.isdigit() or len(line)>8:raise ValueError('Missing reference')
        root=Path(p['root'])
        docs=('.md','.txt') if cfg['docs'] else ()
        if path not in g['manifest'] and not (docs and any(f.relative_to(root).as_posix()==path for f in cm.files(root,cfg,docs))):raise ValueError('Reference unavailable')
        f=root/path
        if not f.resolve().is_relative_to(root):raise ValueError('Unsafe path')
        text=f.read_text('utf-8-sig')
        if not cm.safe_text(text):raise ValueError('Sensitive file')
        return '\n'.join(text.splitlines()[int(line)-1:int(line)+30])[:3200]
    stats=sync(db,p,g,cfg)
    if op=='index':return stats
    if op=='knowledge':
        hub=knowledge(db,p,g)
        if d.get('export'):
            doc=markdown(p['name'],{str(j+1)+' '+r['section']:r['value']+' ('+r['source']+', '+r['quality']+')' for j,r in enumerate(hub['entries'])})
            count(db,i,'markdownGeneratedChars',len(doc))
            return doc
        return hub
    if not q.strip():raise ValueError('Enter a question or symbol')
    hits=search(db,p,g,('depends on ' if op=='dependencies' else '')+q)
    if op=='symbol':hits=[h for h in hits if h['name'].lower()==q.lower()]
    count(db,i,'retrievedChars',sum(len(h['text']) for h in hits))
    if op=='teach':return answer(db,p,d,cfg,stats,hits)
    return dict(**stats,hits=hits)

def studio_api(s,p,d):
    i=p['id']
    project=s.mapped(p)
    if d['action']=='configure':
        s.need(not s.active,'Wait for idle Studio')
        cfg=policy(d['policy'])
        if cfg['mode']=='SHARED':s.need(d.get('authorize') is True and cfg['share'],'Explicit authorization and workflow names required')
        project['privacy72']=p['privacy72']=cfg
        with connect(s.DATA) as db:
            register(db,project)
            s.event(p,{},'Intelligence policy '+cfg['mode'])
            s.save(p)
        s.scan(project)
        return cfg
    with connect(s.DATA) as db:
        register(db,project)
        return run(db,project,d,s.scan)


def count(db,i,key,n):
    if not n:return
    counters=read(db,i,'counters',{})
    counters[key]=counters.get(key,0)+n
    put(db,i,'counters',counters)

def usage(db,p):
    i=p['id']
    runs=p.get('executions',[])
    rows=[]
    seen=set()
    repeats=0
    for r in runs:
        prof=r.get('contextProfile',{})
        stats=prof.get('retrieval')
        for hit in prof.get('selected',[]):
            repeats+=int(hit['hash'] in seen)
            seen.add(hit['hash'])
        if not stats:continue
        before=stats['legacyExcerptChars']
        after=stats['suppliedChars']
        rows.append(dict(execution=r['id'],agent=r['agent'],task=r['task'],stage=r['stage'],attempt=r['attempt'],legacy=before,supplied=after,context=r['characters'],estimatedDeltaTokens=round((before-after)/4),previousContextDelta=r.get('contextDelta')))
    return dict(workerTelemetry=dict(observedTurns=sum(r.get('completedTurns',0) for r in runs),repeatedReads=sum(r.get('repeatReads',0) for r in runs),markdownReadCommands=sum(r.get('markdownReadCommands',0) for r in runs)),measured=read(db,i,'counters',{}),matchedExcerpts=rows[-80:],repeatedExcerptHashes=repeats,cacheEntries=len(read(db,i,'cache',{})),deterministicChecks=sum(x['type']=='script' for x in runs),reported=report(p,0)['reportedTokens'],unavailable='Subscription savings, unobserved tool reads and model calls',basis='MEASURED characters · DERIVED repeat counts · ESTIMATED delta at four characters per token, negative = expansion')

if __name__=='__main__':main()

