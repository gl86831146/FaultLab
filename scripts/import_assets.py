"""Verify or copy the published public-data manifest from an authorized local installation."""
import argparse, hashlib, json, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
entries=json.loads((ROOT/'data_manifest.json').read_text('utf8'))
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def verify(p,row):
    return p.is_file() and p.stat().st_size==row['bytes'] and sha(p)==row['sha256']
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--from',dest='source',type=Path,help='Path to your existing FaultLab directory, not a ZIP')
    args=parser.parse_args()
    if args.source:
        source=args.source.resolve()
        for row in entries:
            target=ROOT/row['path']; original=source/row['path']
            if target.exists() and not verify(target,row): raise SystemExit('Conflict, refusing overwrite: '+str(target))
            if not verify(original,row): raise SystemExit('Missing or mismatched source: '+str(original))
        for row in entries:
            target=ROOT/row['path']
            if not target.exists():
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(source/row['path'],target)
    missing=[row['path'] for row in entries if not verify(ROOT/row['path'],row)]
    if missing:
        print('Missing/mismatched ('+str(len(missing))+'):')
        print('\n'.join(missing))
        return 1
    print('All '+str(len(entries))+' public source files verified.')
    return 0
if __name__=='__main__': raise SystemExit(main())
