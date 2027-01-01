"""Only runs inside the isolated deployment tree, never against the desktop DB."""
from pathlib import Path
import getpass
import re
import warnings
import sys
from fastapi import HTTPException

ROOT = Path(__file__).resolve().parent
if not (ROOT / '.deployment').is_file():
    raise RuntimeError("请先从 FaultLab 根目录运行部署程序。")

from account_lab import store

if store.DB.parent != ROOT / 'private':
    raise RuntimeError("数据库位置异常，停止初始化。")
store.COOKIE = 'faultlab17_session'


def initialize():
    if store.identity('')[0]:
        print("已初始化，沿用部署实例的管理员。")
        return
    if not sys.stdin.isatty():
        raise SystemExit("请在交互终端中初始化管理员。")
    print("首次设置部署版管理员。按 Ctrl+C 可取消，稍后可用 scripts/windows/DockerResume.cmd 继续。")
    print("用户名 2–32 个字符，可用中文、英文字母、数字、下划线和短横线。示例：faultlab_admin")
    print("密码 12–128 个字符，不能全是空白。输入时不会显示字符或星号，输完按回车。")
    while True:
        name = input("管理员用户名：").strip()
        if not re.fullmatch(r'[a-zA-Z0-9_\-\u4e00-\u9fff]{2,32}', name):
            print("用户名需 2–32 个字符，只能用中英文、数字、下划线或短横线。请重输用户名。")
            continue
        while True:
            password = getpass.getpass("新密码（12–128 个字符）：")
            if not 12 <= len(password) <= 128 or not password.strip():
                print("密码需 12–128 个字符，不能全是空白。用户名已保留，请重输密码。")
                continue
            if password == getpass.getpass("再次输入相同的密码："):
                break
            print("两次输入不同。用户名已保留，请重新输入两次密码。")
        try:
            token = store.credentials(name, password, 'setup')
        except HTTPException as exc:
            if exc.status_code == 400:
                print(exc.detail, "请重新设置。")
                continue
            if exc.status_code == 409 and store.identity('')[0]:
                print("已有管理员，将沿用现有账号。")
                return
            raise SystemExit(exc.detail) from None
        break
    with store.conn() as db:
        db.execute('DELETE FROM sessions WHERE digest=?', (store.digest(token),))
    print("管理员已创建。请通过浏览器登录。")


if __name__ == '__main__':
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            initialize()
    except getpass.GetPassWarning:
        raise SystemExit("当前终端无法隐藏密码，已停止读取。请双击 scripts/windows/DockerResume.cmd 在交互终端重试。") from None
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("管理员设置中断，可用 scripts/windows/DockerResume.cmd 继续。") from None
else:
    from app import app
    app.state.require_account = True
