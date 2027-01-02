#!/usr/bin/env bash
# Everything a machine needs for this film. Safe to run again. About five minutes and 3 GB on a new Ubuntu machine.
set -euo pipefail
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../.." && pwd)
as_root() { if [ "$(id -u)" = 0 ]; then "$@"; elif command -v sudo >/dev/null; then sudo "$@"; else echo "need root for: $*" >&2; return 1; fi; }

# system: ffmpeg, a C++ compiler (realkit compiles small helpers), the libraries that Blender links to
want="ffmpeg g++ libgl1 libegl1 libxi6 libxrender1 libxfixes3 libxxf86vm1 libxkbcommon0 libsm6 libice6 libgomp1"
missing=$(for p in $want; do dpkg -s "$p" >/dev/null 2>&1 || echo "$p"; done)
if [ -n "$missing" ]; then
  as_root apt-get update -qq
  # shellcheck disable=SC2086
  as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends $missing
fi

# Python 3.13: Blender 5.3 as a module runs on no other version.
# Some systems have python3.13 without ensurepip (Debian, the Codex machines): then uv makes the environment, also over a half made one.
if ! "$here/.venv/bin/python" -m pip --version >/dev/null 2>&1; then
  if python3.13 -c "import ensurepip" >/dev/null 2>&1; then
    python3.13 -m venv "$here/.venv"
  else
    export PATH="$HOME/.local/bin:$PATH"
    command -v uv >/dev/null || python3 -m pip install --quiet --user uv || python3 -m pip install --quiet --user --break-system-packages uv
    uv venv --python "$(command -v python3.13 || echo 3.13)" --seed --allow-existing "$here/.venv"
  fi
fi
"$here/.venv/bin/python" -m pip install --quiet --upgrade pip
"$here/.venv/bin/python" -m pip install --quiet -r "$root/styles/realistic/blender/requirements.txt" ruff

# the fonts of the captions (SIL Open Font License), into TIA_WORK/fonts
(cd "$here" && .venv/bin/python -c "from kits.words.letters import fetch; fetch()")

"$here/tia" check --quick
echo "ready: cd blender/tia-lua-1200-nam && ./tia still 66.5 --preset draft"
