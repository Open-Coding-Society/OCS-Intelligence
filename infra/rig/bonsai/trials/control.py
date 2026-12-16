from pathlib import Path
import json,subprocess,os,sys,time,urllib.request
from livecheck import verify
if not __debug__:
    raise RuntimeError('Benchmark requires Python assertions')
here=Path(__file__).resolve().parent
os.chdir(here)
unit='ocs-llama-b.service'
original=Path('/opt/ocs-bonsai/bank3-20261215-100130/launch.py')
override=Path('/run/systemd/system/ocs-llama-b.service.d/99-temporary-ab.conf')
config=f"""[Service]
ExecStart=
ExecStart=/usr/bin/python3 {here}/trial/launch.py 6,2,0 19082
WorkingDirectory={here}/trial
Environment=BENCH_FLAG={here}/mode
"""
def reload_b():
    subprocess.run(['systemctl','daemon-reload'],check=True)
    subprocess.run(['systemctl','restart',unit],check=True)
def check(idle):
    pid=verify(idle)
    assert str(original).encode() in Path(f'/proc/{pid}/cmdline').read_bytes().split(b'\0')
    return pid
def ready(private):
    for _ in range(150):
        try:
            if not private:return check(False)
            with urllib.request.urlopen('http://127.0.0.1:19082/health',timeout=2) as r:
                if json.load(r)['status']=='ok':return True
        except Exception:pass
        time.sleep(1)
    raise RuntimeError('B readiness timeout')
def restore():
    if not Path('armed').exists() or Path('restored').exists():return
    if override.exists():
        assert override.read_text()==config
        override.unlink()
    print('Restoring original B',flush=True)
    reload_b()
    print('Restored B',ready(False),flush=True)
    Path('restored').touch()
if len(sys.argv)>1:
    restore()
    sys.exit()
assert here.parent==original.parent.parent and here.name.startswith('trial.')
assert not override.exists() and not Path('armed').exists()
assert (here/'trial').resolve() == here/'trial'
assert (here/'trial/launch.py').is_file()
assert (here/'tokens-25600.bin').stat().st_size == 25600*4
assert len(json.loads(Path('second.json').read_text())['tokens'])==128
for lib in ['packed','gqa']:
    assert Path('trial/'+lib+'.so').stat().st_size>0
assert os.environ['WORKER_API_KEY']
pid=check(True)
for _ in range(6):
    time.sleep(1)
    assert check(True)==pid
Path('mode').write_bytes(b'0')
override.parent.mkdir(parents=True,exist_ok=True)
try:
    Path('armed').touch()
    with override.open('x') as f:f.write(config)
    print('Isolating idle B',pid,flush=True)
    reload_b()
    ready(True)
    subprocess.run([sys.executable,'compare.py'],env=dict(os.environ,BENCH_PORT='19082'),check=True,timeout=710)
finally:
    restore()
