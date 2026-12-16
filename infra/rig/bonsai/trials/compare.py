import json,os,time
from pathlib import Path
from bench import generate,tokens

if not __debug__ or os.environ.get('BENCH_PORT')!='19082':
    raise RuntimeError('Use the isolated trial worker with assertions enabled')
def run(mode,label,prompt,count):
    with open('mode','r+b',buffering=0) as f:
        if f.write(str(mode).encode())!=1:raise OSError('Could not update mode')
    print('starting',label,time.strftime('%T'),flush=True)
    ids,_=generate(label,prompt,count,True)
    Path(label+'.json').write_text(json.dumps(ids))
    return ids
def compare(ids,baseline):
    diff=next((i for i,(a,b) in enumerate(zip(ids,baseline)) if a!=b),min(len(ids),len(baseline)))
    print('identical prefix',diff,'of',len(ids),flush=True)
    return diff==len(ids)==len(baseline)
ref=json.loads(Path('second.json').read_text())['tokens']
warm=tokens[550:3110]
short=run(0,'warm-base',warm,32)
assert compare(run(1,'warm-pack',warm,32),short)
gok=compare(run(2,'warm-gqa',warm,32),short)
results={}
for mode,label in enumerate(('base','pack','gqa','both')):
    if mode==3 and not gok:break
    ids=run(mode,label,tokens,128)
    results[label]=ids
    ok=compare(ids,results['base'] if mode else ref)
    if mode in (0,1):assert ok
    if mode==2:gok=gok and ok
    if mode==3:assert ids==results['gqa']
print('complete',flush=True)
