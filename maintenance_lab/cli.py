"""Use offline for recovery, with a trusted local backup only."""
import argparse,json,socket,sys
from . import core
def service_running():
    with socket.socket() as s:
        s.settimeout(.5)
        return s.connect_ex(('127.0.0.1',8766))==0
def main():
    p=argparse.ArgumentParser(description='FaultLab local backup and safe recovery')
    sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('list');sub.add_parser('audit');sub.add_parser('recover')
    b=sub.add_parser('backup');b.add_argument('--include-public',action='store_true')
    v=sub.add_parser('verify');v.add_argument('id')
    r=sub.add_parser('restore');r.add_argument('id');r.add_argument('--apply',action='store_true')
    a=p.parse_args()
    try:
        if a.cmd=='list':result=core.list_backups()
        elif a.cmd=='audit':result=core.audit()
        elif a.cmd=='recover':
            if service_running():raise ValueError('Close FaultLab service before restoring files.')
            backups,_=core.list_backups()
            print(json.dumps(backups,ensure_ascii=False,indent=2))
            bid=input('Enter trusted local backup UUID (blank cancels): ').strip()
            if not bid:return 0
            path=core.backup_path(bid);preview=core.restore_preview(path)
            print(json.dumps(preview,ensure_ascii=False,indent=2))
            if preview['conflicts']:raise ValueError('Existing files differ; recovery stopped without changes.')
            if input('Type RESTORE to restore missing files only: ').strip()!='RESTORE':return 0
            if service_running():raise ValueError('Service started; recovery stopped.')
            result=core.restore_missing(path)
        elif a.cmd=='verify':result=core.brief(core.verify(core.backup_path(a.id)),core.backup_path(a.id))|{'verified':True}
        else:
            if a.cmd=='backup':
                if service_running():raise ValueError('服务正在运行；请从系统维护页面创建备份，或关闭服务后运行此命令。')
                result=core.create(include_public=a.include_public)
            else:
                path=core.backup_path(a.id)
                if not a.apply:result=core.restore_preview(path)
                else:
                    if service_running():raise ValueError('必须先关闭本地服务，才能恢复缺失文件。')
                    result=core.restore_missing(path)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except Exception as e:print('操作未完成：'+str(e));return 1
    return 0
if __name__=='__main__':sys.exit(main())

