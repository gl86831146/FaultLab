"""Apply a cohesive cool-neutral palette at final UI assembly.
Source modules and calculation/plot logic remain unchanged. Only style declarations
are normalized; semantic warning/error colors and scientific data stay intact.
"""
from pathlib import Path
from colorsys import rgb_to_hls,hls_to_rgb
import re
HERE=Path(__file__).resolve().parent
COLOR=re.compile(r'(?<![\w-])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![\w-])')
DECL=re.compile(r'(?<=\{)[^{}]+(?=\})')
RADIUS=re.compile(r'(border(?:-top-left|-top-right|-bottom-left|-bottom-right)?-radius\s*:\s*)(\d+)px')
def tint(match):
    raw=match.group()[1:]
    if len(raw) in (3,4):raw=''.join(c*2 for c in raw)
    rgb=[int(raw[i:i+2],16)/255 for i in (0,2,4)]
    h,l,s=rgb_to_hls(*rgb)
    # Only teal/cyan and teal-tinted neutrals are remapped. Preserve orange/red
    # warnings and real green status colors distinct from the former teal theme.
    if not 0.37<h<0.61 or s<.045:return match.group()
    if l>=.88:
        sat=min(.34,s*.65)
    elif l>=.68:
        sat=min(.55,s*.65)
    elif s>.40:
        sat=min(.71,max(.46,s*.80))
    else:
        sat=min(.28,s*.80)
    target=.605 if s>.4 else .611
    rr,gg,bb=hls_to_rgb(target,l,sat)
    return '#'+''.join(f'{round(v*255):02x}' for v in (rr,gg,bb))+raw[6:]
def declaration(text):
    # Avoid large pill-like treatment. Keep round dots, icons, progress tracks
    # and percentages as-authored. Component-specific exceptions follow.
    text=COLOR.sub(tint,text)
    return RADIUS.sub(lambda m:m[1]+str(min(7,int(m[2])))+'px' if int(m[2])>=9 else m[0],text)
def recolor(html):
    html=re.sub(r'(<style\b[^>]*>)(.*?)(</style>)',lambda m:m[1]+DECL.sub(lambda c:declaration(c[0]),m[2])+m[3],html,flags=re.S)
    return re.sub(r"(\bstyle\s*=\s*)([\"'])(.*?)\2",lambda m:m[1]+m[2]+declaration(m[3])+m[2],html,flags=re.S)
def inject(html):
    html=recolor(html)
    html=html.replace('</style>',(HERE/'style.css').read_text('utf8')+'\n</style>',1)
    html=html.replace('<h2>今天想分析什么问题？</h2>','<h2>提出研究问题</h2>',1)
    # Use the existing functional canvas/js contract, but no decorative wave hero.
    guide=HERE.parent/'docs'/'FaultLab-使用手册.html'
    if guide.exists():
        text=recolor(guide.read_text('utf8'))
        text=text.replace('</style>','\nbody{background:#f2f4f7;color:#182537}.guide-card,.guide-hero{border-radius:6px}.guide-hero{background:white}.guide-primary{background:#244e8d}.guide-card a{color:#24579a}\n</style>',1)
        guide.write_text(text,'utf8')
    return html
