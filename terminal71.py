"""Interactive local client. Only explicit dispatch routes may spend allowance."""
import re, shlex, uuid, threading, subprocess, time
from pathlib import Path
from vikash import cli, show

LOCAL='intel backup help status projects open new link tasks agents history usage budget context memory decisions map tests verify preview changes checkpoint pause resume dashboard config doctor clear exit approve'
AI='discuss plan build review repair explain'
def shell(api,selector=None):
    session=uuid.uuid4().hex
    mode='OPERATE'
    cwd=Path.cwd().resolve()
    pid=None
    closing=threading.Event()
    def pulse():
        if pid:api('presence',id=pid,session=session,mode=mode)
    def heartbeat():
        while not closing.wait(15):
            try:pulse()
            except (ValueError,OSError):pass
    def state():return api('state',id=pid)
    def banner():
        if not pid:
            show('1 Create   2 Link   3 Recent   4 Discuss new idea   5 Dashboard')
            return
        p=state()
        branch='no branch'
        if (Path(p['mapRoot'])/'.git').exists():
            try:branch=subprocess.check_output(['git','branch','--show-current'],cwd=p['mapRoot'],text=True,timeout=3,stderr=subprocess.DEVNULL).strip() or 'detached'
            except (OSError,subprocess.SubprocessError):branch='unavailable'
        show(f"{p['name']}  /  {branch}  /  {p.get('depth','Economy')} {p['mode']}  /  {'busy' if p['busy'] else 'paused' if p['pause'] else 'idle'}")
        show(f"Launches {p['runs']}/{p['limit']}   Budget per task {p.get('budget') or 'risk defaults'}   Subscription remaining unknown")
        for t in p['tasks']:
            if t['state']!='Done':
                show(f"  {t['id']}  {t['workflow']['state']}  {t['title'][:72]}  pending {', '.join(t['workflow']['missing']) or 'owner'}")
        if p.get('memory'):show('Saved  '+' / '.join(k+' '+v['value'][:70] for k,v in list(p['memory'].items())[-3:]))
        if p.get('dialogue'):show('Last discussion  '+p['dialogue'][-1]['answer'][:240])
    def select(key):
        ids=[i for i,n in api('list')['items'] if key in (i,n)]
        if len(ids)!=1:raise ValueError('Use /projects and /open ID')
        return ids[0]
    if selector:pid=select(selector)
    else:
        ids=api('locate',cwd=str(cwd))
        if len(ids)==1:pid=ids[0]
    show('VIKASH  7.2    /help   /exit   |   Studio-managed discussion, each turn uses Codex')
    try:
        import readline
        choices=['/'+x for x in (LOCAL+' '+AI+' operate').split()]
        readline.set_completer_delims(' ')
        readline.set_completer(lambda text,i:next(iter([x for x in choices if x.startswith(text)][i:]),None))
        readline.parse_and_bind('tab: complete')
    except ImportError:pass
    banner()
    pulse()
    threading.Thread(target=heartbeat,daemon=True).start()
    try:
        while True:
            try:
                line=input(f'vikash {mode.lower()} > ').strip()
                if not line:continue
                if not pid:line=dict(zip('12345',['/new','/link','/open','/idea','/dashboard'])).get(line,line)
                start=re.fullmatch(r'(?i)(?:(I (?:like|choose|prefer) (?:option|direction) (?:one|two|three|[123]))[.,! ]+)?start (?:building|development)[.!]?',line)
                if start:line='/build'
                if line.lower() in ('status','show status','show tasks','show usage'):line='/'+line.lower().split()[-1]
                if line.startswith('/'):cmd,_,arg=line[1:].partition(' ')
                elif mode=='DISCUSS':cmd,arg='discuss',line
                else:
                    show('Use /discuss TEXT for a paid turn or /build GOAL to preview a task. /help')
                    continue
                cmd=cmd.lower()
                if cmd=='exit':return
                if cmd=='clear':print('\033[2J\033[H',end='');continue
                if cmd=='help':
                    show('Local   /'+' /'.join(LOCAL.split())+'\nCodex allowance   /'+' /'.join(AI.split())+'\n/resume ID may launch Codex. /operate leaves discussion. /approve ID may advance an authorized queue.')
                    continue
                if cmd in ('open','new','link','idea'):
                    if cmd=='open':
                        if not arg:show(api('list')['items'][:10])
                        pid=select(arg or input('Project ID > '))
                    elif cmd=='link':
                        path=Path((arg or input('Folder > ')).strip('"')).resolve()
                        pid=api('create',name=path.name,path=str(path))
                    else:
                        name=arg or input('Project name > ').strip()
                        if not name:continue
                        pid=api('create',name=name)
                    mode='DISCUSS' if cmd=='idea' else 'OPERATE'
                    pulse();banner();continue
                if cmd in ('backup','dashboard','projects','doctor'):cli([cmd],api);continue
                if cmd=='discuss' and not pid:
                    name=input('Name a managed idea workspace > ').strip()
                    if not name:continue
                    pid=api('create',name=name)
                if not pid:banner();continue
                if cmd=='operate':mode='OPERATE';pulse();continue
                if cmd in ('discuss','explain'):
                    mode='DISCUSS';pulse()
                    if not arg:show('Each message uses one read-only Codex launch. /operate to leave.');continue
                    show('Read-only · uses one Codex launch unless served from cache')
                    request=uuid.uuid4().hex
                    key=api('discuss',id=pid,session=session,text=arg,explain=cmd=='explain',requestId=request)
                    if key!=request:show('Cached explanation · source revision matched')
                    while True:
                        result=api('answer',id=pid,execution=key)
                        if result['status']!='Running':show(result['handoff']);break
                        time.sleep(.5)
                    continue
                if cmd not in (LOCAL+' '+AI).split():raise ValueError('Unknown command. /help')
                mode='BUILD' if cmd in ('build','plan','review','repair') or (cmd=='resume' and arg) else 'OPERATE'
                pulse()
                if cmd=='status':banner();continue
                if cmd=='build' and not arg:
                    arg=api('scope',id=pid,choice=start.group(1) if start else '')
                    show(arg)
                    arg=input('Enter a revised goal or press Enter to preview this scope > ').strip() or arg
                if cmd in ('build','plan') and not arg:raise ValueError('Supply a goal')
                args=[arg] if cmd in ('build','plan') and not arg.startswith('--task ') else shlex.split(arg,posix=False)
                if '--yes' in args or any(x.startswith('--project') for x in args):raise ValueError('Use interactive confirmation and /open')
                if cmd=='approve' and input('Accept and allow previously approved queue to advance? [y/N] ').lower()!='y':continue
                if cmd in ('plan','build') and not arg.startswith('--task '):
                    cli([cmd,'--project',pid,'--',arg],api)
                else:cli([cmd,*args,'--project',pid],api)
            except (ValueError,KeyError,OSError,SystemExit,subprocess.SubprocessError) as e:show(str(e))
    except (EOFError,KeyboardInterrupt):return
    finally:
        closing.set()
        mode='EXIT'
        pulse()
