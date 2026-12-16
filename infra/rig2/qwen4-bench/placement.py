"""Measure an operator-started Rig 2 Qwen4 trial worker on 127.0.0.1:19081."""
import argparse
import json
from pathlib import Path
import re

from measure import get, run

PORT = 19081
MODEL = 'qwen4:35b-a3b'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pid', type=int, required=True)
    parser.add_argument('--label', required=True, help='Placement label, such as five-gpu')
    parser.add_argument('--key-file', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, default=Path('fixture.json'))
    parser.add_argument('--backend', choices=('cpu', 'gpu'), required=True)
    parser.add_argument('--repetitions', type=int, default=5)
    args = parser.parse_args()
    if args.pid < 1 or args.repetitions < 1 or not re.fullmatch(r'[a-zA-Z0-9_-]+', args.label):
        parser.error('Use a positive PID and repetition count and a plain placement label')

    argv = (Path('/proc') / str(args.pid) / 'cmdline').read_bytes().split(b'\0')
    for flag, expected in [(b'--host', b'127.0.0.1'), (b'--port', str(PORT).encode())]:
        if argv.count(flag) != 1 or argv[argv.index(flag) + 1] != expected:
            raise RuntimeError('Expected a dedicated trial worker on 127.0.0.1:19081')

    key = args.key_file.read_text().strip()
    if not key:
        raise ValueError('The private trial key file is empty')
    props = get(PORT, key, 'props')
    if props['model_alias'] != MODEL or props['total_slots'] != 2:
        raise RuntimeError('Expected Qwen4 with two slots on the private port')

    ids = json.loads(args.fixture.read_text())
    if len(ids) != 25600 or any(type(token) is not int for token in ids):
        raise ValueError('Expected the same 25,600-token synthetic fixture used for the baseline')
    backend = args.backend == 'gpu'
    prefix = f'{args.label}-{args.backend}'
    lengths = [1024] + [25600] * args.repetitions
    for index, depth in enumerate(lengths):
        slots = get(PORT, key, 'slots')
        if len(slots) != 2 or any(slot['is_processing'] for slot in slots):
            raise RuntimeError('The private trial worker is busy')
        name = f'{prefix}-{index}' if index else f'{prefix}-warm'
        result = run(args.pid, PORT, key, name, ids[-depth:], backend, 160 if index else 24)
        if result['backend'] is not backend:
            raise RuntimeError(f'Worker did not apply backend_sampling={backend}')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Benchmark requires Python assertions')
    main()
