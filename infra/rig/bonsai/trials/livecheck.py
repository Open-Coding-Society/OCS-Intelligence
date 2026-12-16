import subprocess,json,urllib.request
from pathlib import Path
def verify(slots):
    pid=subprocess.check_output(['systemctl','show','ocs-llama-b','-p','MainPID','--value'],text=True).strip()
    env=dict(x.split(b'=',1) for x in Path('/proc/'+pid+'/environ').read_bytes().split(b'\0') if b'=' in x)
    auth={'Authorization':'Bearer '+env[b'WORKER_API_KEY'].decode()}
    def get(path):return json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8082'+path,headers=auth),timeout=5))
    assert get('/health')['status']=='ok'
    if slots:
        ss=get('/slots');assert len(ss)==1 and all(s.get('is_processing') is False for s in ss)
    return pid
if __name__=='__main__':print('B ready and idle',verify(True))
