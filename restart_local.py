"""User-operated restart for the exact local FaultLab process. No elevation."""
import json
from pathlib import Path
import subprocess
import sys
import time
import http.client
import start_local

ROOT=Path(__file__).resolve().parent
# Query the OS only. No command text from the target process is executed.
QUERY=r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$listener=@(Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 8766 -State Listen)
if($listener.Count -ne 1){throw 'Cannot identify a unique local listener'}
$service=Get-CimInstance -ClassName Win32_Process -Filter ('ProcessId='+[int]$listener[0].OwningProcess)
if(!$service.CommandLine -or !$service.ExecutablePath){throw 'Process details unavailable'}
[pscustomobject]@{pid=[int]$service.ProcessId;exe=$service.ExecutablePath;command=$service.CommandLine;created=$service.CreationDate.ToFileTimeUtc()} | ConvertTo-Json -Compress
"""

def identify():
    result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',QUERY],
                          capture_output=True,timeout=15,check=True)
    return json.loads(result.stdout.decode('utf-8-sig'))

def matches(info):
    exe=Path(sys.executable).resolve()
    target=ROOT/'app.py'
    permitted={f'{a} {b}'.casefold() for a in (str(exe),f'"{exe}"')
               for b in (str(target),f'"{target}"')}
    return (info['pid']>0 and Path(info['exe']).resolve()==exe
            and info['command'].strip().casefold() in permitted)

def probe():
    c=http.client.HTTPConnection('127.0.0.1',8766,timeout=4)
    try:
        c.request('GET','/account/status')
        r=c.getresponse()
        status=json.loads(r.read())
        if r.status!=200 or type(status.get('enabled')) is not bool or status.get('user') is not None:
            raise ValueError('unexpected status')
        return r.getheader('X-FaultLab-Build'),status['enabled']
    except ConnectionRefusedError:
        return None
    finally:c.close()

def main():
    state=probe()
    if state is None or state[0]==start_local.BUILD:
        return start_local.main()
    info=identify()
    if not matches(info):
        print('未确认运行的是此目录的 FaultLab，原进程保持不变。')
        return 1
    print('已确认旧服务',ROOT/'app.py','PID',info['pid'])
    print('切换会停止旧进程。请保存页面内容，并等待诊断、训练、问答和导入完成。')
    if '--check' in sys.argv:return 2
    if input('确认已无任务运行并切换到 V2.0？输入 Y 确认，其他键取消：').strip().upper()!='Y':
        print('已取消。')
        return 0
    if probe()!=state or identify()!=info:
        print('运行状态变化，已取消。')
        return 1
    # Keep a handle to this precise process and compare creation time before stopping.
    import ctypes
    from ctypes import wintypes as W
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=(W.DWORD,W.BOOL,W.DWORD)
    kernel.OpenProcess.restype=W.HANDLE
    kernel.CloseHandle.argtypes=(W.HANDLE,)
    kernel.TerminateProcess.argtypes=(W.HANDLE,W.UINT)
    kernel.GetProcessTimes.argtypes=(W.HANDLE,)+(ctypes.POINTER(W.FILETIME),)*4
    handle=kernel.OpenProcess(0x1001,False,info['pid'])
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    try:
        times=[W.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(handle,*[ctypes.byref(t) for t in times]):
            raise ctypes.WinError(ctypes.get_last_error())
        created=(times[0].dwHighDateTime<<32)+times[0].dwLowDateTime
        if abs(created-info['created'])>9 or identify()!=info:
            print('原服务已变化，取消切换。')
            return 1
        if not kernel.TerminateProcess(handle,0):raise ctypes.WinError(ctypes.get_last_error())
    finally:kernel.CloseHandle(handle)
    for _ in range(50):
        time.sleep(.2)
        if probe() is None:return start_local.main()
    print('旧进程尚未退出，请稍后双击 Start.cmd。')
    return 1

if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError,KeyError,subprocess.SubprocessError,http.client.HTTPException) as error:
        print('无法自动完成切换。请手动关闭旧 FaultLab 服务，再双击 Start.cmd。',type(error).__name__)
        sys.exit(1)
