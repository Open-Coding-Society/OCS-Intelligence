"""Private per-shape prefill microbenchmark. Requires the rig's rowsbench binary."""
import hashlib,os,subprocess,sys,time,statistics
from pathlib import Path
from trials.livecheck import verify
base=Path(sys.argv[1])
rt=Path(os.environ['rt'])
gpu=subprocess.check_output(['nvidia-smi','-i','6','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
assert gpu.startswith('GPU-') and '\n' not in gpu
t0=time.monotonic()
for label,k,n in [('up',5120,17408),('down',17408,5120),('qkv',5120,10240)]:
    ref=None
    for rows in [512,256,1024,512]:
        while True:
            if time.monotonic()-t0>220: raise TimeoutError('busy')
            try:
                verify(True)
                break
            except AssertionError:
                time.sleep(3)
        env=dict(os.environ,CUDA_VISIBLE_DEVICES=gpu,LD_LIBRARY_PATH=str(rt),
                 LD_PRELOAD=str(rt.parent/'kernels/libptq1.so'),OCS_PTQ1_TILE='128',ROWS=str(rows))
        out=Path('sample.f32')
        r=subprocess.run(['./rowsbench',str(base/f'{label}.weights'),str(k),str(n),str(out)],
                         capture_output=True,env=env,text=True,timeout=45)
        if r.returncode or 'tile=128)' not in r.stderr: raise RuntimeError(r.stderr[-320:])
        assert out.stat().st_size==rows*n*4
        with out.open('rb') as fp: digest=hashlib.sha256(fp.read(256*n*4)).digest()
        if ref is None:ref=digest
        assert digest==ref
        ms=statistics.median(float(s.split()[1]) for s in r.stdout.splitlines()[3:])
        print(label,rows,round(ms,4),'ms',round(ms*512/rows,4),'per_512',flush=True)
