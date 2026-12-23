#!/bin/bash
# Shares the full-size film between any number of machines. Usage: bash queue.sh NAME [START]      NAME: a word of its own for every machine; START: place in the list where this machine begins to look (0-47)
# ONLY="S04 S01" takes the pieces of these shots only. Trial at small size: SCALE=.25 FINAL=/mnt/project-files/dragon-raid/farm/trial ONLY=S04 bash queue.sh NAME
# A machine claims a piece with a small file in farm/final/claims, waits until every other machine can see it, and keeps the piece when its claim is the oldest. Claims without a sign of life for 15 minutes are free again. Finished pieces are skipped: the script can be stopped and started at any time, on any machine.
N=$1; I=${2:-0}; F=/mnt/project-files/dragon-raid/farm; X=${FINAL:-$F/final}; C=$X/claims; H=$(cd "$(dirname "$0")" && pwd); mkdir -p $C; [ -n "$N" ] || { echo "name missing"; exit 1; }
JOBS=(); for q in S09:120:15 S10:88:11 S08:165:24 S07:165:28 S06:90:30 S02:135:45 S03:135:45 S05:135:45 S04:90:45 S01:150:75; do IFS=: read s n k <<< "$q"; for ((a=0; a<n; a+=k)); do JOBS+=("$s:$a:$((a+k<n ? a+k : n))"); done; done
[ -z "$ONLY" ] || { K=("${JOBS[@]}"); JOBS=(); for j in "${K[@]}"; do [[ " $ONLY " = *" ${j%%:*} "* ]] && JOBS+=("$j"); done; }
[ "$N" = list ] && { printf '%s\n' "${JOBS[@]}"; exit; }
ready() { IFS=: read s a b <<< "$1"; local m=$(((a+b+1)/2)); [ -s $X/${s}_$(printf %04d $a).mp4 ] && [ -s $X/${s}_$(printf %04d $m).mp4 ]; }
rival() { local p f t; for p in $C/${1//:/_}.*; do f=${p##*.}; [ -e "$p" ] && [ "$f" != "$N" ] || continue; read t u < $p; [ -n "$u" ] && [ $(($(date +%s)-u)) -lt 900 ] || continue; [ -z "$2" ] && return 0; { [ "$t" -lt "$2" ] || { [ "$t" = "$2" ] && [[ "$f" < "$N" ]]; }; } && return 0; done; return 1; }      # a living claim of another machine (older than time $2)
m=; b=; trap '[ -z "$b" ] || kill $b 2>/dev/null; [ -z "$m" ] || rm -f "$m"' EXIT; trap 'exit 1' INT TERM      # a machine that is stopped gives its piece back
while :; do
  left=0; did=0
  for ((k=0; k<${#JOBS[@]}; k++)); do
    j=${JOBS[$(((k+I)%${#JOBS[@]}))]}; ready $j && continue; left=$((left+1)); rival $j "" && continue
    m=$C/${j//:/_}.$N; t=$(date +%s); echo "$t $t" > $m; sleep 20; if ready $j || rival $j $t; then rm -f "$m"; m=; continue; fi
    ( while sleep 120; do echo "$t $(date +%s)" > $m; done ) & b=$!
    PIECE=999 bash $H/final.sh $j; r=$?; kill $b; wait $b 2>/dev/null; b=; rm -f "$m"; m=; did=1; [ $r = 0 ] || { echo "FAILED: $j"; exit 1; }; sleep 12; break
  done
  [ $left = 0 ] && { echo "ALL PIECES DONE"; exit; }; [ $did = 0 ] && { echo "$left pieces left, all claimed by others"; sleep 120; }
done
