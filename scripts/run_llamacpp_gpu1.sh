#!/bin/bash
# Launch llama.cpp on one GPU for the Glimmer probes. Adapt the paths.
# The CUDA 13 runtime dir must be on LD_LIBRARY_PATH, otherwise llama.cpp silently runs on CPU.
B=/path/to/llama.cpp/build/bin
CUDA13_LIBS=/path/to/cuda13/lib
export LD_LIBRARY_PATH=$B:$CUDA13_LIBS CUDA_VISIBLE_DEVICES=${GPU:-1}
exec $B/llama-server -m ${MODEL:-/path/to/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf} \
  -ngl 99 -fa on -c 32768 --host 127.0.0.1 --port 8013 --jinja "$@"