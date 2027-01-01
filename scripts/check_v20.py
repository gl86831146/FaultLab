"""Run from the original desktop project. Only temporary archives are written."""
from pathlib import Path
import os,sys,shutil,tempfile,subprocess,re
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from deploy_lab import manage

def main():
    root=Path(__file__).resolve().parents[1]
    env=dict(os.environ,FAULTLAB_OFFLINE='1',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',HTTP_PROXY='http://127.0.0.1:1',HTTPS_PROXY='http://127.0.0.1:1',NO_PROXY='127.0.0.1,localhost')
    for k in ['DEEPSEEK_API_KEY','PYTHONPATH','PYTHONHOME']:env.pop(k,None)
    with tempfile.TemporaryDirectory(prefix='v20-',dir=root/'adaptive_lab') as d:
        folder=Path(d)/'context'
        manage.stage(folder);manage.samples(folder,testing=True)
        src=folder/'src'
        (src/'.v20-test').touch()
        for name in ['test_dialog.py','test_v20.py','test_v19.py','test_functions.py']:
            shutil.copyfile(root/'adaptive_lab'/name,src/'adaptive_lab'/name)
        def run(*args):
            subprocess.run([sys.executable,*args],cwd=src,env=env,check=True,timeout=300)
        run('assemble.py')
        shutil.copyfile(root/'start_local.py',src/'start_local.py')
        run('-c',"""from contextlib import redirect_stdout
import io
from start_local import check_running,BUILD
from unittest.mock import MagicMock,patch
from app import app
from fastapi.testclient import TestClient
from sys import argv
argv.append('--check')
c=TestClient(app,base_url='http://127.0.0.1:8766')
status=c.get('/account/status')
assert status.headers['X-FaultLab-Build']==BUILD
conn=MagicMock()
res=conn.getresponse.return_value
res.status=200
res.read.return_value=status.content
with patch('webbrowser.open') as op:
    res.getheader.return_value=BUILD
    assert check_running(conn,False)==0
    res.getheader.return_value=None
    with redirect_stdout(io.StringIO()):
        assert check_running(conn,False)==2
    op.assert_not_called()
print('PASS startup version and stale service detection')""")
        page=(src/'index.html').read_text('utf8')
        for token in ['ad-memory','ad-eval','tr-batch','tr-comparisons']:
            assert page.count('id="'+token+'"')==1,token
        if shutil.which('node'):
            for js in re.findall(r'<script>(.*?)</script>',page,re.S):
                subprocess.run(['node','--check','-'],input=js.encode(),check=True)
        run('-m','adaptive_lab.test_v20','seed')
        run('-m','adaptive_lab.test_v20')
        run('-m','adaptive_lab.test_v19')
        run('-m','adaptive_lab.test_functions')
        os.environ.update({k:env[k] for k in ['HTTP_PROXY','HTTPS_PROXY','NO_PROXY']})
        manage.test(folder)
        print('PASS FaultLab V2.0',flush=True)

if __name__=='__main__':main()
