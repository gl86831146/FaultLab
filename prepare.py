from pathlib import Path
import json,re
p=Path('private')
for i in range(10):
    files=sorted(p.glob(f'p{i}_*.part'),key=lambda f:int(f.stem.split('_')[1]))
    if not files: continue
    data=json.loads(''.join(f.read_text('utf-8-sig') for f in files))
    print(i,len(data['pages']),min(map(len,data['pages'])),ascii(data['name']))
    (p/f'doc{i}.json').write_text(json.dumps(data,ensure_ascii=False),'utf8')
    for f in files: f.unlink()
