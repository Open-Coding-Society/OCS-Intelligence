import json,os,struct,time,urllib.request,sys
from pathlib import Path

tokens=list(struct.unpack('<25600i',Path('tokens-25600.bin').read_bytes()))
port = int(os.environ['BENCH_PORT'])
if not 1024 <= port <= 65535 or port == 8082:
    raise ValueError('BENCH_PORT must be a private staging port distinct from Service B')
headers={'Authorization':'Bearer '+os.environ['WORKER_API_KEY'],'Content-Type':'application/json'}
def generate(label, prompt, count, cold=False):
    payload=dict(prompt=prompt,temperature=0,n_predict=count,stream=True,return_tokens=True,ignore_eos=True)
    if cold:payload['cache_prompt']=False
    request=urllib.request.Request('http://127.0.0.1:'+str(port)+'/completion',data=json.dumps(payload).encode(),headers=headers)
    start=time.monotonic()
    ids=[]
    timings=None
    with urllib.request.urlopen(request,timeout=240) as response:
        for line in response:
            if not line.startswith(b'data: '):continue
            message=json.loads(line[6:])
            if 'error' in message:raise RuntimeError('completion failed')
            if message.get('tokens'):
                last=time.monotonic()
                if not ids:first=last
                ids.extend(message['tokens'])
            if message.get('timings'):timings=message['timings']
    assert timings and len(ids)==count,(label,len(ids))
    cached=timings['cache_n']
    result=dict(label=label,depth=len(prompt),cached=cached,evaluated=timings['prompt_n'],ttft=round(first-start,3),decode=round((count-1)/(last-first),2),generated=len(ids),prefill=round(timings['prompt_per_second'],2),drafted=timings.get('draft_n'),accepted=timings.get('draft_n_accepted'))
    print(json.dumps(result),flush=True)
    assert cached+timings['prompt_n']==len(prompt)
    if cold:assert not cached
    return ids,cached
