#!/bin/bash
# Adds the full data (plates, volumes, villagers, caches; about 7 GB on disk) and the newest source to a machine that ran setup.sh. Usage: bash full.sh
# A package is fetched again when it changed in the shared folder; packages fetched before 15:00Z on 2026-12-22 (empty marker) stay, except the plates, which are newer now.
set -e -o pipefail
F=/mnt/project-files/dragon-raid/farm; W=${W:-/home/user/work}; mkdir -p $W/dragon $W/film
for n in core mpfb mocap plates barley vol people cache; do
  v=$(cut -c1-64 $F/$n.d/sha256.txt 2>/dev/null || echo first); m=$W/dragon/.have_$n; old=$(cat $m 2>/dev/null || true)
  if [ -e $m ] && { [ "$old" = "$v" ] || { [ -z "$old" ] && [ $n != plates ]; }; }; then echo "$n ok"; continue; fi
  while [ ! -e $F/$n.d/complete ]; do echo "waiting for $n"; sleep 10; done
  case $n in core) z=;; mpfb|mocap) z=z;; *) z=J;; esac
  cat $F/$n.d/part_* | tar x${z}f - -C $W/dragon && echo "$v" > $m && echo "$n fetched"
done
for f in $F/vol2/*.tar.xz; do n=$(basename $f .tar.xz); [ -e $W/dragon/vol/$n/meta.json ] || { tar xJf $f -C $W/dragon/vol && echo "volume $n fetched"; }; done      # simulations made after the packages
mkdir -p $W/dragon/cache; for f in $F/cache2/*.pkl; do [ -s $W/dragon/cache/$(basename $f) ] || cp $f $W/dragon/cache/; done      # particle clouds of the newest source
tar xzf $F/src.tgz -C $W/film; export DRAGON_WORK=$W/dragon DRAGON_CACHE=$W/dragon/cache
cd $W/film/dragon-raid && $W/bpyenv/bin/python -c "import sys; from comp import scenes; from sim import vol; print('FULL READY')"
