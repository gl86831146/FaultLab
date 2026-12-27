from pathlib import Path
import sys, socket, subprocess, webbrowser, json, http.client, time
root=Path(__file__).resolve().parent
url='http://127.0.0.1:8766/#chat'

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
    return subprocess.call([sys.executable,str(root/'app.py')],cwd=root)

def main():
    conn=http.client.HTTPConnection('127.0.0.1',8766,timeout=5)
    try:
        conn.request('GET','/openapi.json')
        schema=json.loads(conn.getresponse().read())
        if not {'/library','/detect','/ask','/connection'} <= set(schema['paths']):
            raise ValueError('other service')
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
    print('FaultLab 已在运行。',url)
    webbrowser.open(url)
    return 0
if __name__=='__main__':sys.exit(main())
