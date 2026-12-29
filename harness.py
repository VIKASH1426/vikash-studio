"""V7 deterministic policy. Never interpret a project command string."""
import hashlib, json, os, re, shutil, sys, time, uuid
from pathlib import Path
import codemap as cm

BUDGET = dict(TRIVIAL=30000, LOW=100000, NORMAL=250000, COMPLEX=500000, HIGH=1000000, APPLICATION=1500000)
MODES = ('Economy','Balanced','Thorough')
ROLES = {'architecture':'Lead','design':'Dev','review':'Sam','qa':'Kai','browser':'Nila','database':'Arun'}
def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()

def fingerprint(root):
    if not root.is_dir(): raise ValueError('Workspace missing')
    result={}
    size=0
    for base,dirs,files in os.walk(root,onerror=lambda e:(_ for _ in ()).throw(e)):
        dirs[:]=sorted(d for d in dirs if d not in cm.SKIP|{'.git','.venv','.pytest_cache','.ruff_cache','.mypy_cache','.next','test-results','playwright-report','.cache'})
        for name in dirs+files:
            f=Path(base)/name
            if f.is_symlink() or getattr(f.stat(follow_symlinks=False),'st_file_attributes',0)&1024:
                raise ValueError('Cannot attest linked path '+name)
        for name in sorted(files):
            if name.endswith(('.pyc','.pyo')): continue
            f=Path(base)/name
            size+=f.stat().st_size
            if size>200_000_000 or len(result)>=10000 or not f.is_file():
                raise ValueError('Cannot attest workspace. Limit 10,000 regular files / 200 MB.')
            h=hashlib.sha256()
            with f.open('rb') as stream:
                for block in iter(lambda:stream.read(131072),b''):h.update(block)
            result[f.relative_to(root).as_posix()]=h.hexdigest()
    return result

def delta(a,b):return sorted(k for k in a.keys()|b.keys() if a.get(k)!=b.get(k))
def protected(k):return bool(re.search(r'(?i)(^|/)(tests?/|test_|conftest|pytest.ini|__tests__/)|[._](test|spec)[.]|_test.py$',k))
def risk(title,paths=(),mode='Economy'):
    paths=list(paths)
    text=(title+' '+' '.join(paths)).lower()
    reasons=[]
    level=2
    if re.search(r'\b(typo|copywriting|spelling)\b',text) and all(k.endswith(('.md','.txt','.css')) for k in paths):
        level=0; reasons.append('copy only')
    elif re.search(r'\b(style|css|small fix|color|spacing)\b',text):
        level=1; reasons.append('local presentation')
    if len({k.split('/')[0] for k in paths})>=4 or re.search(r'full.stack|platform|concurrent|api\b|backend.*frontend|frontend.*backend|application\b',text):
        level=3; reasons.append('component or contract scope')
    if re.search(r'database|sqlite|persisten|\.sql\b|create table|\.db\b',text):
        level=max(level,2)
        reasons.append('storage detected, no destructive operation established')
    if re.search(r'schema|alter table|existing storage|existing data|external service|webhook|existing database|existing schema|shared database|existing sqlite',text):
        level=max(level,3)
        reasons.append('existing contract or external effect')
    for pattern,label in [(r'auth(?:entication|orization|orize|n|z)|(?:^|[^a-z])auth(?:$|[^a-z])|oauth|permission|role.based|password|payment|encrypt|security|access.control|\.github/|\.codex/','privileged boundary'),
                          (r'migration|alembic|destructive|drop\s+(?:table|database|column)|truncate|delete\s+from|production|sensitive|personal data|user data|credential|stripe|billing','migration, sensitive data or destructive operation'),
                          (r'package(-lock)?\.json|requirements.*txt|pyproject.toml|\.lock\b|dependencies|dockerfile','dependency or runtime change')]:
        if re.search(pattern,text):level=4;reasons.append(label)
    stages=(['architecture'] if level>=3 else [])+(['design'] if level==4 else [])+['builder','verify']
    if level>=3 or mode=='Thorough': stages+=['review']
    qa_scope=(title+' '+' '.join(k for k in paths if not protected(k))).lower()
    if level>=3 or (level==2 and (mode!='Economy' or re.search('test|workflow|dashboard|feature|ui\\b',qa_scope))) or mode=='Thorough':
        stages+=['qa']
        if re.search(r'frontend|browser|responsive|dashboard|\.tsx|\.html|\.css',text):stages+=['browser']
    return dict(level=list(BUDGET)[level],reasons=reasons or ['standard scoped change'],stages=stages)

def preview_args(name,port='<loopback-port>'):
    if name=='fastapi':return [sys.executable,'-m','uvicorn','main:app','--host','127.0.0.1','--port',port]
    if name=='vite':return ['node','node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',port,'--strictPort']
    raise ValueError('Unsupported preview')

def discover(root,stamp):
    checks={}
    py=sys.executable
    def add(name,args,functional=True):
        checks[name]=dict(argv=args,functional=functional)
    tests=[k for k in stamp if protected(k) and k.endswith('.py')]
    config=' '.join((root/k).read_text('utf8',errors='replace')[:100000] for k in ('pyproject.toml','requirements.txt','setup.cfg') if k in stamp)
    if 'pytest' in config or 'pytest.ini' in stamp or any('unittest' not in (root/k).read_text('utf8',errors='replace')[:50000] for k in tests if Path(k).name.startswith('test')):
        add('pytest',[py,'-m','pytest','-q','-p','no:cacheprovider'])
    elif tests:
        add('unittest',[py,'-m','unittest','discover','-v']+(['-s','tests'] if all(k.startswith('tests/') for k in tests) else []))
    if 'ruff' in config or 'ruff.toml' in stamp:add('ruff',[py,'-m','ruff','check','--no-cache','.'],False)
    if 'package.json' in stamp:
        pkg=json.loads((root/'package.json').read_text('utf-8-sig'))
        scripts=pkg.get('scripts',{})
        npm=shutil.which('npm.cmd' if os.name=='nt' else 'npm') or 'npm'
        for name in ('test','test:unit','test:api','test:db','test:integration','test:e2e','verify','check','lint','typecheck','build','dev','start','preview'):
            if name in scripts:add('npm:'+name,[npm,'run',name],name.startswith('test'))
        deps={**pkg.get('dependencies',{}),**pkg.get('devDependencies',{})}
        for name,entry,args in [('vitest','vitest/vitest.mjs',['run']),('jest','jest/bin/jest.js',['--runInBand']),('browser','@playwright/test/cli.js',['test','--workers=1','--reporter=list']),('typescript','typescript/bin/tsc',['--noEmit']),('eslint','eslint/bin/eslint.js',['.'])]:
            if entry.split('/cli.js')[0] in deps or name in deps:
                add(name,['node','node_modules/'+entry,*args],name not in ('eslint','typescript'))
    if any(re.search(r'\.(test|spec)\.[cm]?js$',k) for k in stamp) and not checks.keys()&{'vitest','jest','browser'}:add('node',['node','--test'])
    for name in ('verify.py','browser_check.py'):
        if name in stamp:add(name,[py,name])
    if 'main.py' in stamp and re.search(r'(?m)^app\s*=\s*(?:fastapi\.)?FastAPI\s*\(', (root/'main.py').read_text('utf8',errors='replace')[:100000]):
        add('fastapi',preview_args('fastapi'),False)
    if 'package.json' in stamp and 'vite' in deps and (root/'node_modules/vite/bin/vite.js').is_file():
        add('vite',preview_args('vite'),False)
    if 'index.html' in stamp:add('static',['vikash','preview'],False)
    return checks

PREVIEW={'fastapi','vite','npm:start','npm:dev','npm:preview','static'}
def outcome(code,log,functional):
    if re.search(r'No module named|not recognized as an internal|Cannot find module|command not found',log,re.I):return 'UNAVAILABLE'
    if re.search(r'Ran 0 tests|No tests (found|ran)|no tests collected|tests 0\b',log,re.I) and code in (0,5):return 'UNTESTED'
    if code:return 'FAIL'
    if re.search(r'skipped=[1-9]|skipped [1-9]|\b[1-9]\d* (skipped|pending|todo|ignored)|\d+ xfailed',log,re.I):return 'SKIPPED'
    if functional and not re.search(r'Ran [1-9]\d* test|pass [1-9]\d*|[1-9]\d* passed|Browser checks passed',log,re.I):return 'PARTIAL'
    return 'PASS'

def verify(root,profile,stop,runner,folder,redact):
    stamp=fingerprint(root)
    checks=discover(root,stamp)
    rows=[]
    for path in stamp:
        if path.endswith('.py'):
            try:compile((root/path).read_bytes(),path,'exec')
            except Exception as exc:rows.append(dict(name=path,status='FAIL',tail=redact(exc)))
    if not rows:
        for name in profile.get('names',[]):
            spec=checks.get(name)
            row=dict(name=name,status='UNAVAILABLE')
            rows.append(row)
            if not spec or name in PREVIEW:continue
            row.update(spec)
            if profile.get('stamp')!=digest(stamp) or profile.get('commands',{}).get(name)!=spec:
                row.update(status='BLOCKED',tail='Inspect current files and trust this revision before executing project code.')
                continue
            folder.mkdir(parents=True,exist_ok=True)
            log=folder/(uuid.uuid4().hex+'.log')
            start=time.time()
            tail=''
            with log.open('x',encoding='utf8') as f:
                def collect(line):
                    nonlocal tail
                    text=redact(line)+'\n'
                    if f.tell()>8_000_000:raise ValueError('Evidence limit exceeded')
                    f.write(text)
                    tail=(tail+text)[-16000:]
                try:
                    code=runner(spec['argv'],root,180,stop,collect)
                    row.update(exit=code,status=outcome(code,tail,spec['functional']))
                except FileNotFoundError:row.update(status='UNAVAILABLE')
                except (ValueError,OSError) as exc:row.update(status='BLOCKED');collect(str(exc))
            row.update(log=str(log),tail=tail[-1300:],seconds=round(time.time()-start,2))
            if stop.is_set():break
    states={r['status'] for r in rows}
    result=next((s for s in ('FAIL','BLOCKED','UNAVAILABLE','SKIPPED','UNTESTED','PARTIAL') if s in states),None)
    if not result:result='PASS' if any(r.get('functional') for r in rows) else 'PARTIAL'
    if fingerprint(root)!=stamp:result='STALE'
    return result,rows,stamp

def tokens(u):
    inp=u.get('input_tokens')
    cached=u.get('cached_input_tokens')
    out=u.get('output_tokens')
    return dict(input=inp,cacheWrite=u.get("cache_creation_input_tokens",u.get("cache_write_tokens")),cached=cached,uncached=max(0,inp-cached) if None not in (inp,cached) else None,
                output=out,reasoning=u.get('reasoning_output_tokens'),total=inp+out if None not in (inp,out) else None)


def signals(root,paths,original=None):
    """Conservative escalation on affected source, including innocently named files."""
    found=set()
    for path in paths:
        f=root/path
        if original and path in original and f.suffix in ('.db','.sqlite','.sqlite3','.sql'):
            found.add('existing storage' if f.exists() else 'destructive')
        if f.suffix not in cm.EXT or not f.is_file() or f.stat().st_size>500000:continue
        source=f.read_text('utf8',errors='replace')
        if re.search(r'(?i)\b(drop\s+(table|column|database)|truncate|delete\s+from|payment|stripe|authenticate|authorization|sensitive|production)\b',source):found.add('destructive or sensitive')
        if re.search(r'(?i)\balter\s+table\b',source):found.add('schema')
        if original and path in original and re.search(r'(?i)create\s+table',source):found.add('existing storage')
        if re.search(r'(?i)\b(sqlite3|sqlalchemy|create table|alter table|foreign key|prisma)\b',source):found.add('database')
        if re.search(r'(?i)\b(oauth2?|permission|authorize|login_required|jwt|password|access_token|os\.chmod)\b',source):found.add('permissions')
        if re.search(r'@\w+\.(get|post|delete|patch|put|route)\(',source):found.add('API')
    return sorted(found)

def inventory(root,g):
    nodes=g['nodes']
    return dict(boundaries=sorted(set(k.split('/')[0] for k in g['manifest']))[:25],
                imports=sorted(set(n['name'] for n in nodes if n['kind']=='import'))[:30],
                contracts=[n['file']+':'+str(n['line'])+' '+n['name'] for n in nodes if n['kind'] in ('endpoint','table')][:30],
                tests=[k for k in g['manifest'] if protected(k)][:25])

def summary(root,g,p):
    stamp=fingerprint(root)
    return dict(**inventory(root,g),fingerprint=digest(stamp),engine=g['engine'],
                verification=list(discover(root,stamp)),conventions=p.get('rules',[])[-10:],
                instructions=[k for k in stamp if k.endswith('AGENTS.md')][:25],
                features=[t['title'] for t in p['tasks'] if t['state']=='Done'][-15:],
                failures=[dict(stage=r['stage'],evidence=r['id']) for r in p.get('executions',[]) if r['status']=='FAIL'][-10:],
                limitations=[n['file'] for n in g['nodes'] if n['kind']=='error'][:15])

