"""Disposable end-to-end checks. No external providers."""
import unittest,time,sqlite3,json,sys,io,contextlib,subprocess,os,tempfile,shutil
from pathlib import Path
from unittest.mock import patch
import verify as v
import intelligence72 as m
s=v.s
class Journeys(unittest.TestCase):
    setUp=v.Suite.setUp
    api=v.Suite.api
    simulate=v.Suite.simulate
    def intel(self,action,**kw):
        return self.api('intel',action=action,**kw)
    def test_1_new(self):
        self.p.update(limit=10)
        s.save(self.p)
        with self.simulate():
            self.api('discuss',session='c'*32,requestId='d'*32,text='Track incidents')
            v.wait()
        self.p=s.get(self.p['id'])
        self.t=s.task(self.p,'SQLite permissions')
        s.save(self.p)
        with self.simulate(),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('run');v.wait()
        self.assertEqual(self.api('history')[-1]['stage'],'qa')
        self.api('test');v.wait()
        self.api('accept',evidence='Fixture owner')
        self.api('decisions',text='purpose=Track incidents')
        self.assertIn('Track incidents',str(self.intel('knowledge')))
        self.assertIn('accept',[r['kind'] for r in self.intel('timeline')])
        self.assertTrue(self.intel('usage')['matchedExcerpts'])
    def test_2_existing(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/'owner.txt').write_text('untouched')
            src=root/'store.py'
            src.write_text('class ExpenseStore: pass\ndef login():return True\ndef client():return login()')
            i=s.create('Existing',td)['id']
            def run(action,**kw):return s.api(dict(op='intel',id=i,action=action,**kw))
            self.assertTrue(run('architecture')['links'])
            self.assertEqual(run('symbol',q='ExpenseStore')['hits'][0]['name'],'ExpenseStore')
            self.assertEqual(run('dependencies',q='login')['hits'][0]['name'],'client')
            self.assertEqual(run('index')['updated'],0)
            src.write_text(src.read_text()+'\ndef expired():return False')
            self.assertEqual(run('index')['updated'],1)
            self.assertIn('expired',str(run('architecture')))
            (root/'test_store.py').write_text('import unittest,store\nclass Test(unittest.TestCase):\n def test_expired(self):self.assertFalse(store.expired())')
            subprocess.run([sys.executable,'-m','unittest'],cwd=root,check=True,capture_output=True)
            self.assertEqual((root/'owner.txt').read_text(),'untouched')
    def test_3_recovery(self):
        self.p.update(limit=12)
        self.t['title']='Existing database schema'
        s.save(self.p)
        failed=[]
        def adapter(p,t,stage,root,stop,entry):
            if stage=='review' and not failed:
                failed.append(True)
                return 'FAIL\nempty incident label'
            if stage=='repair':(root/'incident.py').write_text((root/'incident.py').read_text()+'\n# checked empty incident label')
            return 'PASS\nfixture evidence'
        with m.connect(s.DATA) as db:
            m.put(db,self.p['id'],'solutions',{'fixture':dict(signature='empty incident label',resolution='reject blank title',evidence='synthetic fixture',expires=time.time()+500)})
        with patch.object(s,'simulation',adapter,create=True),patch.object(s.shutil,'which',return_value='fixture'):
            self.api('run');v.wait()
            self.assertTrue(self.api('history')[-1]['previousSolutions'])
            self.api('repair',defect='empty incident label');v.wait()
            self.api('trust',names=['unittest'],stamp=self.api('profile')['stamp'])
            self.api('test');v.wait()
            if self.api('state')['tasks'][0].get('canResume'):
                self.api('continue');v.wait()
        rows=self.api('history')
        self.assertIn('repair',[x['stage'] for x in rows])
        self.assertEqual([x['status'] for x in rows if x['stage']=='verify'][-1],'PASS')
        self.assertEqual([x['status'] for x in rows if x['stage']=='review'][-1],'PASS')
        with self.assertRaises(ValueError):self.intel('confirm',cause='unconfirmed')
    test_4_budget=v.Suite.test_cap_resume
    def test_5_isolation(self):
        other=s.create('Other')
        (Path(other['root'])/'private.py').write_text('def uniquesecond():pass')
        s.api(dict(op='intel',id=other['id'],action='index'))
        self.assertFalse(self.intel('search',q='uniquesecond')['hits'])
        self.api('decisions',text='purpose=Incident triage')
        def shared(action='decisions'):
            with m.connect(s.DATA) as db:return m.external(db,dict(action=action,id=self.p['id'],workflow='claude'))
        with self.assertRaises(PermissionError):shared()
        settings=dict(mode='SHARED',share=['claude'])
        with self.assertRaises(ValueError):self.intel('configure',policy=settings)
        self.intel('configure',policy=settings,authorize=True)
        self.assertIn('purpose',shared())
        with self.assertRaises(PermissionError):shared('search')
        self.intel('configure',policy=dict(mode='COMPETITION'))
        with self.assertRaises(PermissionError):shared()
    def test_6_restart(self):
        self.api('decisions',text='purpose=Retain me')
        key='3'*32
        self.api('test',requestId=key);v.wait()
        with s.lock:
            s.db.close()
            s.db=sqlite3.connect(s.DATA/'studio.db',check_same_thread=False)
            s.recover()
        self.api('test',requestId=key)
        self.assertEqual(self.api('decisions')['purpose']['value'],'Retain me')
        self.assertEqual(len(self.api('history')),1)
    def test_7_zero(self):
        import vikash
        lines=['/open '+self.p['id'],'/status','/map','/intel search report','/verify '+self.t['id'],'/intel report','/history','/exit']
        out=io.StringIO()
        with patch('builtins.input',side_effect=lines),patch.object(s.engine,'codex') as provider,contextlib.redirect_stdout(out):
            vikash.cli([],lambda op,**d:s.api(dict(op=op,**d)))
            v.wait()
            provider.assert_not_called()
        self.assertIn('currentHealth',out.getvalue())
        self.assertEqual(self.api('state')['runs'],0)
        self.assertEqual(self.api('history')[-1]['status'],'PASS')
    def test_cache(self):
        self.intel('teach',q='report',accept=True)
        self.assertEqual(self.intel('teach',q='report')['cached'],'exact')
        (self.root/'incident.py').write_text('def report():return 42')
        self.assertFalse(self.intel('teach',q='report')['cached'])
        self.intel('teach',q='current report status',accept=True)
        self.assertFalse(self.intel('teach',q='current report status')['cached'])
    def test_schema(self):
        db=sqlite3.connect(self.root/'sample.db')
        db.executescript('create table a(id integer primary key);create table b(id references a(id),s text unique);insert into b values(1,"hidden value");')
        db.close()
        result=self.intel('schema',file='sample.db',snapshot=True)
        self.assertNotIn('hidden value',str(result))
        self.assertEqual(result['tables']['b']['foreign'][0]['table'],'a')
        db=sqlite3.connect(self.root/'sample.db')
        db.execute('alter table a add column z text')
        db.close()
        self.assertEqual(self.intel('schema',file='sample.db')['diff'],{'a':'changed'})
        with self.assertRaises(ValueError):self.intel('schema',file='../studio.db')
    def test_exclusions(self):
        (self.root/'hidden.py').write_text('def privileged():pass')
        (self.root/'file.md').write_text('api_key = "uniquedummycredentialmarker"')
        self.intel('configure',policy=dict(exclude=['hidden.py'],vectors=False))
        self.assertFalse(self.intel('search',q='privileged')['hits'])
        self.assertFalse(self.intel('search',q='uniquedummycredentialmarker')['hits'])
        self.assertTrue(self.intel('symbol',q='report')['hits'])
    def test_graphify(self):
        self.assertTrue(shutil.which('graphify'),'Graphify unavailable')
        self.assertIn('Graphify code-only',self.api('external')['engine'])
    def test_approved_knowledge_and_export(self):
        (self.root/'README.md').write_text('# Setup\nRun the application\n# Misc\nOther text')
        self.assertIn('Run the application',self.intel('reference',source='README.md:1'))
        with self.assertRaises(ValueError):self.intel('reference',source='../studio.db:1')
        self.assertIn('README.md',self.intel('knowledge',export=True))
        self.assertIn('currentHealth',self.intel('report',export=True))
        self.assertGreater(self.intel('usage')['measured']['markdownGeneratedChars'],0)
    def test_standalone(self):
        with tempfile.TemporaryDirectory() as td,m.connect(s.DATA) as db:
            (Path(td)/'example.py').write_text('def isolated():pass')
            pid=m.external(db,dict(action='register',root=td,workflow='claude'))
            self.assertTrue(m.external(db,dict(id=pid,action='symbol',q='isolated',workflow='claude'))['hits'])
            with self.assertRaises(PermissionError):m.external(db,dict(action='register',root=td,workflow='different'))
    def test_explain_validity(self):
        self.p['limit']=6
        s.save(self.p)
        def ask(text):
            key=self.api('discuss',requestId=s.uuid.uuid4().hex,session='1'*32,text=text,explain=True)
            v.wait()
            return key
        with self.simulate():
            self.api('decisions',text='purpose=incident tracker')
            self.assertEqual(ask('explain report'),ask('explain report'))
            self.assertNotEqual(ask('current report status'),ask('current report status'))
    def test_pytest_real(self):
        import importlib.util
        if not importlib.util.find_spec('pytest'):self.skipTest('pytest unavailable')
        (self.root/'test_math.py').write_text('def test_sum():assert 1+2==3')
        self.api('trust',names=['pytest'],stamp=self.api('profile')['stamp'])
        self.api('test');v.wait()
        self.assertEqual(self.api('history')[-1]['status'],'PASS')
    def test_risks(self):
        for title,stage in [('existing database schema','architecture'),('authentication','design'),('user data migration','design'),('local SQLite expenses','verify'),('cosmetic CSS','builder')]:
            self.assertIn(stage,s.h.risk(title)['stages'])

if __name__=='__main__':
    try:unittest.main(verbosity=2)
    finally:s.db.close();v.tmp.cleanup()
