"""Read only the requested worker's timings. Never log request text or secrets."""
import hashlib
import json
import os
import time
import urllib.request
from pathlib import Path

def request(port,key,path,data=None,timeout=10):
    r=urllib.request.Request(f'http://127.0.0.1:{port}/'+path,
        headers={'Content-Type':'application/json','Authorization':'Bearer '+key},
        data=None if data is None else json.dumps(data).encode())
    return urllib.request.urlopen(r,timeout=timeout)

def get(port,key,path,data=None):
    with request(port,key,path,data) as r:return json.load(r)

def worker(pid):
    proc=Path('/proc')/str(pid)
    env=dict(x.split(b'=',1) for x in (proc/'environ').read_bytes().split(b'\0') if b'=' in x)
    return env[b'WORKER_API_KEY'].decode(),env[b'CUDA_VISIBLE_DEVICES'].decode().split(',')

def read_stats(pid):
    proc=Path('/proc')/str(pid)
    io=dict(line.split(': ') for line in (proc/'io').read_text().splitlines())
    # The parenthesized process name can contain spaces.
    fields = (proc/'stat').read_text().rsplit(')', 1)[1].split()
    major_faults = int(fields[9])
    cpu_ticks = int(fields[11]) + int(fields[12])
    return int(io['read_bytes']), major_faults, cpu_ticks

def fixture(port,key,seed=0):
    # Derived solely from synthetic Python. The suffix requests a long code continuation.
    src=''.join(f'def calc_{i+seed}(items, rate={i%23+1}):\n    """Return weighted values above {i%97}."""\n    return [x * rate for x in items if x > {i%97}]\n\n' for i in range(730))
    def encode(s):
        return get(port,key,'tokenize',dict(content=s,add_special=False,parse_special=True))['tokens']
    intro=encode("<|im_start|>user\nRead the following Python module.\n\n")
    end=encode("\nWrite pytest tests with edge cases and parameterized inputs for the first ten functions. Only provide code.\n<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"+chr(96)*3+"python\nimport pytest\n")
    ids=intro+encode(src)[:25600-len(intro)-len(end)]+end
    assert len(ids)==25600
    return ids

def run(pid,port,key,label,prompt,backend,count=160,cold=True):
    print(time.strftime('%T'),'BEGIN',label,len(prompt),count,flush=True)
    data=dict(prompt=prompt,temperature=0,n_predict=count,cache_prompt=not cold,stream=True,
              return_tokens=True,ignore_eos=True,seed=42,backend_sampling=backend)
    stats=read_stats(pid)
    start=time.monotonic()
    ids=[];timings={};settings={};stamps=[]
    with request(port,key,'completion',data,timeout=360) as r:
        for line in r:
            if not line.startswith(b'data: '):continue
            if line[6:].strip()==b'[DONE]':break
            j=json.loads(line[6:])
            if 'error' in j:raise ValueError('worker error')
            if j.get('tokens'):
                stamps.append(time.monotonic())
                ids.extend(j['tokens'])
            if j.get('timings'):timings=j['timings']
            if j.get('generation_settings'):settings=j['generation_settings']
    done=time.monotonic()
    reads,fault,cpu=[x-y for x,y in zip(read_stats(pid),stats)]
    assert len(ids)==count and len(stamps)>1,(len(ids),len(stamps))
    assert timings['prompt_n']+timings['cache_n']==len(prompt),timings
    if cold:assert timings['cache_n']==0
    result=dict(label=label,n=len(prompt),gen=len(ids),cached=timings['cache_n'],
        ttft=round(stamps[0]-start,3),prefill=round(timings['prompt_per_second'],2),
        decode=round((count-1)/(stamps[-1]-stamps[0]),2),wall=round(done-start,3),
        draft=timings.get('draft_n'),accept=timings.get('draft_n_accepted'),
        backend=settings.get('backend_sampling'),spec=settings.get('speculative.types'),
        readsMiB=round(reads/2**20,2),majflt=fault,cpu_s=round(cpu/os.sysconf('SC_CLK_TCK'),2),
        out=hashlib.sha256(bytes(str(ids),'ascii')).hexdigest()[:12])
    print(json.dumps(result),flush=True)
    Path(label+'.json').write_text(json.dumps([result,ids,timings]))
    return result
