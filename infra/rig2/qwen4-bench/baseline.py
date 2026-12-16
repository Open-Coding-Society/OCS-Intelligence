"""Measure the existing eight-GPU Rig 2 worker during a reserved benchmark window."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from measure import fixture, get, run, worker

PORT = 8081
MODEL = 'qwen4:35b-a3b'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixture', type=Path, default=Path('fixture.json'))
    args = parser.parse_args()
    pid = int(subprocess.check_output(['systemctl', 'show', 'ocs-llama', '-p', 'MainPID', '--value']))
    key, devices = worker(pid)
    props = get(PORT, key, 'props')
    if len(devices) != 8 or props['model_alias'] != MODEL or props['total_slots'] != 2:
        raise RuntimeError('Expected the eight-GPU Qwen4 worker with two slots')
    if Path('armed').exists():
        raise RuntimeError('An isolated comparison is already armed in this directory')

    def check_idle():
        slots = get(PORT, key, 'slots')
        if len(slots) != 2 or any(slot['is_processing'] for slot in slots):
            raise RuntimeError('The Qwen4 worker is busy')

    for _ in range(5):
        check_idle()
        time.sleep(1)
    if args.fixture.exists():
        ids = json.loads(args.fixture.read_text())
    else:
        ids = fixture(PORT, key)
        with args.fixture.open('x') as output:
            json.dump(ids, output)
    if len(ids) != 25600 or any(type(token) is not int for token in ids):
        raise ValueError('Expected a 25,600-token synthetic fixture')
    runs = [
        ('warm', False, 1024, 24),
        ('probe', True, 1024, 24),
        ('base8', False, 25600, 160),
        ('gpu8', True, 25600, 160),
    ]
    for label, backend, depth, count in runs:
        check_idle()
        result = run(pid, PORT, key, label, ids[-depth:], backend, count)
        if result['backend'] is not backend:
            raise RuntimeError(f'Worker did not apply backend_sampling={backend} during {label}')
        time.sleep(1)
    print('baseline complete', flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Benchmark requires Python assertions')
    main()
