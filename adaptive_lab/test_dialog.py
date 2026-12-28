"""Run from FaultLab with python -m adaptive_lab.test_dialog."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import app
from workflow_lab import router as w

H={'X-Local':'1'}
def client():
    return TestClient(app,base_url='http://127.0.0.1:8766',headers=H)

def main():
    with TemporaryDirectory(dir=w.ROOT/'private') as tmp,patch.object(w,'DIR',Path(tmp)),patch('urllib.request.urlopen',side_effect=AssertionError):
        c=client()
        def run(sid):
            src=w.source_info(sid)
            channel=next((ch['id'] for ch in src['channels'] if 'Compressor Filter Loss' in ch['label']),src['channels'][0]['id'])
            m=w.saved_inference.compatible(sid)
            result=c.post('/adaptive/start',data=dict(source=sid,channel=channel,question='分析诊断结果和局限',model_id=m[0]['id'] if m else ''))
            result.raise_for_status()
            r=result.json()
            assert c.get('/adaptive/dialog/'+r['id']).status_code==409
            while r['adaptive']['status']=='ready':
                r=c.post('/adaptive/advance',data={'run_id':r['id']}).json()
            return r['id']
        def send(sid,n,q,code=200,consent=''):
            result=c.post('/adaptive/dialog',data=dict(run_id=sid,question=q,revision=n,consent=consent))
            assert result.status_code==code,result.text
            if code==200:return result.json()['turns'][-1]
        a=run('cwru-106')
        b=run('marine-4')
        original=w.path_for(a).read_bytes()
        assert '窗口' in send(a,0,'模型预测了什么？')['answer']
        assert '75%' in send(a,1,'为什么？')['answer']
        assert '异常预测' in send(b,0,'模型预测了什么？')['answer']
        assert '90%' in send(b,1,'为什么？')['answer']
        assert '比值' in send(b,2,'信号差异')['answer']
        assert '平方' in send(b,3,'怎么算的')['answer']
        assert send(a,2,'哪些文献可以参考')['refs']
        send(a,2,'重复问题',409)
        assert len(client().get('/adaptive/dialog/'+a).json()['turns'])==3
        assert len(client().get('/adaptive/dialog/'+b).json()['turns'])==4
        with patch('routes.offline',False),patch('routes.key',return_value='dummy'),patch('adaptive_lab.dialog.generation.generate',return_value={'answer':'测试 [1]'}) as mock:
            assert send(a,3,'参考论文',consent='1')['mode'].startswith('DeepSeek')
            assert '为什么' in mock.call_args.args[2]
            assert mock.call_count==1
        assert w.path_for(a).read_bytes()==original
        assert TestClient(app,base_url='http://127.0.0.1:8766').get('/adaptive/dialog/'+a).status_code==403
        f=Path(tmp)/'dialogs'/(a+'.json')
        f.write_text('{}','utf8')
        assert c.get('/adaptive/dialog/'+a).status_code==409
        r=w.load(b)
        r['steps'][0]['output']['changed']=True
        w.save(r)
        assert c.get('/adaptive/dialog/'+b).status_code==409
        print('PASS: public datasets, contextual followups, isolation, local retrieval, reload, stale revision, mock online, archive integrity')
if __name__=='__main__':main()