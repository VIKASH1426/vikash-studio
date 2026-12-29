"""Vikash Studio terminal client. Keeps the user's working directory."""
import argparse, json, os, re, shutil, subprocess, sys, time, webbrowser
from pathlib import Path
from http.client import HTTPConnection
import harness as h

HERE=Path(__file__).resolve().parent
DATA=Path(os.environ.get('VIKASH_HOME',Path.home()/'VikashStudio6')).resolve()
COMMANDS='intel selftest backup changes tests tasks context decisions init link projects open plan build task next status agents verify preview review repair approve reject pause resume checkpoint history usage budget map memory dashboard doctor config help chat start inspect rebuild discover integrate hook shutdown'.split()

class Offline:
    # One process owns the exact same lease and API as the background server.
    def __init__(self):
        import studio
        self.studio=studio
        self.lease=studio.claim_server()
        studio.recover()
    def __call__(self,op,**kw):
        if op in ('discuss','run','continue','repair','review','rebuild','queue','preview','accept'):
            raise ValueError('This action requires the running service')
        with self.studio.lock:return self.studio.api(dict(op=op,client='cli',**kw))
    def close(self):
        s=self.studio
        with s.lock:
            if s.active:s.active['stop'].set()
        while s.active:time.sleep(.1)
        s.db.close()
        self.lease.close()

class Client:
    def __init__(self,start=True):
        portfile=DATA/'v7.port'
        child=None
        for attempt in range(60):
            try:
                port=int(portfile.read_text()) if portfile.exists() else int(os.getenv('VIKASH_PORT','4786'))
                self.url='http://127.0.0.1:'+str(port)
                self.port=port
                html=self.request()
                match=re.search(r'<script nonce="([a-f0-9]{48})">',html)
                if not match:raise ValueError('Port occupied by another application')
                self.nonce=match[1]
                if self('identity')!=h.digest(str(DATA)):raise ValueError('Different Studio data directory')
                if self('list').get('minor')!=2:raise RuntimeError('Close the older Studio normally before starting 7.2')
                return
            except (OSError,ValueError) as exc:
                if not start:raise
                if isinstance(exc,PermissionError):raise
                if not attempt:
                    flags=(subprocess.CREATE_NEW_PROCESS_GROUP|subprocess.CREATE_NO_WINDOW) if os.name=='nt' else 0
                    child=subprocess.Popen([sys.executable,str(HERE/'studio.py'),'--no-browser'],cwd=HERE,
                        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=flags,start_new_session=os.name!='nt')
                if attempt>10 and child.poll() is not None:break
                time.sleep(.12)
        raise ValueError('Cannot reach Studio 7. Close an older Studio normally, check VIKASH_HOME and port, or run python studio.py --no-browser for diagnostics.')
    def request(self,data=None):
        conn=HTTPConnection('127.0.0.1',self.port,timeout=200 if data else 3)
        try:
            if data:conn.request('POST','/api',json.dumps(data),{'Origin':self.url,'X-Studio':self.nonce,'Content-Type':'application/json'})
            else:conn.request('GET','/')
            r=conn.getresponse()
            raw=r.read().decode()
            if not data:return raw
            result=json.loads(raw)
            if r.status!=200:raise ValueError(result.get('error','Studio request refused'))
            return result
        finally:conn.close()
    def __call__(self,op,**kw):return self.request(dict(op=op,client='cli',**kw))

def show(obj):
    print(json.dumps(obj,indent=2,ensure_ascii=True) if not isinstance(obj,str) else obj,flush=True)

def integrate(root):
    if root!=Path.cwd().resolve():raise ValueError('Run integrate from the exact project root')
    folder=root/'.codex'
    if folder.resolve()!=folder:raise ValueError('Linked configuration directory refused')
    folder.mkdir(exist_ok=True)
    path=folder/'hooks.json'
    command=subprocess.list2cmdline([sys.executable,str(HERE/'vikash.py'),'hook'])
    hooks={name:[dict(hooks=[dict(type='command',command=command)])] for name in ('SessionStart','Stop','SessionEnd','Interrupt')}
    with path.open('x',encoding='utf8') as fp:json.dump(dict(hooks=hooks),fp,indent=2)
    show('Created '+str(path)+'. Review and trust hooks inside Codex. Existing instructions untouched.')

def cli(argv=None,client=None):
    parser=argparse.ArgumentParser(allow_abbrev=False,prog='vikash',description='Local Studio 7. AI actions use your Codex allowance. See docs/TERMINAL-GUIDE.md.')
    parser.add_argument('command',choices=COMMANDS,nargs='?',default='chat')
    parser.add_argument('text',nargs='*')
    for flag in ('project','task','criteria','role','trust','depth','mode','model','ack','request','level'):
        parser.add_argument('--'+flag)
    for flag in ('limit','minutes','tokens','target','warning'):parser.add_argument('--'+flag,type=int)
    for flag in ('breakdown','agents','documents','context','compare','yes','wait','managed','expand','offline'):parser.add_argument('--'+flag,action='store_true')
    args=parser.parse_intermixed_args(argv)
    c=args.command
    text=' '.join(args.text)
    cwd=Path.cwd().resolve()
    if c=='help':return parser.print_help()
    if c=='doctor':
        show(dict(python=sys.executable,version=sys.version.split()[0],data=str(DATA),studio=str(HERE),
                  tools={k:shutil.which(k) for k in ('git','node','codex','graphify','code','vikash')}))
        try:show((client or Client(False))('provider'))
        except (ValueError,OSError) as exc:show('Dashboard unavailable: '+str(exc))
        return
    if os.getenv('VIKASH_WORKER'):
        if c=='hook':return
        raise ValueError('A managed worker cannot dispatch Studio commands')
    if c=='selftest':
        import subprocess
        raise SystemExit(subprocess.call([sys.executable,str(HERE/'validate72.py'),text or 'quick'],cwd=HERE))
    if args.offline and client is None:
        if c not in 'intel backup chat start context changes tests tasks decisions status init link projects history agents usage map memory verify discover task checkpoint config budget'.split():
            raise ValueError('Use --offline only for maintenance, discovery and tests')
        local=Offline()
        try:return cli([a for a in (argv or sys.argv[1:]) if a!='--offline'],local)
        finally:local.close()
    if c=='hook':
        event=json.loads(sys.stdin.read(1000000))
        return (client or Client(False))('observe',cwd=event['cwd'],event=event['hook_event_name'],session=h.digest(event.get('session_id',''))[:16])
    if c=='shutdown':
        if args.yes or input('Stop the idle Studio service and its preview? [y/N] ').lower()=='y':
            return show((client or Client(False))('shutdown'))
        return
    if c in ('chat','start'):
        from terminal71 import shell
        if client:return shell(client,args.project)
        try:service=Client()
        except PermissionError:
            show('Loopback denied. Offline maintenance only.')
            service=Offline()
        try:return shell(service,args.project)
        finally:
            if isinstance(service,Offline):service.close()
    api=client or Client()
    if c=='backup':return show(api('backup'))
    if c=='dashboard':
        if not hasattr(api,'url'):raise ValueError('Dashboard requires a loopback connection')
        show(api.url)
        webbrowser.open(api.url)
        return
    if c in ('init','link'):
        folder=Path(text or '.').resolve() if c=='link' else cwd
        managed=c=='init' and args.managed
        name=text if managed and text else folder.name
        if c=='init' and not managed and text:raise ValueError('Use init in an empty folder or init --managed NAME')
        pid=api('create',name=name,path='' if managed else str(folder),empty=c=='init' and not managed)
        show(dict(project=pid,root=api('state',id=pid)['root']))
        return
    items=api('list')['items']
    if c=='projects':return show(items)
    selector=args.project or (text if c=='open' else None)
    matches=[i for i,n in items if selector in (i,n)] if selector else api('locate',cwd=str(cwd))
    if len(matches)!=1:raise ValueError('Select one project with --project ID, or use init / link here')
    pid=matches[0]
    def call(op,**kw):return api(op,id=pid,**kw)
    if c=='intel':
        action,_,q=text.partition(' ')
        return show(call('intel',action=action or 'knowledge',q=q,file=q if action=='schema' else ''))
    p=call('state')
    root=Path(p['mapRoot'])
    if c=='open':
        show(str(root));webbrowser.open(api.url+'/#'+pid);return
    if c=='integrate':
        if not args.yes:raise ValueError('Use --yes to create project .codex/hooks.json. Never overwrites a file.')
        return integrate(Path(p['root']))
    if c=='changes':return show(call('changes'))
    if c=='tests':return show(call('profile'))
    if c=='tasks':c='status'
    if c=='status':return show(dict(project=pid,root=str(root),paused=p['pause'],starts=[p['runs'],p['limit']],tasks=[{k:t.get(k) for k in ('id','title','state','stage','gate','risk','budget','workflow')} for t in p['tasks']]))
    if c=='map':
        g=call('cached')
        return show(dict(engine=g['engine'],nodes=len(g['nodes']),edges=len(g['links']),matches=[str(n['file'])+':'+str(n['line'])+' '+n['name'] for n in g['nodes'] if text.lower() in (n['name']+' '+n['file']).lower()][:50]))
    if c=='decisions':return show(call('decisions',text=text))
    if c=='memory':return show(call('note',text=text) if text else dict(decisions=p.get('memory',{}),notes=p['notes'],rules=p.get('rules',[]),inventory=call('summary')))
    if c in ('config','budget'):
        if args.warning is not None or args.depth or args.tokens is not None or args.target is not None:call('policy',warning=args.warning if args.warning is not None else p.get('warning',70),target=args.target,level=args.level,depth=args.depth or p.get('depth','Economy'),budget=p.get('budget',0) if args.tokens is None else args.tokens)
        if any(getattr(args,k)!=None for k in ('limit','minutes','mode','model')):
            call('settings',**{k:getattr(args,k,None) if getattr(args,k,None)!=None else p[k] for k in ('limit','minutes','mode','model','tests')})
        p=call('state')
        return show({**{k:p.get(k) for k in ('mode','limit','minutes','model','runs','tests')},'depth':p.get('depth','Economy'),'budget':p.get('budget') or h.BUDGET,'remainingByTask':{t['id']:max(0,t['budget']['limit']-t['budget']['reported']) for t in p['tasks'] if t['state']!='Done'}})
    if c in ('usage','history','agents','context'):
        import metrics71
        if args.documents:return show(dict(estimate='4 characters/token, inventory only',files=call('documents')))
        rows=[x for x in call('history') if not args.task or x['task']==args.task] if c=='history' else call('usage71',task=args.task)
        if c=='context' or args.context:return show(dict(targets={**metrics71.TARGETS,**p.get('targets',{})},entries=[{k:r.get(k) for k in ('id','task','stage','characters','contextDelta','deltaBasis','contextProfile','handoffEstimate','toolChars','repeatReads','historyChars','omittedChars','changedFileEstimates')} for r in rows]))
        if args.agents:return show(metrics71.summary(rows)['agents'])
        if args.compare:return show({k:metrics71.totals([r for r in rows if r['task']==k]) for k in sorted(set(r['task'] for r in rows))})
        if args.breakdown:return show(metrics71.summary(rows))
        if c=='history':return show([{k:v for k,v in x.items() if k!='context'} for x in rows])
        return show([{k:r.get(k) for k in ('id','parent','session','task','attempt','repair','agent','role','stage','reason','type','status','model','modelSource','completedTurns','tokens','characters','contextDelta','started','finished')} for r in rows])
    if c=='pause':return show(call('stop'))
    if c=='resume' and not (args.task or text):
        show('Unpause scheduling only. No model launch.')
        return show(call('resume'))
    if c in ('discover','verify','preview'):
        profile=call('profile')
        options=profile['options']
        if c=='discover':return show(profile)
        if c=='preview':
            if text=='stop':return show(call('preview',stop=True))
            name=text or 'static'
            if name not in h.PREVIEW or name not in options:raise ValueError('Choose a detected preview from vikash discover')
            if name not in ('static','fastapi','vite'):raise ValueError('Choose static, fastapi or vite. Arbitrary npm servers are not enabled.')
            if name!='static':
                show(options[name]['argv'])
                if not args.yes and input('Start this trusted project with user permissions for up to one hour? [y/N] ').lower()!='y':return
            url=call('preview',name=name,stamp=profile['stamp']);show(url)
            if name=='static':webbrowser.open(url)
            else:show('Server requested. Wait for startup before opening this address.')
            return
        if args.trust:
            names=args.trust.split(',')
            show({n:options.get(n) for n in names})
            if not args.yes and input('Execute this revision with your user permissions? [y/N] ').lower()!='y':return
            call('trust',names=names,stamp=profile['stamp'])
    def add(kind,title):
        return call('add',title=title,role=args.role or 'Lead',kind=kind,criteria=args.criteria or '',deps=[])
    if c=='task':return show(add('Build',text))
    if c in ('build','plan','inspect') and text:
        tid=add(c.title(),text)
        p=call('state')
    else:tid=args.task or text
    if c=='next':
        choices=[t for t in p['tasks'] if t['ready'] and t['state']=='Backlog']
        choices.sort(key=lambda t:['High','Normal','Low'].index(t.get('priority','Normal')))
    elif c=='verify' and not tid:
        choices=[t for t in reversed(p['tasks']) if t['kind']=='Build' and t['state']!='Done']
        if not choices:
            tid=add('Build','Verify workspace')
            choices=[t for t in call('state')['tasks'] if t['id']==tid]
    else:choices=[t for t in p['tasks'] if t['id']==tid]
    if not choices:raise ValueError('Select a task with --task ID or check vikash status')
    t=choices[0];tid=t['id']
    if c=='approve':return show(call('accept',task=tid,evidence=args.criteria or '',expand=args.expand))
    if c=='reject':return show(call('feedback',task=tid,text=args.criteria or 'Rejected by owner'))
    if c=='checkpoint':return show(call('checkpoint',task=tid))
    op={'verify':'test','resume':'continue','next':'run','plan':'run','build':'run','inspect':'run'}.get(c,c)
    if op!='test':
        show(dict(action=op,task=tid,goal=t['title'],route=t.get('risk'),budget=t.get('budget'),forecast=call('forecast',task=tid,action=op)))
        mechanical=op=='continue' and t.get('checkpoint',{}).get('remaining')==['verify']
        show('Local verification only.' if mechanical else 'Codex launch may consume allowance.')
        if not args.yes and input(('Run trusted checks? [y/N] ' if mechanical else 'Authorize Codex usage? [y/N] ')).lower()!='y':return
    call(op,task=tid,requestId=args.request,ack=args.ack,defect=args.criteria)
    show('Submitted '+tid)
    if args.wait or op=='test':
        last=None
        while True:
            t=next(t for t in call('state')['tasks'] if t['id']==tid)
            current=(t['state'],t.get('stage'),t.get('activeAgent'))
            if current!=last:
                show(' · '.join(str(x) for x in current if x));last=current
            if t['state'] not in ('Running','Testing'):break
            time.sleep(.35)
        show({k:t.get(k) for k in ('state','gate','result','report','budget')})
        if t['state']!='Review' or (op=='test' and t['gate']!='Pass'):raise ValueError('Inspect evidence before proceeding')
if __name__=='__main__':
    try:cli()
    except (RuntimeError,ValueError,OSError,KeyError,EOFError,subprocess.SubprocessError) as exc:
        if sys.argv[1:2]!=['hook']:print(str(exc),file=sys.stderr)
        sys.exit(1)

