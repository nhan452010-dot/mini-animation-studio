#!/bin/bash
# Sets up one render machine for the dragon clip. Usage: bash setup.sh && bash full.sh        (about 3 minutes, then about 10 for the data)
# Needs: python3.13, g++, xz, about 12 GB of free disk. Everything goes to /home/user/work; no repository is touched.
set -e
F=/mnt/project-files/dragon-raid/farm; W=${W:-/home/user/work}; mkdir -p $W/dragon $W/film
if [ ! -x $W/bpyenv/bin/python ]; then
  python3.13 -m venv $W/bpyenv
  cp $F/bpy-5.3.1-cp313-cp313-manylinux_2_28_x86_64.whl /tmp/
  $W/bpyenv/bin/pip install -q -r $F/requirements.txt /tmp/bpy-5.3.1-cp313-cp313-manylinux_2_28_x86_64.whl
  rm -f /tmp/bpy-5.3.1-*.whl
fi
tar xzf $F/src.tgz -C $W/film
export DRAGON_WORK=$W/dragon DRAGON_CACHE=$W/dragon/cache; cd $W/film/dragon-raid && $W/bpyenv/bin/python -c "import bpy; from comp import comp; from shots import render_dragon; print('READY', bpy.app.version_string)"
