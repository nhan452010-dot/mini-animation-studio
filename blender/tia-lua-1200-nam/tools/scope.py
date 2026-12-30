"""Did this branch change only the files of its card?

    ./tia scope A2                         compares with origin/main, uncommitted files included
    ./tia scope --branch tia-lua/a2-gold   the card from the name of the branch, else from --title "tia-lua A2: ..." (as CI does)
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
FOLDER = "blender/tia-lua-1200-nam/"
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".exr", ".hdr", ".mp4", ".mov", ".webm", ".mkv", ".wav", ".mp3", ".flac", ".m4a", ".ogg", ".npz", ".npy", ".blend", ".zip"}


def git(*a: str) -> list[str]:
    out = subprocess.run(["git", "-C", str(HERE), *a], check=True, capture_output=True, text=True).stdout
    return [x for x in out.split("\0") if x]


def card(name: str) -> dict:
    """The head of a card: lines between the two '---', values in the form 'key: value' or a list of '- item'."""
    path = HERE / "tasks" / f"{name}.md"
    if not path.exists():
        sys.exit(f"no card {path}")
    head, out, key = path.read_text(encoding="utf-8").split("---")[1], {}, None
    for line in head.strip().splitlines():
        if line.lstrip().startswith("- "):
            out[key].append(line.strip()[2:].strip().strip('"'))
        else:
            key, value = (x.strip() for x in line.split(":", 1))
            out[key] = value or []
    return out


def fits(path: str, pattern: str) -> bool:
    full = pattern[1:] if pattern.startswith("/") else FOLDER + pattern
    rule = re.escape(full).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.fullmatch(rule, path) is not None


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("card", nargs="?")
    p.add_argument("--branch", default="")
    p.add_argument("--title", default="")
    p.add_argument("--base", default="origin/main")
    a = p.parse_args()
    base = git("merge-base", a.base, "HEAD")[0].strip()
    changed = set(git("diff", "--name-only", "-z", base)) | set(git("ls-files", "--others", "--exclude-standard", "--full-name", "-z", ":/"))
    bad = [f"{f}: pictures, sound, models and data stay out of the public repository" for f in sorted(changed) if f.startswith(FOLDER) and Path(f).suffix.lower() in MEDIA]
    name = (a.card or "").upper()
    if (a.branch or a.title) and not name:
        m = re.search(r"\btia-lua/([a-z]\d)\b", a.branch) or re.match(r"tia-lua:? ([a-z]\d)\b", a.title, re.I)
        name = m[1].upper() if m else ""
        if not name:
            print("neither the branch nor the title names a card: only checked for pictures and sound")
    if name:
        allowed = card(name)["files"] + [f"tasks/reports/{name.lower()}.md", f"tasks/requests/{name.lower()}-*.md"]
        bad += [f"{f}: belongs to somebody else (card {name} owns {', '.join(allowed)})" for f in sorted(changed) if not any(fits(f, q) for q in allowed)]
    for b in bad:
        print("WRONG ", b)
    print(f"{len(changed)} changed files, {'all allowed' if not bad else f'{len(bad)} not allowed'}")
    if name and FOLDER + "film.json" in changed:
        print(f"film.json counts as changed. If you never touched it, {a.base} is the wrong thing to compare with: run `git fetch origin`, or give --base.")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
