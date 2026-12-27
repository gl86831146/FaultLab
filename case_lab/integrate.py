from pathlib import Path
HERE=Path(__file__).resolve().parent
def read(n):return (HERE/n).read_text('utf-8-sig')
def inject(s):
 a=s.index('<nav>');b=s.index('</nav>',a);nav=s[a:b];anchor='<a href="#workflow">科研 Agent</a>';assert nav.count(anchor)==1
 s=s[:a]+nav.replace(anchor,anchor+'<a href="#casework">多轮任务</a>',1)+s[b:]
 for src,dst in [
  ('const paths={',"const paths={casework:'M4 3h16v7H4zM4 14h12v7H4zM18 14l3 3-3 3',"),
  ('</style>',read('style.css')+'\n</style>'),
  ('</main>',read('page.html')+'\n</main>'),
  ('window.onhashchange=navigate;',read('page.js')+'\nwindow.onhashchange=navigate;')]:
    assert s.count(src)==1,src
    s=s.replace(src,dst,1)
 return s
