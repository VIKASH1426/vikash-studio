"""Zero-provider validation entry point. All writes use disposable projects."""
import sys,os,json,subprocess,tempfile,shutil,time,re,statistics,sqlite3,platform
from pathlib import Path
from time import perf_counter as clock

HERE=Path(__file__).resolve().parent
PY=sys.executable
def cli(args,stdin=''):
    result=subprocess.run([str(HERE/'vikash.cmd'),*args] if os.name=='nt' else [PY,str(HERE/'vikash.py'),*args],input=stdin,text=True,capture_output=True,timeout=25)
    if result.returncode:raise RuntimeError(result.stderr[-500:] or result.stdout[-500:])
    return result.stdout

def terminal():
    first=clock()
    output=cli(['--offline','init','--managed','Probe72'])
    second=clock()
    pid=json.loads(output)['project']
    result=cli(['--offline'],f'/open {pid}\n/status\n/intel report\n/history\n/exit\n')
    assert '7.2' in result and 'currentHealth' in result,result[-350:]
    cli(['--offline','decisions','purpose=Restart72','--project',pid])
    assert 'Restart72' in cli(['--offline','decisions','--project',pid])
    return dict(launcher='vikash.cmd',initMs=round((second-first)*1000),registered=shutil.which('vikash'),python=platform.python_version())

def network():
    import vikash
    service=subprocess.Popen([PY,'studio.py','--no-browser'],stdout=subprocess.PIPE,text=True)
    try:
        url=service.stdout.readline().strip()
        assert url.startswith('http://127.0.0.1:')
        start=clock()
        api=vikash.Client(False)
        assert api.url+'/'==url
        elapsed=round((clock()-start)*1000,2)
        pid=api('create',name='Local validation',demo=True)
        api('presence',id=pid,session='b'*32,mode='OPERATE')
        assert 'OPERATE' in api('state',id=pid)['terminals']
        assert pid in cli(['projects'])
        assert 'Local validation' in cli([],f'/open {pid}\n/status\n/exit\n')
        task=api('add',id=pid,title='Check report',role='Lead',deps=[],kind='Build',criteria='local')
        assert api('intel',id=pid,action='symbol',q='report')['hits']
        profile=api('profile',id=pid)
        api('trust',id=pid,names=['unittest'],stamp=profile['stamp'])
        api('test',id=pid,task=task)
        for _ in range(150):
            state=api('state',id=pid)
            if not state['busy']:break
            time.sleep(.1)
        assert state['runs']==0 and next(t for t in state['tasks'] if t['id']==task)['gate']=='Pass'
        api('shutdown')
        assert service.wait(timeout=8)==0
        return dict(dashboardHandshakeMs=elapsed,verified=True)
    finally:
        if service.poll() is None:service.terminate();service.wait(timeout=10)

def bench():
    import studio as s
    result={}
    def measure(fn):
        start=clock()
        value=fn()
        return round((clock()-start)*1000,2),value
    try:
        import psutil
        proc=subprocess.Popen([PY,'vikash.py','--offline'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            time.sleep(1)
            idle=psutil.Process(proc.pid)
            result['idleTerminal']=dict(cpuPercent=idle.cpu_percent(interval=2),rssMiB=round(idle.memory_info().rss/1048576,2))
            proc.communicate('/exit\n',timeout=5)
            assert proc.returncode==0
        finally:
            if proc.poll() is None:proc.terminate();proc.wait()
    except ImportError:result['idleTerminal']='UNAVAILABLE'
    result['cliMs']=[measure(lambda:cli(['--offline','projects']))[0] for _ in range(4)]
    for size in (8,150,1000):
        p=s.create('Bench '+str(size))
        root=Path(p['root'])
        for j in range(size):
            (root/f'module{j}.py').write_text(f'def item{j}():return item{j+1}()\n')
        src=root/'app.py'
        src.write_text('class ExpenseStore:pass\ndef login():return True\ndef dashboard():return login()\ndef incident_history():return dashboard()\ndef session_timeout():return login()')
        def intel(action,q=''):return s.api(dict(op='intel',action=action,id=p['id'],q=q))
        initial,stats=measure(lambda:intel('index'))
        warm,again=measure(lambda:intel('index'))
        assert again['updated']==0
        src.write_text(src.read_text()+'\ndef new_method():return 1')
        incremental,again=measure(lambda:intel('index'))
        assert again['updated']==1
        questions={}
        for q in ['Where is ExpenseStore?','What depends on login?','Why are old incidents appearing in the dashboard?','Add automatic session expiration']:
            ms,hits=measure(lambda:intel('search',q))
            questions[q]=dict(ms=ms,first=[x['name'] for x in hits['hits'][:4]])
        graphMs,_=measure(lambda:intel('architecture'))
        dbMs,_=measure(lambda:[s.get(p['id']) for _ in range(100)])
        profile={}
        task=s.task(p,'Where is ExpenseStore?')
        s.engine.context(p,task,'builder',root,profile)
        if size==8:
            (root/'README.md').write_text('# Storage\\nExpenseStore persists local expenses.\\n# Other\\nUnrelated section. '.replace('\\n','\n'))
            docprofile={}
            s.engine.context(p,task,'builder',root,docprofile)
            result['withDocs']=docprofile['retrieval']
        result[str(size)]=dict(files=stats['files'],initialMs=initial,unchangedMs=warm,oneEditMs=incremental,graphApiMs=graphMs,projectReadMs=dbMs/100,questions=questions,context=profile['retrieval'])
    s.db.close()
    return result

def main(mode):
    if not __debug__:raise SystemExit('Validation requires Python assertions enabled')
    if mode not in ('quick','integration','full','benchmark','live'):raise SystemExit('Use quick, integration, full, benchmark or live')
    if mode=='live':
        print('Plan only. Three authorized launches. Reserve 300,000 raw tokens for planning, no subscription conversion or guarantee..')
        return
    logs=HERE/'.checkpoint'
    logs.mkdir(exist_ok=True)
    result=dict(mode=mode,provider='UNAVAILABLE · disabled for validation',checks={})
    def check(name,fn):
        start=clock()
        try:
            detail=fn()
            status='VERIFIED'
        except Exception as exc:
            detail=type(exc).__name__+' '+str(exc)[:650]
            status='BLOCKED' if '10013' in detail or 'EACCES' in detail else 'FAILED'
        result['checks'][name]=dict(status=status,seconds=round(clock()-start,3),detail=detail)
        print(name,status,detail if status!='VERIFIED' else '',flush=True)
        (HERE/('validation72-'+mode+'.json')).write_text(json.dumps(result,indent=2),'utf8')
    def suite(name,args):
        run=subprocess.run(args,capture_output=True,timeout=360)
        log=(run.stdout+run.stderr).decode('utf8','replace')
        (logs/(name+'-72.log')).write_text(log.replace('\r\n','\n'),'utf8')
        if run.returncode:raise ValueError(log[-600:])
        return log[-230:]
    with tempfile.TemporaryDirectory() as td:
        os.environ.update(VIKASH_HOME=td,VIKASH_PORT='0',VIKASH_INTELLIGENCE='',PYTHONUTF8='1')
        if mode=='benchmark':check('benchmark',bench)
        else:
            check('terminal',terminal)
            check('journeys',lambda:suite('journeys',[PY,'journeys72.py']+(['Journeys.test_5_isolation','Journeys.test_7_zero','Journeys.test_cache','Journeys.test_schema'] if mode=='quick' else [])))
            if mode=='full':check('regression',lambda:suite('regression',[PY,'verify.py']))
            if mode!='quick':
                check('loopback',network)
                check('nodeHttp',lambda:suite('nodeHttp',['node','ui-check.mjs',PY]))
                check('nodePipe',lambda:suite('nodePipe',['node','ui-check.mjs',PY,'--pipe']))
                check('chromium',lambda:suite('chromium',['node','browser7.mjs',PY]))
                check('browserHttp',lambda:suite('browserHttp',[PY,'browser_check.py']))
    raise SystemExit(int(any(x['status']!='VERIFIED' for x in result['checks'].values())))

if __name__=='__main__':main(sys.argv[1] if len(sys.argv)>1 else 'quick')
