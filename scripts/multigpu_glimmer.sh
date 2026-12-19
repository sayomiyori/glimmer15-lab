#!/bin/bash
# Env: LAB (work dir with gguf/, dflash/, bench/, results/), LLAMA_BIN, CUDA13_LIBS, SEPPIA, QWEN_GGUF, QWEN_DRAFTER, MAIN_BRAIN_UNIT (multigpu only)
# 2-GPU tests on GPUs 0+1. Temporarily stops the main brain (the main serving unit on GPU 0) and ALWAYS restores it.
cd "${LAB:?set LAB}"; G=$PWD/gguf; D=$PWD/dflash/dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf
LOG=results/multigpu.log; : > $LOG
B=$LLAMA_BIN
export LD_LIBRARY_PATH=$B:$SEPPIA/lib:$CUDA13_LIBS
export GLIMMER_EFFORT=low; U=http://127.0.0.1:8013; M=muse-glimmer-1.5-30b
restore() {
  pkill -f "llama-server.*--port 8013"; sleep 5
  systemctl --user start $MAIN_BRAIN_UNIT
  for i in $(seq 1 60); do curl -s -m 2 127.0.0.1:8003/v1/models | grep -q qwen4 && break; sleep 2; done
  echo "RESTORED $(date -Is) active=$(systemctl --user is-active $MAIN_BRAIN_UNIT) models=$(curl -s -m 3 127.0.0.1:8003/v1/models | head -c 60)" >> $LOG
}
trap restore EXIT
echo "STOPPED $(date -Is)" >> $LOG
systemctl --user stop $MAIN_BRAIN_UNIT; sleep 6
nvidia-smi --query-gpu=index,memory.used --format=csv,noheader >> $LOG
two() { name=$1; model=$2; shift 2
  pkill -f "llama-server.*--port 8013"; sleep 4
  CUDA_VISIBLE_DEVICES=0,1 setsid nohup $B/llama-server -m $model --host 127.0.0.1 --port 8013 --jinja -ngl 99 -fa on "$@" > logs_$name.log 2>&1 < /dev/null &
  for i in $(seq 1 150); do curl -s -m 2 127.0.0.1:8013/health | grep -q ok && break; sleep 2; done
  curl -s -m 2 127.0.0.1:8013/health | grep -q ok || { echo "FAILED $name: $(tail -n 3 logs_$name.log | tr '\n' ' ' | cut -c1-250)" >> $LOG; return 1; }
  M0=$(nvidia-smi -i 0 --query-gpu=memory.used --format=csv,noheader,nounits); M1=$(nvidia-smi -i 1 --query-gpu=memory.used --format=csv,noheader,nounits)
  R=$(timeout 300 python3 bench/short_code.py $U $M $name 2>&1 | python3 parse.py)
  echo "$name | gpu0=${M0}MiB gpu1=${M1}MiB | decode avg/min/max: $R | $(grep -iE 'draft acceptance' logs_$name.log | tail -n 1 | sed 's/.*draft acceptance/draft acceptance/' | cut -c1-90)" >> $LOG; }
DF="--spec-type draft-dflash2 -md $D -ngld 99 --spec-draft-n-max 16"
KV="-c 131072 -ctk q8_0 -ctv q8_0"
two q8_layer_base $G/Muse-Glimmer-1.5-30B-Q8_0.gguf $KV -sm layer
two q8_layer_df2 $G/Muse-Glimmer-1.5-30B-Q8_0.gguf $KV -sm layer $DF
two q8_tensor_df2 $G/Muse-Glimmer-1.5-30B-Q8_0.gguf $KV -sm tensor $DF
two iq4_tensor_df2 $G/Muse-Glimmer-1.5-30B-UD-IQ4_XS.gguf $KV -sm tensor $DF
# full quality probes for Q8_0 (layer split + dflash2)
if two q8_layer_df2_full $G/Muse-Glimmer-1.5-30B-Q8_0.gguf $KV -sm layer $DF; then
  n=glim_q8_df2_n16_2gpu_128k_kvq8
  python3 bench/btree.py $U $M $n > results/${n}_btree.txt 2>&1
  python3 bench/refusal.py $U $M > results/${n}_refusal.txt 2>&1
  python3 bench/needle.py $U $M 100000 > results/${n}_needle100k.txt 2>&1
  python3 bench/humaneval_probe.py $U $M $n > results/${n}_humaneval.txt 2>&1
fi
echo MULTIGPUDONE >> $LOG