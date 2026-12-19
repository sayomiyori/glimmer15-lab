#!/bin/bash
# Env: LAB (work dir with gguf/, dflash/, bench/, results/), LLAMA_BIN, CUDA13_LIBS, SEPPIA, QWEN_GGUF, QWEN_DRAFTER, MAIN_BRAIN_UNIT (multigpu only)
# Sweep on GPU1: each line "name|model_file|extra args". Records short_code decode tok/s (3 runs) and spec stats.
cd "${LAB:?set LAB}"; G=$PWD/gguf; D=$PWD/dflash/dflash-Muse-Glimmer-1.5-30B-Q8_0.gguf
Q4=$G/Muse-Glimmer-1.5-30B-UD-Q4_K_XL.gguf; IQ=$G/Muse-Glimmer-1.5-30B-UD-IQ4_XS.gguf
export GLIMMER_EFFORT=${GLIMMER_EFFORT:-low}
OUT=results/sweep2_${GLIMMER_EFFORT}.tsv; printf "name\tdecode_avg\tmin\tmax\tspec_note\n" > $OUT
BASE="-ngl 99 -fa on -c 32768"
DF="--spec-type draft-dflash2 -md $D -ngld 99"
while IFS='|' read -r name model args; do
  [ -z "$name" ] && continue
  if ! bash srv.sh $name $model $args > /tmp/srv_$name.out 2>&1; then
    printf "%s\tFAILED\t\t\t%s\n" "$name" "$(tail -n 2 /tmp/srv_$name.out | tr '\n' ' ' | cut -c1-150)" >> $OUT; continue
  fi
  R=$(timeout 300 python3 bench/short_code.py http://127.0.0.1:8013 muse-glimmer-1.5-30b $name 2>&1 | python3 parse.py)
  NOTE=$(grep -iE 'draft acceptance' logs_$name.log | tail -n 1 | sed 's/.*draft acceptance/draft acceptance/' | cut -c1-110)
  printf "%s\t%s\t%s\n" "$name" "$R" "$NOTE" >> $OUT
done <<EOF
base_q4|$Q4|$BASE
df2_n3|$Q4|$BASE $DF --spec-draft-n-max 3
df2_n12|$Q4|$BASE $DF --spec-draft-n-max 12
df2_n16|$Q4|$BASE $DF --spec-draft-n-max 16
df2_n24|$Q4|$BASE $DF --spec-draft-n-max 24
df2_n32|$Q4|$BASE $DF --spec-draft-n-max 32
iq4_df2_n16|$IQ|$BASE $DF --spec-draft-n-max 16
iq4_df2_n24|$IQ|$BASE $DF --spec-draft-n-max 24
df2_n16_pmin|$Q4|$BASE $DF --spec-draft-n-max 16 --spec-draft-p-min 0.3
df2_n16_ctx128k_kvq8|$Q4|-ngl 99 -fa on -c 131072 -ctk q8_0 -ctv q8_0 $DF --spec-draft-n-max 16
df2_n16_ctx128k_kvq4|$Q4|-ngl 99 -fa on -c 131072 -ctk q4_0 -ctv q4_0 $DF --spec-draft-n-max 16
EOF
echo SWEEPDONE >> $OUT