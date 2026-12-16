---
status: draft
last_verified: 2026-12-16
---

# Benchmark Qwen4 on Rig 2

## Eight-GPU baseline

The [baseline harness](../../infra/rig2/qwen4-bench/baseline.py) evaluates 25,600 synthetic input tokens on the eight-GPU Qwen4 worker. It runs one short warm-up per sampling mode, then measures CPU and GPU backend sampling. It records time to the first generated token, worker prefill, decode, CPU time, major faults, disk reads and draft acceptance where available.

Run during a reserved benchmark window from a private scratch directory on Rig 2, with permission to inspect the worker process. Copy `baseline.py` and `measure.py` there, then run `python3 baseline.py`. It generates `fixture.json` from synthetic Python on the first run. Keep that fixture for matched comparisons. The harness checks both slots for idleness between samples. The long calls still consume worker time, so keep ordinary traffic drained during measurement. Keep fixtures, result JSON and worker credentials on the rig.

## Private placement comparison

Use the [placement harness](../../infra/rig2/qwen4-bench/placement.py) only after an operator has reserved the GPUs and started the dedicated trial worker on `127.0.0.1:19081` with a trial key. Worker startup, placement, and restoration are operator steps. Keep the model, slot count, context, and sampling settings fixed across placements. Use the synthetic token fixture from the baseline.

```sh
python3 placement.py --pid "$TRIAL_PID" --label five-gpu --backend cpu --key-file "$TRIAL_KEY_FILE"
```

Each invocation warms the model on 1,024 tokens and defaults to five cold runs at 25,600 tokens. Repeat for each placement using distinct labels and include a baseline placement on the same private port. Compare the median and range across runs. Confirm the regular worker is healthy after ending the reserved window.

The [December 16 read-only audit](../../evidence/captures/2026-12-16-qwen4-rig2-audit.html) records the observed queueing and cold prefill timings and proposes the order for subsequent trials.
