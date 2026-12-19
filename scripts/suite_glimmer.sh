#!/bin/bash
# Env: LAB (work dir with gguf/, dflash/, bench/, results/), LLAMA_BIN, CUDA13_LIBS, SEPPIA, QWEN_GGUF, QWEN_DRAFTER, MAIN_BRAIN_UNIT (multigpu only)
cd "${LAB:?set LAB}"; G=$PWD/gguf; D=$PWD/dflash/dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf
export GLIMMER_EFFORT=low; U=http://127.0.0.1:8013; M=muse-glimmer-1.5-30b
DF="--spec-type draft-dflash2 -md $D -ngld 99 --spec-draft-n-max 16"
KV="-ngl 99 -fa on -c 131072 -ctk q8_0 -ctv q8_0"
run() { name=$1; model=$2
  bash srv.sh $name $model $KV $DF > /tmp/srv_$name.out 2>&1 || { echo "FAILED $name" >> results/suite2.log; return; }
  python3 bench/short_code.py $U $M $name > results/${name}_short_code.txt 2>&1
  python3 bench/btree.py $U $M $name > results/${name}_btree.txt 2>&1
  python3 bench/refusal.py $U $M > results/${name}_refusal.txt 2>&1
  python3 bench/needle.py $U $M 100000 > results/${name}_needle100k.txt 2>&1
  python3 bench/humaneval_probe.py $U $M $name > results/${name}_humaneval.txt 2>&1
  grep -iE 'draft acceptance' logs_$name.log | tail -n 1 | sed 's/.*draft acceptance/draft acceptance/' > results/${name}_spec.txt
  echo "DONE $name" >> results/suite2.log; }
rm -f results/suite2.log
run glim_iq4_df2_n16_128k_kvq8 $G/Muse-Glimmer-1.5-30B-UD-IQ4_XS.gguf
run glim_q4kxl_df2_n16_128k_kvq8 $G/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf
echo SUITE2DONE >> results/suite2.log