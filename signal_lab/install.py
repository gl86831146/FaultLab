"""Integrate into first-version source; backups and atomic rollback, no service restart."""
from pathlib import Path
import shutil,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def inject(html):
    if 'id="signalview"' in html:return html
    nav_start=html.index('<nav>')
    nav_end=html.index('</nav>',nav_start)
    nav=html[nav_start:nav_end]
    anchor='<a href="#detect">'
    if nav.count(anchor)!=1:raise RuntimeError('Navigation integration point is ambiguous.')
    html=html[:nav_start]+nav.replace(anchor,'<a href="#signalview">信号处理</a>'+anchor,1)+html[nav_end:]
    replacements=[
        ('</main>',(HERE/'page.html').read_text('utf8')+'\n</main>'),
        ('</style>',(HERE/'style.css').read_text('utf8')+'\n</style>'),
        ('window.onhashchange=navigate;','window.onhashchange=navigate;\n'+(HERE/'panel.js').read_text('utf8')+'\n'),
    ]
    for src,dst in replacements:
        if html.count(src)!=1:raise RuntimeError('原版页面组装标记不唯一：'+src)
        html=html.replace(src,dst,1)
    # nav icon lookup in original app may depend on an SVG path per route.
    key='const paths={'
    if html.count(key)==1:
        html=html.replace(key,key+"signalview:'M3 12h3l3-8 4 16 3-8h5',",1)
    return html

def install():
    import os
    os.chdir(ROOT)
    originals=['app.py','assemble.py','index.html']
    for f in originals:
        if not (ROOT/f).is_file():raise RuntimeError('缺少原版文件：'+f)
    subprocess.run([sys.executable,'-m','signal_lab.test_core'],check=True)
    app=Path('app.py');assemble=Path('assemble.py')
    a=app.read_text('utf-8-sig');s=assemble.read_text('utf-8-sig')
    app_mark='app.include_router(agent_router)'
    assembly_mark="output=Path('index.html')"
    if 'from signal_lab.router import router as signal_router' not in a:
        if a.count(app_mark)!=1:raise RuntimeError('未找到原版 Agent router 接入点，请人工核对，不自动覆盖。')
        a=a.replace(app_mark,app_mark+'\nfrom signal_lab.router import router as signal_router\napp.include_router(signal_router)',1)
    if 'from signal_lab.install import inject as inject_signal' not in s:
        if s.count(assembly_mark)!=1:raise RuntimeError('未找到原版页面接入点，请人工核对。')
        s=s.replace(assembly_mark,'from signal_lab.install import inject as inject_signal\ns=inject_signal(s)\n'+assembly_mark,1)
    compile(a,str(app),'exec');compile(s,str(assemble),'exec')
    Path('private').mkdir(exist_ok=True)
    backup=Path(tempfile.mkdtemp(prefix='backup-signal-',dir='private'))
    for f in originals:shutil.copy2(f,backup/f)
    try:
        app.write_text(a,'utf8');assemble.write_text(s,'utf8')
        subprocess.run([sys.executable,'assemble.py'],check=True)
        html=Path('index.html').read_text('utf8')
        assert html.count('id="signalview"')==1 and '信号处理工作台' in html
        subprocess.run([sys.executable,'-c',"from app import app; assert '/signal/analyze' in app.openapi()['paths']"],check=True)
        print('Integration complete. Backup:',backup)
    except BaseException:
        for f in originals:shutil.copy2(backup/f,f)
        raise

if __name__=='__main__':install()
