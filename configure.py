from pathlib import Path
from dotenv import set_key, dotenv_values
import re

def valid(s):
    return bool(re.fullmatch(r'sk-[A-Za-z0-9_-]{17,}',s or ''))

def main():
    import tkinter as tk
    from tkinter import ttk, messagebox
    path=Path(__file__).with_name('.env')
    root=tk.Tk()
    root.title('FaultLab · DeepSeek')
    root.resizable(False,False)
    box=ttk.Frame(root,padding=22)
    box.pack()
    ttk.Label(box,text='复制完整的 DeepSeek API Key，再点击「粘贴」。').pack(anchor='w')
    field=ttk.Entry(box,width=48,show='*')
    field.pack(pady=14)
    def paste():
        try: s=root.clipboard_get().strip()
        except tk.TclError: return messagebox.showerror('请重新复制','剪贴板中没有文本。')
        field.delete(0,'end')
        field.insert(0,s)
    def save():
        s=field.get().strip()
        if not valid(s): return messagebox.showerror('格式不正确','请复制以 sk- 开头的完整密钥，不要带变量名或引号。')
        try:
            set_key(str(path),'DEEPSEEK_API_KEY',s,quote_mode='always')
            if dotenv_values(path,interpolate=False).get('DEEPSEEK_API_KEY')!=s: raise ValueError
        except Exception: return messagebox.showerror('保存失败','请检查 .env 文件写入权限。')
        messagebox.showinfo('保存成功','已核对本地保存内容。请刷新平台测试问答，尚未联网验证。')
        root.destroy()
    ttk.Button(box,text='粘贴',command=paste).pack(side='left')
    ttk.Button(box,text='保存',command=save).pack(side='right')
    root.mainloop()
if __name__=='__main__':main()
