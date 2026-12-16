#!/bin/bash
set -eu
rt=$1
weights=$2
[[ -s trial/packed.so && -s trial/rows.so && -s "$rt/../kernels/libptq1.so" ]]
[[ ! -e armed ]]
uuid=$(nvidia-smi -i 6 --query-gpu=uuid --format=csv,noheader)
[[ "$uuid" == GPU-* && "$uuid" != *$'\n'* ]]
for rows in 512 3; do
    for mode in 0 1; do
        python3 livecheck.py
        printf %d "$mode" > mode
        ROWS=$rows CUDA_VISIBLE_DEVICES=$uuid PIPE_BEGIN=0 OCS_PTQ1_TILE=128 LD_LIBRARY_PATH=$rt LD_PRELOAD=$PWD/trial/packed.so:$PWD/trial/rows.so:$rt/../kernels/libptq1.so BENCH_FLAG=$PWD/mode ./rowsbench "$weights" 5120 17408 "$rows-$mode.f32" > "$rows-$mode.ms" 2>"$rows-$mode.log"
        if [[ $mode == 1 ]]; then
            if [[ $rows == 512 ]]; then grep '^AB MMQ ' "$rows-$mode.log"
            else grep '^AB MMVQ ' "$rows-$mode.log"; fi
        fi
    done
    cmp "$rows-0.f32" "$rows-1.f32"
    echo "identical $rows"
done
printf 0 > mode
