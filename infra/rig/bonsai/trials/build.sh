#!/bin/bash
set -eu
rt=$1
shift
g="$PWD/ggml"
nv=/usr/local/cuda-12.6/bin/nvcc
flags=(-std=c++17 --extended-lambda -DGGML_CUDA_USE_GRAPHS -arch=sm_61 -O3 -Xcompiler=-fPIC -I"$g/include" -I"$g/src" -I"$g/src/ggml-cuda")
for unit in "$@"; do
    echo "building $unit"
    case $unit in
        link) "$nv" -shared pt.o mmq.o rows.o pack.o -L"$rt" -lggml-cuda -lggml-base -cudart shared -ldl -o trial/packed.so ;;
        gqa) "$nv" "${flags[@]}" -shared gqa.cu -L"$rt" -lggml-cuda -lggml-base -ldl -cudart shared -o trial/gqa.so ;;
        pt) "$nv" "${flags[@]}" -Xcompiler=-fvisibility=hidden -c pt.cu -o pt.o ;;
        *) "$nv" "${flags[@]}" -c "$unit.cu" -o "$unit.o";;
    esac
done
echo OK
