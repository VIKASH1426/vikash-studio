"""Local structure index. Never import project modules."""
import ast, re, os, json, shutil, subprocess, tempfile, hashlib
from pathlib import Path
SKIP=set('node_modules dist build target vendor out coverage __pycache__ venv env graphify-out site-packages'.split())
EXT=set('.py .js .jsx .mjs .tsx .ts .java .go .rs .cs .cpp .c .rb .php .vue .svelte .kt .swift .sql .html .css'.split())
def safe_text(s):
    return '\0' not in s and not re.search(r"""(?ix)-----BEGIN\s+[^-]*PRIVATE\s+KEY|(?:sk-|gh[pous]_|github_pat_|AKIA|AIza|xox[baprs]-)[\w-]{12,}|bearer\s+\S+|://[^/\s:@]+:[^/\s@]+@|eyJ[\w-]{12,}\.[\w-]+\.|(?:password|passwd|secret|credential|token|api[_-]?key|authorization|cookie|private_key)["']?\s*[:=]\s*["']?[^\s"']+""",s)

def allowed(path,cfg):
    import fnmatch
    path=path.lower()
    match=lambda pat:fnmatch.fnmatchcase(path,pat.lower().replace('\\','/')) or path.startswith(pat.lower().rstrip('/')+'/')
    return not re.search(r'(^|/)(?:credentials?|secrets?|passwords?|id_rsa|auth\.json|private[._-]?key)([./_-]|$)',path) and any(map(match,cfg.get('include',['*']))) and not any(map(match,cfg.get('exclude',[])+cfg.get('sensitive',[])))

def files(root,cfg=None,extra=()):
    import stat
    cfg=cfg or {}
    if root.resolve(strict=True)!=root:raise ValueError('Project path changed. Re-register the resolved root.')
    extensions=extra or EXT
    for base,dirs,names in os.walk(root):
        def safe(n):
            p=Path(base)/n
            return not n.startswith('.') and not p.is_symlink() and not getattr(p.stat(follow_symlinks=False),'st_file_attributes',0)&1024 and not getattr(p,'is_junction',lambda:False)() and p.resolve().is_relative_to(root)
        dirs[:]=sorted(n for n in dirs if n.lower() not in SKIP and safe(n) and not (Path(base)/n/'pyvenv.cfg').exists() and not (Path(base)/n/'.git').exists())
        for n in sorted(names):
            f=Path(base)/n
            if n.startswith('.') or f.suffix.lower() not in extensions or n.lower().endswith(('.min.js','.generated.ts')):continue
            if not allowed(f.relative_to(root).as_posix(),cfg):continue
            info=f.stat(follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or getattr(info,'st_file_attributes',0)&1024:continue
            if f.suffix.lower() in ('.db','.sqlite','.sqlite3') or info.st_size<=500000:yield f
def parse(name,s):
    result=[]
    def add(n,l,e,d,c,kind='function'):
        result.append(dict(name=n,file=name,line=l,end=e,doc=(d or '')[:450],calls=sorted(set(c))[:100],kind=kind))
    lines=s.splitlines()
    if name.endswith('.py'):
        try: tree=ast.parse(s)
        except (SyntaxError,ValueError,RecursionError) as ex:
            add('Parse error',getattr(ex,'lineno',1) or 1,0,str(ex),[],'error')
            return result
        methods={m for c in ast.walk(tree) if isinstance(c,ast.ClassDef) for m in c.body}
        for f in ast.walk(tree):
            if isinstance(f,(ast.Import,ast.ImportFrom)):
                for alias in f.names:
                    add(alias.name,f.lineno,f.end_lineno,ast.unparse(f),[alias.name,(getattr(f,'module',None) or alias.name).split('.')[-1]],'import')
            if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):
                for d in f.decorator_list:
                    if isinstance(d,ast.Call) and getattr(d.func,'attr','') in ('get','post','put','delete','patch','route'):
                        add(ast.unparse(d)[:120],d.lineno,f.end_lineno,'Route handler '+f.name,[f.name],'endpoint')
            if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):
                add(f.name,f.lineno,f.end_lineno,ast.get_docstring(f),[getattr(a.func,'id',getattr(a.func,'attr','')) for a in ast.walk(f) if isinstance(a,ast.Call)], 'class' if isinstance(f,ast.ClassDef) else 'method' if f in methods else 'function')
                node=result[-1]
                node['signature']=f.name+'('+ast.unparse(f.args)+')' if hasattr(f,'args') else f.name
                if isinstance(f,ast.ClassDef):
                    bases=[ast.unparse(b) for b in f.bases]
                    node['bases']=bases
                    if any(v.split('.')[-1] in ('Model','Base','SQLModel') for v in bases):
                        node['modelCandidate']=True
                    for a in f.body:
                        if isinstance(a,ast.Assign) and any(getattr(x,'id','')=='__tablename__' for x in a.targets):
                            node['table']=ast.unparse(a.value)[:120]
    elif name.endswith(('.js','.tsx','.ts','.jsx','.mjs')):
        pat=r'^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:(?:function|class)\s+([\w$]+)|(?:const|let|var)\s+([\w$]+)\s*=\s*(?:async\s*)?(?:function\b|[^\n;]*=>))'
        matches=[(i,m[1] or m[2]) for i,t in enumerate(lines) if (m:=re.match(pat,t))]
        for j,(i,n) in enumerate(matches):
            e=matches[j+1][0] if j+1<len(matches) else len(lines)
            doc=lines[i-1].strip() if i and lines[i-1].strip().startswith('//') else ''
            add(n,i+1,e,doc,[v for v in re.findall(r'([\w$]+)\s*\(','\n'.join(lines[i:e])) if v!=n],'approx')
    for i,line in enumerate(lines,1):
        for match in re.finditer(r'(?i)\bCREATE TABLE (?:IF NOT EXISTS )?(\w+)',line):
            add(match[1],i,i,'SQL table',re.findall(r'(?i)REFERENCES\s+(\w+)',line),'table')
        if name.endswith(('.js','.ts','.jsx','.tsx','.mjs')) and re.match(r'^\s*import ',line):
            add('import '+str(i),i,i,line.strip(),re.findall(r'\b\w+\b',line),'import')
    if not result:add(Path(name).name,1,len(lines),'',[],'file')
    for n in result:
        n['fingerprint']=hashlib.sha256('\n'.join(lines[n['line']-1:n['end']]).encode()).hexdigest()
        n['origin']='Python AST' if name.endswith('.py') and n['kind'] not in ('table','error','file') else 'text estimate'
        n.update(boundary=name.split('/')[0],test=bool(re.search(r'(^|/)(tests?/|test_)|[._](spec|test)\.',name)))
    return result
def snapshot(root,cfg=None):
    manifest={}
    size=0
    for f in files(root,cfg):
        size+=f.stat().st_size
        if len(manifest)>=(cfg or {}).get('limit',3000) or size>40000000:raise ValueError('Index limit exceeded. Link a smaller module (3,000 files or 40 MB).')
        data=f.read_bytes()
        try:text=data.decode('utf-8-sig')
        except UnicodeError:continue
        if safe_text(text):manifest[f.relative_to(root).as_posix()]=hashlib.sha256(data).hexdigest()
    return manifest
def index(root,old=None,external=False,cfg=None):
    old=old if old and old.get('schema')==71 and old.get('root')==str(root) else {}
    m=snapshot(root,cfg)
    if not external and old.get('manifest')==m and old.get('root')==str(root):
        return old
    parts={}
    for k,h in m.items():
        if old.get('manifest',{}).get(k)==h:parts[k]=old['parts'][k]
        else:
            path=root/k
            if not path.resolve().is_relative_to(root):raise ValueError('Source moved')
            data=path.read_bytes()
            if hashlib.sha256(data).hexdigest()!=h:raise ValueError('Source changed while indexing')
            parts[k]=parse(k,data.decode('utf-8-sig'))
    nodes=[n for group in parts.values() for n in group]
    links=[]
    by={}
    for i,n in enumerate(nodes):
        if n['kind']!='import':by.setdefault(n['name'],[]).append(i)
    for i,n in enumerate(nodes):
        for call in n['calls']:
            if len(by.get(call,[]))==1:links.append([i,by[call][0], 'tests' if n.get('test') else {'import':'import','table':'references','endpoint':'handler'}.get(n['kind'],'possible call')])
    engine='Local · Python AST / JS–TS estimates'
    if external:
        helptext=subprocess.run(['graphify','--help'],capture_output=True,timeout=12,check=True).stdout
        if b'--code-only' not in helptext:raise ValueError('Graphify code-only mode unavailable. Use local refresh.')
        with tempfile.TemporaryDirectory() as t:
            for k in m:
                dest=Path(t)/k
                dest.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(root/k,dest)
            subprocess.run(['graphify','extract','.','--code-only'],cwd=t,check=True,capture_output=True,timeout=180)
            data=json.loads((Path(t)/'graphify-out/graph.json').read_text('utf8'))
            ids={}
            for a in data['nodes']:
                file=str(a.get('source_file','')).replace('\\','/')
                file=os.path.relpath(file,t).replace('\\','/') if os.path.isabs(file) else file.removeprefix('./')
                if file not in m:continue
                label=str(a.get('label',a['id']))
                line=int((re.findall(r'\d+',str(a.get('source_location',''))) or [1])[0])
                hit=next((i for i in by.get(label,[]) if nodes[i]['file']==file and nodes[i]['line']==line),None)
                if hit is None:
                    hit=len(nodes)
                    nodes.append(dict(file=file,name=label,line=line,end=line+15,doc='',kind='Graphify',origin='Graphify code-only',calls=[]))
                ids[a['id']]=hit
            if not ids:raise ValueError('No matching Graphify source files. Check CLI version and output format.')
            for e in data.get('links',data.get('edges',[])):
                if e['source'] in ids and e['target'] in ids:links.append([ids[e['source']],ids[e['target']],'Graphify static: '+str(e.get('relation','link'))])
            engine+=' + Graphify code-only'
    links=list(dict.fromkeys(tuple(x) for x in links))
    links=[[a,b,('Declared route' if label=='handler' else 'Inferred '+label)] for a,b,label in links]
    return dict(schema=71,root=str(root),manifest=m,parts=parts,nodes=nodes,links=links,engine=engine)
def context(graph,goal):
    nodes=graph['nodes']
    keys=set(re.findall('[a-z0-9]{3,}',goal.lower()))-set('the and with from for this that new'.split())
    score=lambda n:sum(3*(k in n['name'].lower())+int(k in (n['file']+' '+n['doc']).lower()) for k in keys)
    hits=sorted([i for i,n in enumerate(nodes) if score(n)],key=lambda i:-score(nodes[i]))[:10]
    related=[j if i in hits else i for i,j,_ in graph['links'] if i in hits or j in hits]
    return '\n'.join(f"{nodes[i]['file']}:{nodes[i]['line']} {nodes[i]['name']}" for i in list(dict.fromkeys(hits[:3]+related+hits[3:]))[:16])[:1400]
