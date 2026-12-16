---
status: draft
last_verified: 2026-12-16
---

# Benchmark Qwen4 on Rig 2

## Eight-GPU baseline

The [baseline harness](../../infra/rig2/qwen4-bench/baseline.py) evaluates 25,600 synthetic input tokens on the eight-GPU Qwen4 worker. It runs one short warm-up per sampling mode, then measures CPU and GPU backend sampling. It records time to the first generated token, worker prefill, decode, CPU time, major faults, disk reads and draft acceptance where available.

Run during a reserved benchmark window from a private scratch directory on Rig 2, with permission to inspect the worker process. Copy `baseline.py` and `measure.py` there, then run `python3 baseline.py`. It generates `fixture.json` from synthetic Python on the first run. Keep that fixture for matched comparisons. The harness checks both slots for idleness between samples. The long calls still consume worker time, so keep ordinary traffic drained during measurement. Keep fixtures, result JSON and worker credentials on the rig.
