#!/bin/bash
# Env: LAB (work dir with gguf/, dflash/, bench/, results/), LLAMA_BIN, CUDA13_LIBS, SEPPIA, QWEN_GGUF, QWEN_DRAFTER, MAIN_BRAIN_UNIT (multigpu only)
# usage: srv.sh <name> <model> [extra llama-server args...]   (GPU via $GPU, default 1; port 8013)
B=$LLAMA_BIN
export LD_LIBRARY_PATH=$B:$SEPPIA/lib:$CUDA13_LIBS CUDA_VISIBLE_DEVICES=${GPU:-1}
N=$1; M=$2; shift 2
pkill -f "llama-server.*--port 8013" 2>/dev/null; sleep 3
setsid nohup $B/llama-server -m $M --host 127.0.0.1 --port 8013 --jinja -kvu "$@" > $LAB/logs_$N.log 2>&1 < /dev/null &
for i in $(seq 1 150); do curl -s -m 2 127.0.0.1:8013/health | grep -q ok && break; sleep 2; done
curl -s -m 2 127.0.0.1:8013/health | grep -q ok || { echo FAILED $N; tail -n 15 $LAB/logs_$N.log | cut -c1-200; exit 1; }
# guard: the model must be on GPU, otherwise llama.cpp silently runs on CPU
U=$(nvidia-smi -i ${GPU:-1} --query-gpu=memory.used --format=csv,noheader,nounits)
[ "$U" -gt 4000 ] || { echo "CPU_FALLBACK $N (gpu mem ${U} MiB)"; exit 1; }
echo UP $N gpu_mem=${U}MiB