"""End-to-end offline CLI exercise. No network, live workspace or provider dispatch."""
from pathlib import Path
import os,sys,subprocess,tempfile,json
with tempfile.TemporaryDirectory() as temp:
    folder=Path(temp)/'App'
    folder.mkdir()
    env={**os.environ,'VIKASH_HOME':str(Path(temp)/'state')}
    cmd=[str(Path(__file__).with_name('vikash.cmd'))] if os.name=='nt' else [sys.executable,str(Path(__file__).with_name('vikash.py'))]
    def run(*args,ok=True):
        out=subprocess.run(cmd+['--offline',*args],capture_output=True,text=True,env=env,cwd=folder,timeout=30)
        assert (out.returncode==0)==ok,(args,out.stdout,out.stderr)
        return out.stdout
    project=json.loads(run('init'))
    assert project['project'] in run('projects')
    (folder/'test_api.py').write_text('import unittest\nclass Api(unittest.TestCase):\n def test_response(self):self.assertEqual(200,200)\n')
    assert 'unittest' in run('discover')
    assert 'Ran 1 test' in run('verify','--trust','unittest','--yes')
    assert 'Pass' in run('status')
    assert 'test_response' in run('map','response')
    assert 'verify' in run('history')
    assert 'script' in run('usage')
    assert 'test_api.py' in run('memory')
    (folder/'test_api.py').write_text('this is invalid(')
    assert 'STALE' in run('status')
    assert 'Fail' in run('verify',ok=False)
    assert 'Fail' in run('status')
    print('Offline CLI passed: init, projects, discover, trust, tests, status, map, history, usage, memory, stale and failing revision.')

