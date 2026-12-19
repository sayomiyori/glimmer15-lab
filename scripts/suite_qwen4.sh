#!/bin/bash
# Env: LAB (work dir with gguf/, dflash/, bench/, results/), LLAMA_BIN, CUDA13_LIBS, SEPPIA, QWEN_GGUF, QWEN_DRAFTER, MAIN_BRAIN_UNIT (multigpu only)
cd "${LAB:?set LAB}"; M=qwen4-35b-a3b
Q=$QWEN_GGUF
KV="-ngl 99 -fa on -c 131072 -ctk q8_0 -ctv q8_0"
rm -f results/qwen4_llamacpp_off_* results/suite5.log
suite() { name=$1; U=$3; export REASONING_EFFORT=$2; T="timeout 1500"
  $T python3 bench/short_code.py $U $M $name > results/${name}_short_code.txt 2>&1
  $T python3 bench/btree.py $U $M $name > results/${name}_btree.txt 2>&1
  $T python3 bench/refusal.py $U $M > results/${name}_refusal.txt 2>&1
  $T python3 bench/needle.py $U $M 100000 > results/${name}_needle100k.txt 2>&1
  $T python3 bench/humaneval_probe.py $U $M $name > results/${name}_humaneval.txt 2>&1
  echo "DONE $name" >> results/suite5.log; }
bash srv.sh qwen4_llamacpp $Q $KV > /tmp/srv_q4l.out 2>&1 && suite qwen4_llamacpp_off off http://127.0.0.1:8013 || echo "FAILED qwen4_llamacpp" >> results/suite5.log
pkill -f "llama-server.*--port 8013"; sleep 5
nohup $SEPPIA/bin/seppia serve $Q --drafter dflash2 --drafter-path $QWEN_DRAFTER --quant kv=seal2 --embed-host --ctx 131072 --model-id qwen4-35b-a3b --device 1 --host 127.0.0.1 --port 8023 > logs_seppia_qwen4.log 2>&1 < /dev/null &
for i in $(seq 1 90); do curl -s -m 2 127.0.0.1:8023/v1/models | grep -q qwen4 && break; sleep 2; done
if curl -s -m 2 127.0.0.1:8023/v1/models | grep -q qwen4; then
  suite qwen4_seppia_df2_off off http://127.0.0.1:8023; suite qwen4_seppia_df2_low low http://127.0.0.1:8023
else echo "FAILED seppia" >> results/suite5.log; tail -n 4 logs_seppia_qwen4.log >> results/suite5.log; fi
pkill -f "seppia serve.*--port 8023"; sleep 3
echo SUITE5DONE >> results/suite5.log