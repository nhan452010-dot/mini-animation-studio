#!/bin/bash
# The full-size film, piece by piece. Usage: bash final.sh S10:0:88 S02:0:135 ...      (SHOT:FIRST:LAST, worked off in this order); queue.sh shares the film between machines
# S10 from picture 88 on needs the element glass, which stays on the machine that simulated it.
# Trial at small size into another folder: SCALE=.25 FINAL=/tmp/trial bash final.sh S05:0:6
# Per piece: villagers, dragon, pictures, encoding, check. Only the encoded piece goes to the project folder; the layers stay on this machine and are deleted once the piece has passed its check.
# Can be stopped at any time and started again with the same arguments: finished pieces are skipped and finished layers of a started piece are used.
W=${W:-/home/user/work}; F=/mnt/project-files/dragon-raid/farm; X=${FINAL:-$F/final}; Z=${SCALE:-1}; export DRAGON_WORK=$W/dragon DRAGON_CACHE=$W/dragon/cache
R=${SRC:-$W/film/dragon-raid}; Y=$W/bpyenv/bin/python; L=$W/dragon/full_$Z; mkdir -p $X $L; cd $R || exit 1
cmp -s $F/dragon_hi.pkl $W/dragon/dragon.pkl || cp $F/dragon_hi.pkl $W/dragon/dragon.pkl
for f in $F/cache2/*.pkl; do [ -e $W/dragon/cache/$(basename $f) ] || cp $f $W/dragon/cache/; done

die() { echo "STOPPED: $1"; tail -n 4 $2; exit 1; }
count() { ffprobe -v error -count_packets -select_streams v -show_entries stream=nb_read_packets -of csv=p=0 $1 2>/dev/null; }
pictures() { OMP_NUM_THREADS=2 $Y comp/scenes.py $1 --frames $2:$3 --scale $Z --people $L/pp --dragon $L/pv --mp4 $L/tmp_$1_$(printf %04d $2).mp4 --crf 16 --preset slow --out $L/none > $L/log_pic_$1_$2.txt 2>&1; }

piece() {
  local s=$1 a=$2 b=$3 m=$((($2+$3+1)/2)) f t0=$SECONDS t1 t2 p q n e d=$3; local A=${s}_$(printf %04d $a).mp4 B=${s}_$(printf %04d $m).mp4
  if [ -s $X/$A ] && { [ $m -ge $b ] || [ -s $X/$B ]; }; then echo "$s $a-$b already there"; return; fi
  mkdir -p $L/pp/$s $L/pv/$s
  case $s in S06|S10) ;; *)      # villagers: two processes, every second frame each
    OMP_NUM_THREADS=2 $Y people/render.py $s $a $b --step 2 --scale $Z --spp 16 --threads 2 --shake $F/shake/shake_$s.npy --out $L/pp/$s --skip > $L/log_pp_$s.txt 2>&1 & p=$!
    OMP_NUM_THREADS=2 $Y people/render.py $s $((a+1)) $b --step 2 --scale $Z --spp 16 --threads 2 --shake $F/shake/shake_$s.npy --out $L/pp/$s --skip > $L/log_pp_${s}b.txt 2>&1 & q=$!
    wait $p || die "villagers $s" $L/log_pp_$s.txt; wait $q || die "villagers $s" $L/log_pp_${s}b.txt;; esac
  t1=$SECONDS
  [ $s = S10 ] && [ $d -gt 107 ] && d=107      # after that only fire is in front of the lens
  if [ $s = S10 ] && [ $b -gt 140 ]; then OMP_NUM_THREADS=4 $Y shots/render_dragon.py $s 50 51 --scale $Z --spp 16 --threads 4 --lod hi --out $L/pv/$s > $L/log_pv_$s.txt 2>&1 || die "dragon $s" $L/log_pv_$s.txt; fi      # the pose in the dark at the end (STARE)
  case $s in S05|S06|S07|S08|S09|S10) if [ $a -lt $d ]; then OMP_NUM_THREADS=4 $Y shots/render_dragon.py $s $a $d --scale $Z --spp 16 --threads 4 --lod hi --out $L/pv/$s > $L/log_pv_$s.txt 2>&1 || die "dragon $s" $L/log_pv_$s.txt; fi;; esac
  t2=$SECONDS
  pictures $s $a $m & p=$!; q=; if [ $m -lt $b ]; then pictures $s $m $b & q=$!; fi
  wait $p || die "pictures $s" $L/log_pic_${s}_$a.txt; [ -z "$q" ] || wait $q || die "pictures $s" $L/log_pic_${s}_$m.txt
  n=$(count $L/tmp_$A); [ "$n" = $((m-a)) ] || die "piece $A holds $n of $((m-a)) pictures" $L/log_pic_${s}_$a.txt
  if [ $m -lt $b ]; then e=$(count $L/tmp_$B); [ "$e" = $((b-m)) ] || die "piece $B holds $e of $((b-m)) pictures" $L/log_pic_${s}_$m.txt; fi
  for f in $A $B; do [ -s $L/tmp_$f ] || continue; cp $L/tmp_$f $X/part_$f && [ "$(stat -c %s $X/part_$f)" = "$(stat -c %s $L/tmp_$f)" ] && mv $X/part_$f $X/$f || die "copy of $f" /dev/null; rm -f "$L/tmp_$f"; done
  for ((f=a; f<b; f++)); do rm -f "$L/pp/$s/$(printf %04d $f).npz" "$L/pv/$s/$(printf %04d $f).npz"; done
  echo "$s $a-$b done: villagers $((t1-t0)) s, dragon $((t2-t1)) s, pictures $((SECONDS-t2)) s, $(du -ch $X/$A $X/$B 2>/dev/null | tail -1 | cut -f1)"
}

for t in "$@"; do
  IFS=: read s a b <<< "$t"; case $s in S06) n=30;; S07|S08) n=28;; S09) n=20;; S10) n=16;; *) n=45;; esac; n=${PIECE:-$n}
  for ((i=a; i<b; i+=n)); do piece $s $i $((i+n<b ? i+n : b)); done
done
echo "QUEUE DONE: $*"
