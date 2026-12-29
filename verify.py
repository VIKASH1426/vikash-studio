import tempfile,os,unittest,time,threading,urllib.request as u,json,shutil,sys
from pathlib import Path
from unittest.mock import patch
tmp=tempfile.TemporaryDirectory()
os.environ.pop('VIKASH_INTELLIGENCE',None)
os.environ['VIKASH_HOME']=str(Path(tmp.name)/'state')
import studio as s
def wait():
    for _ in range(150):
        with s.lock:
            if not s.active:return
        time.sleep(.05)
    raise TimeoutError()
class Suite(unittest.TestCase):
    def setUp(self):
        self.p=s.create('Example',demo=True)
        self.root=Path(self.p['root'])
        self.t=s.task(self.p,'Resolve incident')
        s.save(self.p)
    def api(self,op,**kw):
        with s.lock:return s.api(dict(op=op,id=self.p['id'],task=self.t['id'],**kw))
    def test_graph(self):
        g=self.api('cached')
        self.assertTrue(any(g['nodes'][i]['name']=='report' and g['nodes'][j]['name']=='validate' for i,j,r in g['links']))
        (self.root/'new.ts').write_text('export function added() {}')
        self.assertIn('added',[n['name'] for n in self.api('cached')['nodes']])
        self.assertIn('Resolve',self.api('prompt'))
    def test_gate(self):
        self.api('test');wait()
        self.assertEqual(self.api('state')['tasks'][0]['gate'],'Pass')
        (self.root/'incident.py').write_text('error (')
        with self.assertRaises(ValueError):self.api('accept')
        self.api('test');wait()
        self.assertEqual(self.api('state')['tasks'][0]['gate'],'Fail')
    def test_dep(self):
        t=s.task(self.p,'two',deps=[self.t['id']])
        self.assertFalse(s.ready(self.p,t))
        self.t['state']='Done'
        self.assertTrue(s.ready(self.p,t))
        with self.assertRaises(ValueError):s.task(self.p,'bad',deps=['404'])
    def test_isolation(self):
        self.api('note',text='private note')
        other=s.create('Other')
        self.assertNotIn('private note',json.dumps(other))
        self.assertEqual(s.scan(other)['nodes'],[])
    def test_schedule_cycle_and_role(self):
        second=s.task(self.p,'Next',deps=[self.t['id']])
        s.save(self.p)
        with self.assertRaisesRegex(ValueError,'cycle'):
            self.api('schedule',deps=[second['id']],priority='High',role='Mira')
        self.api('schedule',deps=[],priority='High',role='Mira')
        edited=self.api('state')['tasks'][0]
        self.assertEqual((edited['priority'],edited['role']),('High','Mira'))
    def test_sample_refuses_linked_path(self):
        with self.assertRaisesRegex(ValueError,'sample'):
            s.create('Invalid sample',str(self.root),True)
    def test_linked_projects_with_same_symbol(self):
        with tempfile.TemporaryDirectory() as directory:
            for name in ['Blue','Green']:
                root=Path(directory)/name
                root.mkdir()
                (root/'feature.py').write_text(f'def locate(): return "{name}"')
                project=s.api(dict(op='create',name=name,path=str(root)))
                graph=s.api(dict(op='cached',id=project))
                self.assertEqual([n['name'] for n in graph['nodes']],['locate'])
                if name=='Blue':first=project
            self.assertIn('Blue',s.api(dict(op='source',id=first,index=0)))
            self.assertIn('Green',s.api(dict(op='source',id=project,index=0)))
            with self.assertRaisesRegex(ValueError,'Already linked'):
                s.api(dict(op='create',name='Duplicate',path=str(root)))
    def test_restore(self):
        self.t['state']='Running';s.save(self.p);s.recover()
        self.assertEqual(self.api('state')['tasks'][0]['state'],'Interrupted')
    def test_usage(self):
        self.p['runs']=1;s.save(self.p)
        with self.assertRaises(ValueError):self.api('run')
    def test_worktree(self):
        if not shutil.which('git'):self.skipTest('Git unavailable')
        git=lambda *a:s.git(self.root,*a)
        git('init');git('add','.')
        git('-c','user.name=Studio','-c','user.email=local@example.invalid','commit','-m','fixture')
        self.p['linked']=True
        w=s.prepare(self.p,self.t)
        (w/'incident.py').write_text('changed')
        self.assertIn(0,s.changed_symbols(w,[dict(file='incident.py',line=1,end=4)]))
        self.assertFalse(git('status','--porcelain'))
        self.assertIn('def report',(self.root/'incident.py').read_text())
        inspect=s.task(self.p,'Inspect edits',kind='Inspect')
        self.assertEqual(s.prepare(self.p,inspect),w)
    def test_adapter_fixture(self):
        original=s.command
        def fake(cmd,root,seconds,stop,consume,stdin=None):
            if 'exec' not in cmd:return original(cmd,root,seconds,stop,consume)
            self.assertIn('Resolve incident',stdin.read().decode())
            consume(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'fixture'}}))
            consume(json.dumps({'type':'turn.completed','usage':{'input_tokens':40}}))
            return 0
        with patch.object(s,'simulation',s.engine.codex),patch.object(s,'provider_status',return_value={'authentication':'ChatGPT'}),patch.object(s,'command',fake),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('run');wait()
        a=self.api('state')
        self.assertEqual(a['tasks'][0]['result'],'fixture')
        self.assertEqual(a['executions'][0]['type'],'simulation')
        self.assertEqual(a['usage'][0][1]['input_tokens'],40)
        self.assertEqual(a['tasks'][0]['gate'],'Pending')
        self.api('test');wait()
        self.api('accept')
    def test_batch(self):
        r=self.api('batch')
        self.assertEqual(r['files'],2)
        self.assertGreater(r['symbols'],1)
    def test_skipped_suite(self):
        (self.root/'test_incident.py').write_text("import unittest\nclass TestSkip(unittest.TestCase):\n @unittest.skip('offline')\n def test_example(self): pass")
        self.api('test');wait()
        self.assertEqual(self.api('state')['tasks'][0]['gate'],'Partial')
    def test_duplicate_instance(self):
        with s.claim_server():
            with self.assertRaisesRegex(SystemExit,'Another Studio'):
                s.claim_server()
    def test_idempotent_gate(self):
        key='repeat-request-for-one-gate'
        self.api('test',requestId=key);wait()
        self.api('test',requestId=key)
        self.assertFalse(s.active)
        self.assertEqual(s.db.execute('select state from jobs where id=?',(key,)).fetchone(),('Review',))
        with self.assertRaisesRegex(ValueError,'different action'):
            self.api('run',requestId=key)
    def test_http(self):
        with s.ThreadingHTTPServer(('127.0.0.1',0),s.Handler) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            url='http://127.0.0.1:'+str(server.server_port)
            try:
                self.assertIn(s.nonce,u.urlopen(url).read().decode())
                with self.assertRaises(u.HTTPError):u.urlopen(url+'/api',b'{}')
                req=u.Request(url+'/api',b'{"op":"list"}',{'X-Studio':s.nonce,'Origin':url})
                self.assertTrue(json.load(u.urlopen(req))['items'])
            finally:server.shutdown()
    def test_cancel(self):
        st=threading.Event()
        threading.Timer(.2,st.set).start()
        with self.assertRaisesRegex(ValueError,'Cancelled'):s.command([sys.executable,'-c','import time;time.sleep(10)'],self.root,5,st,print)
    def simulate(self,p=None):
        def adapter(project,t,stage,root,stop,entry):
            entry.update(tokens=s.h.tokens(dict(input_tokens=80,cached_input_tokens=60,output_tokens=20)),raw=dict(input_tokens=80,output_tokens=20))
            if stage in ('review','qa','browser'):return 'PASS\nSimulated evidence'
            return 'Simulation '+stage
        return patch.object(s,'simulation',adapter)
    def test_sequential_high_risk(self):
        self.p.update(limit=10)
        self.t['title']='SQLite permissions'
        s.save(self.p)
        with self.simulate(),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('run');wait()
        state=self.api('state')
        history=state['executions']
        self.assertEqual([r['stage'] for r in history],['architecture','design','builder','verify','review','qa'])
        self.assertEqual(len(set(r['id'] for r in history)),6)
        self.assertEqual(history[-1]['parent'],history[-2]['id'])
        self.assertEqual(history[-1]['tokens']['uncached'],20)
        self.assertEqual(state['tasks'][0]['budget']['reported'],500)
        self.assertNotIn('Simulation builder',self.api('history',withContext=True)[-1]['context'])
        with self.assertRaises(ValueError):self.api('accept',evidence='manual')
        self.api('test');wait()
        with self.assertRaisesRegex(ValueError,'written'):self.api('accept')
        self.api('accept',evidence='Fixture signoff')
        self.assertEqual(self.api('history')[-1]['type'],'human')
    def test_cap_resume(self):
        self.t['title']='Build API platform'
        self.p['budget']=100
        self.p['limit']=5
        s.save(self.p)
        with self.simulate(),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('run');wait()
            t=self.api('state')['tasks'][0]
            self.assertEqual(t['state'],'Blocked')
            self.assertEqual(t['checkpoint']['next'],'builder')
            self.assertTrue(t['budgetCheckpoint'])
            self.api('policy',depth='Balanced',budget=500)
            self.api('continue');wait()
            self.assertEqual([r['stage'] for r in self.api('history')].count('architecture'),1)
            with self.assertRaisesRegex(ValueError,'rebuild'):self.api('run')
    def test_repair_bound(self):
        self.p['limit']=5;s.save(self.p)
        with self.simulate(),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('repair',defect='incorrect label');wait()
            self.assertIn('incorrect label',self.api('history',withContext=True)[0]['context'])
            with self.assertRaisesRegex(ValueError,'cap'):self.api('repair',defect='incorrect label')
    def test_discovery_trust(self):
        profile=self.api('profile')
        self.assertIn('unittest',profile['options'])
        self.api('trust',names=['unittest'],stamp=profile['stamp'])
        self.api('test');wait()
        row=self.api('history')[-1]['tests'][0]
        self.assertTrue(Path(row['log']).is_file())
        self.assertEqual(row['status'],'PASS')
        (self.root/'requirements.txt').write_text('ruff')
        self.assertEqual(self.api('state')['tasks'][0]['gate'],'STALE')
        self.api('test');wait()
        self.assertEqual(self.api('state')['tasks'][0]['gate'],'BLOCKED')
        with self.assertRaises(ValueError):self.api('trust',names=['ruff'],stamp=profile['stamp'])
    def test_discover_js(self):
        (self.root/'package.json').write_text(json.dumps(dict(scripts={'test':'do not execute','lint':'test'},devDependencies={k:'1' for k in ('vitest','jest','typescript','eslint','@playwright/test')})))
        profile=self.api('profile')
        self.assertTrue({'vitest','jest','browser','npm:test','typescript','eslint'}<=profile['options'].keys())
        with self.assertRaises(ValueError):self.api('trust',names=['npm:unknown'],stamp=profile['stamp'])
    def test_classification_and_outcomes(self):
        h=s.h
        self.assertEqual(h.risk('typo')['level'],'TRIVIAL')
        self.assertEqual(h.risk('typo',['migrations/a.sql'])['level'],'HIGH')
        self.assertEqual(h.risk('css')['level'],'LOW')
        self.assertIn('review',h.risk('typo',mode='Thorough')['stages'])
        self.assertEqual(h.outcome(0,'Ran 0 tests',True),'UNTESTED')
        self.assertEqual(h.outcome(0,'1 passed, 1 skipped',True),'SKIPPED')
        self.assertEqual(h.outcome(1,'No module named pytest',True),'UNAVAILABLE')
        self.assertEqual(h.outcome(0,'done',True),'PARTIAL')
        self.assertIsNone(h.tokens({'input_tokens':100})['total'])
    def test_git_preflight(self):
        self.p['linked']=True
        with self.assertRaisesRegex(ValueError,'git init'):s.prepare(self.p,self.t)
        s.git(self.root,'init')
        with self.assertRaisesRegex(ValueError,'Unborn'):s.prepare(self.p,self.t)
        s.git(self.root,'add','.')
        s.git(self.root,'-c','user.name=Fixture','-c','user.email=f@example.invalid','commit','-m','baseline')
        (self.root/'draft.md').write_text('Owner')
        with self.assertRaisesRegex(ValueError,'clean Git'):s.prepare(self.p,self.t)
        self.assertEqual((self.root/'draft.md').read_text(),'Owner')
    def test_checkpoint_integrity(self):
        self.api('checkpoint')
        task=s.find(s.get(self.p['id']),self.t['id'])
        self.assertTrue(s.engine.valid(task,self.root))
        (self.root/'AGENTS.md').write_text('Instructions')
        self.assertFalse(s.engine.valid(task,self.root))
    def test_cli_shared_engine(self):
        import vikash,contextlib,io
        def local(op,**kw):
            with s.lock:return s.api(dict(op=op,**kw))
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            for cmd in (['status'],['map','incident'],['config','--depth','Balanced'],['verify','--trust','unittest','--yes'],['history'],['usage']):
                vikash.cli(cmd+['--project',self.p['id']],local)
        self.assertIn('Ran 2 tests',output.getvalue())
        self.assertEqual(self.api('state')['depth'],'Balanced')
        self.assertEqual(self.api('state')['tasks'][0]['gate'],'Pass')
        self.assertEqual(local('locate',cwd=str(self.root)),[self.p['id']])
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            vikash.cli(['task',self.t['title'],'--project',self.p['id']],local)
    def test_onboard(self):
        with tempfile.TemporaryDirectory() as d:
            pid=s.api(dict(op='create',name='Empty',path=d,empty=True))
            self.assertFalse(s.get(pid)['linked'])
            (Path(d)/'owner.txt').write_text('human')
            with self.assertRaisesRegex(ValueError,'empty'):s.api(dict(op='create',name='Again',path=d,empty=True))
            self.assertEqual((Path(d)/'owner.txt').read_text(),'human')
    def test_context_incremental(self):
        (self.root/'routes.py').write_text('import os\n@app.get("/report")\ndef summary():return report("hi")\n')
        self.t['title']='report summary'
        prompt=s.engine.context(self.p,self.t,'builder',self.root)
        self.assertIn('def summary',prompt)
        self.assertIn('endpoint',[n['kind'] for n in self.api('cached')['nodes']])
        (self.root/'routes.py').write_text('def newer():return 1')
        self.assertNotIn('def summary',s.engine.context(self.p,self.t,'builder',self.root))
    def test_node_real(self):
        if not shutil.which('node'):self.skipTest('Node unavailable')
        (self.root/'smoke.test.js').write_text("const test=require('node:test');test('math',()=>require('node:assert').equal(1+1,2))")
        profile=self.api('profile')
        self.api('trust',stamp=profile['stamp'],names=['node'])
        self.api('test');wait()
        record=self.api('history')[-1]['tests'][0]
        self.assertEqual(record['status'],'PASS',record)
    def test_interrupted_approval_invalid(self):
        self.t.update(state='Running',job='fixture')
        self.p['executions']=[dict(status='Running',id='broken')]
        s.save(self.p)
        s.recover()
        self.assertEqual(self.api('history')[0]['status'],'Interrupted')
        with self.assertRaises(ValueError):self.api('continue')
    def test_dynamic_preview_trust(self):
        (self.root/'main.py').write_text('app = FastAPI()')
        profile=self.api('profile')
        self.assertIn('fastapi',profile['options'])
        with self.assertRaises(ValueError):self.api('preview',name='fastapi',stamp='wrong')
        def fake(argv,root,seconds,stop,collect):
            self.assertIn('127.0.0.1',argv)
            stop.wait(4)
            return 0
        with patch.object(s,'command',fake):
            try:self.assertTrue(self.api('preview',name='fastapi',stamp=profile['stamp']).startswith('http://127.0.0.1:'))
            finally:self.api('preview',stop=True)
        self.assertEqual(self.api('state')['runs'],0)
    def test_static_preview(self):
        import preview7
        (self.root/'index.html').write_text('ok')
        self.assertEqual(preview7.asset(self.root,'index.html').read_text(),'ok')
        for path in ('../studio.db','.env','incident.py'):
            with self.assertRaises(ValueError):preview7.asset(self.root,path)
        try:self.assertTrue(self.api('preview').startswith('http://127.0.0.1:'))
        finally:self.api('preview',stop=True)
    def test_legacy_backup(self):
        old=s.get(self.p['id'])
        old['tasks'][0].pop('risk')
        old['notes']=['Preserve']
        s.save(old)
        s.recover()
        self.assertEqual(s.get(old['id']),old)
        with s.sqlite3.connect(':memory:') as restored:
            s.db.backup(restored)
            self.assertEqual(json.loads(restored.execute('SELECT value FROM projects WHERE id=?',(old['id'],)).fetchone()[0]),old)
        restored.close()


    def test_http_handler_offline(self):
        import io,types
        def request(raw):
            output=io.BytesIO()
            sock=types.SimpleNamespace(makefile=lambda *a:io.BytesIO(raw),sendall=output.write,settimeout=lambda *a:None)
            s.Handler(sock,('127.0.0.1',1),types.SimpleNamespace(server_port=4786))
            return output.getvalue()
        host=b'Host: 127.0.0.1:4786\r\n'
        self.assertIn(s.nonce.encode(),request(b'GET / HTTP/1.0\r\n'+host+b'\r\n'))
        body=b'{"op":"list"}'
        raw=b'POST /api HTTP/1.0\r\n'+host+b'Content-Length: '+str(len(body)).encode()+b'\r\nOrigin: http://127.0.0.1:4786\r\nX-Studio: '
        self.assertIn(b'403',request(raw+b'invalid\r\n\r\n'+body))
        self.assertIn(b'"version": 7',request(raw+s.nonce.encode()+b'\r\n\r\n'+body))
    def test_escalation_resume_never_rebuilds(self):
        calls=[]
        def fake(project,t,stage,root,stop,entry):
            calls.append(stage)
            if stage=='builder':(root/'feature.py').write_text('import sqlite3\n# DROP TABLE accounts')
            return 'PASS\nSimulated evidence'
        with patch.object(s,'simulation',fake),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('run');wait()
            task=self.api('state')['tasks'][0]
            self.assertEqual(task['risk']['level'],'HIGH')
            self.assertNotIn('builder',task['checkpoint']['remaining'])
            self.api('settings',limit=10,mode='L2',minutes=1,tests='unittest',model='')
            self.api('continue');wait()
            self.assertEqual(calls,['builder','architecture','design','review','qa'])
    def test_manual_after_cap(self):
        calls=[]
        def fake(p,t,stage,root,stop,entry):
            calls.append(stage)
            if stage=='builder':(root/'expenses.py').write_text('import sqlite3\n# authorization')
            return 'PASS\nEvidence'
        with patch.object(s,'simulation',fake):
            self.api('run');wait()
            self.assertEqual(self.api('state')['tasks'][0]['stage'],'architecture')
            self.api('test');wait()
            t=self.api('state')['tasks'][0]
            self.assertEqual((t['gate'],t['state'],t['checkpoint']['next']),('Pass','Blocked','architecture'))
            with self.assertRaises(ValueError):self.api('accept',evidence='ok')
            legacy=s.get(self.p['id'])
            record=legacy['tasks'][0]
            record.update(state='Review',stage='verify')
            record['checkpoint'].update(next='done',remaining=[])
            for row in legacy['executions']:row.pop('goal',None)
            s.save(legacy)
            self.assertEqual(self.api('state')['tasks'][0]['checkpoint']['remaining'],['architecture','design','review','qa'])
            with self.assertRaises(ValueError):self.api('accept',evidence='legacy')
            self.api('settings',limit=10,mode='L2',minutes=1,tests='unittest',model='')
            self.api('continue');wait()
            self.assertEqual(calls,['builder','architecture','design','review','qa'])
            self.api('accept',evidence='checked')
    def test_graph_signatures(self):
        n=next(n for n in self.api('cached')['nodes'] if n['name']=='report')
        self.assertIn('title',n['signature'])
        (self.root/'new.py').write_text('class Item(Base): pass')
        with patch.object(s.cm,'parse',wraps=s.cm.parse) as parse:
            nodes=self.api('cached')['nodes']
            self.assertEqual(parse.call_count,1)
            self.assertTrue(any(x.get('modelCandidate') for x in nodes))
            self.assertIn(n['fingerprint'],[x['fingerprint'] for x in nodes])
    def test_forecast(self):
        self.t['title']='Add authorization'
        self.t['risk']=s.engine.route(self.p,self.t)
        s.save(self.p)
        forecast=self.api('forecast')
        self.assertEqual(forecast['availableLaunches'],1)
        self.assertEqual(forecast['stages'],['architecture','design','builder','verify','review','qa'])
        self.assertIn('checkpoint',forecast['warning'])
        self.assertLessEqual(sum(x['allocation'] for x in forecast['plan'])+forecast['repairReserve'],forecast['remainingReportedBudget'])
    def test_snapshot71(self):
        import snap71
        a=self.api('backup')
        b=self.api('backup')
        self.assertEqual(b['added'],0)
        dest=s.DATA/'restore.db'
        snap71.restore(Path(a['manifest']),dest)
        with self.assertRaises(FileExistsError):snap71.restore(Path(a['manifest']),dest)
        db=s.sqlite3.connect(dest)
        try:self.assertEqual(json.loads(db.execute('SELECT value FROM projects WHERE id=?',(self.p['id'],)).fetchone()[0]),self.p)
        finally:db.close()
    def test_stale_review(self):
        self.p['limit']=10
        self.t['title']='Add authentication'
        s.save(self.p)
        with self.simulate():
            self.api('run');wait()
        self.api('test');wait()
        self.assertIn('review',self.api('state')['tasks'][0]['workflow']['evidence'])
        (self.root/'extra.py').write_text('print(1)')
        self.assertNotIn('review',self.api('state')['tasks'][0]['workflow']['evidence'])
        self.api('test');wait()
        with self.assertRaises(ValueError):self.api('accept',evidence='old')
    def test_natural_switch(self):
        import vikash,contextlib,io
        def local(op,**kw):
            with s.lock:return s.api(dict(op=op,**kw))
        lines=['/open '+self.p['id'],'/discuss Show three design directions','I like option two. Start building.','','n','/exit']
        with self.simulate(),patch('builtins.input',side_effect=lines),patch.object(s,'dispatch') as launch,contextlib.redirect_stdout(io.StringIO()):
            vikash.cli([],local)
            launch.assert_not_called()
        state=self.api('state')
        self.assertEqual(state['runs'],1)
        self.assertIn('option two',state['tasks'][-1]['title'])
        self.assertEqual(state['tasks'][-1]['state'],'Backlog')
    def test_authorization71(self):
        import vikash,contextlib,io
        def local(op,**kw):return s.api(dict(op=op,**kw))
        lines=['/open '+self.p['id'],'/build expense storage','y','/exit']
        with patch('builtins.input',side_effect=lines),patch.object(s,'dispatch') as launch,contextlib.redirect_stdout(io.StringIO()):
            vikash.cli([],local)
            launch.assert_called_once()
    def test_profiler(self):
        import metrics71 as m
        entry={}
        events=m.Events(entry)
        for j in range(2):
            row=dict(type='turn.completed',turn_id=str(j),usage=dict(input_tokens=40,cached_input_tokens=10,output_tokens=5,reasoning_output_tokens=2))
            self.assertTrue(events.feed(row))
            self.assertFalse(events.feed(row))
        self.assertEqual(entry['tokens']['total'],90)
        self.assertEqual(entry['tokens']['uncached'],60)
        events.feed(dict(type='turn.completed',turn_id='3',total_usage=dict(input_tokens=110,output_tokens=10)))
        self.assertEqual(entry['tokens']['total'],120)
        (self.root/'AGENTS.md').write_text('12345678')
        self.assertEqual(self.api('documents')[0]['estimated'],2)
    def test_conversation(self):
        self.p['limit']=6
        s.save(self.p)
        with self.simulate():
            for j,text in enumerate(['Finance app','Use FastAPI','three options','second option','why']):
                self.api('discuss',session=str(j)*32,requestId=str(j)*32,text=text)
                wait()
        self.assertEqual(len(self.api('state')['tasks']),1)
        self.assertIn('FastAPI',self.api('scope'))
        self.assertIn('second option',self.api('history',withContext=True)[-1]['context'])
        self.assertGreater(self.api('history')[-1]['omittedChars'],0)
        self.api('decisions',text='stack=React')
        self.assertEqual(self.api('decisions')['stack']['value'],'React')
        self.assertFalse(s.api(dict(op='decisions',id=s.create('other')['id'])))
        self.api('decisions',text='stack=')
        self.assertNotIn('stack',self.api('decisions'))
    def test_interactive(self):
        import vikash,io,contextlib
        def local(op,**kw):return s.api(dict(op=op,**kw))
        lines=['/open '+self.p['id'],'/status','/tasks','/agents','/history','/map','/tests','/resume','hello','/build sample','n','/exit']
        with patch('builtins.input',side_effect=lines),patch.object(s,'dispatch') as launch,patch.object(s,'command') as model,contextlib.redirect_stdout(io.StringIO()):
            vikash.cli([],local)
            model.assert_not_called()
            launch.assert_not_called()
        self.assertFalse(self.api('state')['terminals'])
    def test_sqlite_workflow71(self):
        self.t.update(title='Implement expense storage and calculation logic',role='Arun')
        s.save(self.p)
        def adapter(p,t,stage,root,stop,entry):
            self.assertEqual(stage,'builder')
            (root/'expenses.py').write_text("import sqlite3\nSQL='CREATE TABLE expenses (amount INTEGER)'")
            (root/'test_expenses.py').write_text("import unittest,sqlite3,expenses\nclass T(unittest.TestCase):\n def test_local(self):\n  with sqlite3.connect(':memory:') as db:db.execute(expenses.SQL)")
            return 'Implemented expenses'
        with patch.object(s,'simulation',adapter):
            self.api('run');wait()
            self.api('test');wait()
        t=self.api('state')['tasks'][0]
        self.assertEqual(t['risk']['level'],'NORMAL')
        self.assertEqual((t['gate'],t['state']),('Pass','Review'))
        self.assertEqual([r['stage'] for r in self.api('history')],['builder','verify','verify'])
        self.api('accept')
    def test_local_storage(self):
        f=self.root/'expenses.py'
        f.write_text('import sqlite3')
        self.assertEqual(s.h.risk('expense storage',s.h.signals(self.root,[f.name]))['level'],'NORMAL')
        self.assertEqual(s.h.risk('alter table')['level'],'COMPLEX')
        self.assertEqual(s.h.risk('drop table')['level'],'HIGH')
    def test_verify_no_advance(self):
        with patch.object(s,'advance',side_effect=AssertionError('verify attempted to advance')) as launch:
            self.api('test');wait()
            launch.assert_not_called()
        self.assertEqual(self.api('state')['runs'],0)
    def test_protected_regression(self):
        def fake(p,t,stage,root,stop,entry):
            (root/'test_incident.py').write_text('# changed')
            return 'Simulation'
        with patch.object(s,'simulation',fake),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('run');wait()
        t=self.api('state')['tasks'][0]
        self.assertEqual(t['state'],'Blocked')
        self.assertEqual(t['protectedChanges'],['test_incident.py'])
        with self.assertRaises(ValueError):self.api('accept')
    def test_login_failure_no_start(self):
        with patch.object(s,'provider_status',return_value={'authentication':'Check Codex login'}),patch.object(s.shutil,'which',return_value='fixture'),patch.object(s,'command') as adapter:
            self.api('run');wait()
            adapter.assert_not_called()
            self.assertEqual(self.api('state')['runs'],0)
            self.assertEqual(self.api('history'),[])
    def test_events_and_redaction(self):
        for i in range(305):s.event(self.p,self.t,'Authorization: Bearer sensitive')
        self.assertEqual(len(self.p['events']),300)
        self.assertNotIn('sensitive',str(self.p['events']))
        self.assertTrue(list((s.DATA/'Events').glob(self.p['id']+'*')))
    def test_baseline(self):
        profile=self.api('profile')
        self.api('trust',stamp=profile['stamp'],names=['unittest'])
        with self.simulate():
            self.api('run');wait()
        self.assertEqual([e['stage'] for e in self.api('history')],['baseline','builder','verify'])
    def test_external_observation(self):
        s.api(dict(op='observe',event='SessionStart',session='a'*16,cwd=str(self.root)))
        self.assertIn('External Codex',self.api('state')['events'][0][2])
        self.assertFalse(self.api('history'))
        self.assertEqual(self.api('state')['runs'],0)


if __name__=='__main__':
    try:unittest.main(verbosity=2)
    finally:s.db.close();tmp.cleanup()
