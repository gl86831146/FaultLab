from pathlib import Path
from runtime_info import BUILD
import sys, socket, subprocess, webbrowser, json, http.client, time
root=Path(__file__).resolve().parent
preview = '--vue' in sys.argv
url='http://127.0.0.1:8766/' + ('next/' if preview else '#chat')

def handover(port):
    flag=root/'private'/('handover-'+str(port))
    flag.touch()
    for _ in range(80):
        time.sleep(.15)
        if not flag.exists():
            with socket.socket() as check:
                check.settimeout(.25)
                if check.connect_ex(('127.0.0.1',port))!=0:return True
    return False

def launch():
    print('正在启动 FaultLab，请保持本窗口打开。',flush=True)
    return subprocess.call([sys.executable,str(root/'app.py')] + (['--vue'] if preview else []),cwd=root)

def check_running(conn, protected):
    conn.request('GET','/account/status')
    res=conn.getresponse()
    state=json.loads(res.read())
    if res.status!=200 or state.get('enabled') is not protected or state.get('user') is not None:
        raise ValueError('unexpected account status')
    if res.getheader('X-FaultLab-Build')!=BUILD:
        print('FaultLab 服务与当前 V2.0 文件不一致。请先保存工作，待任务完成后双击 scripts/windows/Restart.cmd。')
        return 2
    print('FaultLab V2.0 已运行，版本一致。', '账号保护已启用。' if protected else '未启用账号保护。',url)
    if '--check' not in sys.argv:webbrowser.open(url)
    return 0

def main():
    if preview and not (root/'web/dist/index.html').is_file():
        print('Vue preview missing. Run npm ci and npm run build in web first.')
        return 1
    conn=http.client.HTTPConnection('127.0.0.1',8766,timeout=5)
    try:
        conn.request('GET','/openapi.json')
        response=conn.getresponse()
        body=response.read()
        if response.status==401:
            # Account middleware protects OpenAPI. Identify the local application
            # through its public login status and page before reusing the port.
            conn.request('GET','/account')
            res=conn.getresponse()
            page=res.read(1024*1024)
            if res.status!=200 or b'FaultLab' not in page:
                raise ValueError('unexpected login page')
            return check_running(conn,True)
        schema=json.loads(body)
        if not {'/library','/detect','/ask','/connection'} <= set(schema['paths']):
            raise ValueError('other service')
        if schema.get('info',{}).get('title')!='FaultLab local preview':
            return check_running(conn,False)
    except ConnectionRefusedError:
        if '--check' in sys.argv:
            print('本地服务未启动。')
            return 1
        return launch()
    except Exception:
        print('8766 端口已有服务，但未能确认是 FaultLab。请检查是否有启动中的窗口。')
        return 1
    finally:
        conn.close()
    if '--check' in sys.argv:
        print('FaultLab 已在运行。',url)
        return 0
    if schema.get('info',{}).get('title')=='FaultLab local preview':
        print('正在切换到本机服务，保留浏览器中的对话与报告。',flush=True)
        if handover(8766):return launch()
        print('切换未完成，请等正在处理的请求结束后重新双击 Start.cmd。')
        return 1
if __name__=='__main__':sys.exit(main())
