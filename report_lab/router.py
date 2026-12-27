"""Local-only report APIs; exported plots use verified evidence."""
import csv,io,json,zipfile
from fastapi import APIRouter,Header,HTTPException
from fastapi.responses import StreamingResponse
from workflow_lab import router as w
from .evidence import get_record,verified_step,replay_signal,comparison
from . import charts,html_report
router=APIRouter(prefix='/report-lab')

def run_bundle(run_id,dpi=180,vector=False):
    r=get_record(run_id);o,state=replay_signal(r)
    m,ms=verified_step(r,'model')
    def generate():
        if state=='verified':yield from charts.signal_figures(o)
        if ms=='verified':yield from charts.model_figures(r['source']['kind'],m['output'])
    items=charts.render(generate(),dpi=dpi,vector=vector)
    return r,o,state,items

def compare_bundle(ids,dpi=180,vector=False):
    requested=ids.split(',')
    if not 2<=len(requested)<=6 or len(set(requested))!=len(requested):raise HTTPException(400,'Select 2–6 unique experiment IDs.')
    rows,groups=comparison([get_record(i) for i in requested])
    items=charts.render(charts.compare_figures(rows,groups),dpi=dpi,vector=vector)
    return rows,groups,items

def csv_bytes(head,rows):
    f=io.StringIO(newline='');writer=csv.writer(f)
    def safe(x):
        return "'"+x if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')) else x
    writer.writerow(head)
    writer.writerows([safe(x) for x in row] for row in rows)
    return f.getvalue().encode('utf-8-sig')

def archive(name,files,items):
    output=io.BytesIO()
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for key,val in files.items():z.writestr(key,val)
        for x in items:
            z.writestr('figures/'+x['name']+'.png',x['png'])
            if 'svg' in x:z.writestr('figures/'+x['name']+'.svg',x['svg'])
    output.seek(0)
    return StreamingResponse(output,media_type='application/zip',headers={'Content-Disposition':f'attachment; filename="{name}.zip"'})

def plot_data(o):
    if o is None:return {}
    out={'data/wave.csv':csv_bytes(['time_s','value_'+o['meta']['unit']],zip(o['wave']['x'],o['wave']['y']))}
    if o['timed']:return out
    for k in ('fft','envelope'):
        p=o[k];out['data/'+k+'.csv']=csv_bytes(['frequency_hz','amplitude_'+o['meta']['unit']],zip(p['x'],p['y']))
    s=o['stft'];out['data/stft.csv']=csv_bytes(['time_left_s','time_right_s','frequency_low_hz','frequency_high_hz','relative_db'],
        ([s['t_edges'][j],s['t_edges'][j+1],s['f_edges'][i],s['f_edges'][i+1],v] for i,row in enumerate(s['db']) for j,v in enumerate(row)))
    if o.get('vmd'):
        for i,m in enumerate(o['vmd']['modes'],1):
            out[f'data/vmd-{i}.csv']=csv_bytes(['time_s','amplitude_'+o['meta']['unit']],((t+o['start']/o['fs'],v) for t,v in zip(m['x'],m['y'])))
    return out

NOTES='PNG 300 dpi; SVG vector except STFT raster cells. CSV contains plotted samples, not original raw recordings. Historical signal plots are only reproduced when the original file and complete result SHA-256 match. Model charts show archived summary values. Not field diagnostic validation.'

@router.get('/run/{run_id}')
def run_report(run_id:str,x_local:str=Header('')):
    w.local(x_local);r,o,state,items=run_bundle(run_id)
    return {'html':html_report.research_report(r,o,state,items),'replay':state,'figures':len(items),'id':r['id']}

@router.get('/run/{run_id}/charts')
def run_export(run_id:str,x_local:str=Header('')):
    w.local(x_local);r,o,state,items=run_bundle(run_id,300,True)
    files=plot_data(o)
    m,ms=verified_step(r,'model')
    if ms=='verified':
        d=m['output'];files['data/model_predictions.csv']=csv_bytes(d['heads'],d['rows'])
        if d.get('comparison'):
            c=d['comparison'];files['data/model_label_comparison.csv']=csv_bytes(c['heads'],c['rows'])
    files['manifest.json']=json.dumps({'experiment':r,'signal_replay':state,'figures':[{'id':x['name'],'title':x['title'],'caption':x['caption']} for x in items]},ensure_ascii=False,indent=2)
    files['README.txt']=NOTES
    # Include report alongside chart sources for an offline reproducible bundle.
    files['report.html']=html_report.research_report(r,o,state,items)
    return archive('FaultLab-'+r['id'],files,items)

@router.get('/compare')
def compare_report(ids:str,x_local:str=Header('')):
    w.local(x_local);rows,groups,items=compare_bundle(ids)
    return {'html':html_report.comparison_report(rows,groups,items),'figures':len(items),'groups':len(groups)}

@router.get('/compare/export')
def compare_export(ids:str,x_local:str=Header('')):
    w.local(x_local);rows,groups,items=compare_bundle(ids,300,True)
    files={'comparison.html':html_report.comparison_report(rows,groups,items),'README.txt':NOTES+' Comparison keeps records separate; no pooled accuracy or causal conclusions.',
          'manifest.json':json.dumps({'records':rows,'compatible_signal_groups':[[x['id'] for x in g] for g in groups]},ensure_ascii=False,indent=2)}
    files['data/signal_comparison.csv']=csv_bytes(['group','id','source','channel','unit','count','fs','mean','rms','std','kurtosis','crest','peak_to_peak'],([i,r['id'],r['source']['id']]+[r['signal'][k] for k in ('channel','unit','count','fs','mean','rms','std','kurtosis','crest','peak_to_peak')] for i,g in enumerate(groups,1) for r in g))
    files['data/bearing_comparison.csv']=csv_bytes(['id','source','label','model','training_run_id','window','correct','total','fraction'],([r['id'],r['source']['id'],r['model']['label'],a['name'],(r['model'].get('artifact') or {}).get('id'),r['model'].get('window'),a['correct'],a['total'],a['rate']] for r in rows if r['model'] for a in r['model']['accuracy'] or []))
    files['data/diesel_comparison.csv']=csv_bytes(['id','source','method','training_run_id','tn','fp','fn','tp','recall','fpr'],([r['id'],r['source']['id'],r['model']['method'],(r['model'].get('artifact') or {}).get('id')]+[r['model']['counts'][k] for k in ('tn','fp','fn','tp')]+[r['model']['recall'],r['model']['fpr']] for r in rows if r['model'] and r['model']['counts']))
    return archive('FaultLab-comparison',files,items)
