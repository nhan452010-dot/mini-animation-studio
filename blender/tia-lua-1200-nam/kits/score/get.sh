#!/usr/bin/env bash
# Fetches the recorded instruments into $TIA_SAMPLES (default ~/samples), about 9 GB. They never belong into this public repository. Safe to run again.
set -euo pipefail
to=${TIA_SAMPLES:-$HOME/samples}
mkdir -p "$to" && cd "$to"
[ -d sso ] || git clone -q --depth 1 https://github.com/peastman/sso sso
[ -d vsco ] || git clone -q --depth 1 https://github.com/sgossner/VSCO-2-CE vsco
if [ ! -d vcsl ]; then
  git clone -q --depth 1 --filter=blob:none --no-checkout https://github.com/sgossner/VCSL vcsl
  git -C vcsl sparse-checkout set --no-cone '/LICENSE' '/Chordophones/Zithers/Dan Tranh/' '/Chordophones/Zithers/Grand Piano, Steinway B/Sus/' '/Chordophones/Zithers/Harpsichord, Flemish/Sustains/' \
    '/Chordophones/Composite Chordophones/Concert Harp/' '/Aerophones/Edge-blown Aerophones/Baroque*Recorder/' '/Aerophones/Edge-blown Aerophones/Renaissance Organ/' '/Idiophones/' '/Membranophones/Struck Membranophones/'
  git -C vcsl checkout -q
fi
if [ ! -d epic-choir ]; then
  mkdir epic-choir.part
  for part in S A T B; do
    curl -fsSL -o "epic-choir.part/$part.zip" "https://github.com/thepok/epic-choir/releases/download/v1.0/epic-choir-v1.0-$part.zip"
    unzip -q -o "epic-choir.part/$part.zip" -d epic-choir.part && rm "epic-choir.part/$part.zip"
  done
  mv epic-choir.part epic-choir
fi
echo "ready: $to"
