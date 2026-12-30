"""Shows pictures and clips to the owner without putting them into the public repository.

    ./tia share a2 out/sheet-look.png out/still-046.400-final.png out/s12-draft.mp4
    ./tia share --test                      can this machine do it at all?

They go to a PRIVATE repository of the owner, into a folder named after the card: pictures as JPEG (GitHub shows them), clips as they are; clips over 90 MB into a release of the same name.
The name comes from $TIA_SHARE, else from REPO below. With the program gh, if it is there and logged in; else with git, through a clone (the one beside this repository, if there is one).
It uses the login that the machine already has and never asks for one. A repository that is not private is refused. If GitHub says no: tell the owner, keep the files, go on with your card.
"""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REPO = os.environ.get("TIA_SHARE", "nhan452010-dot/tia-lua-renders")
PICTURES = {".png", ".jpg", ".jpeg", ".webp"}
LARGE = 90e6                                                         # GitHub refuses files over 100 MB in a repository


def run(*cmd: str, data: dict | None = None, may_fail: bool = False, cwd: Path | None = None) -> str | None:
    try:
        r = subprocess.run(cmd, input=json.dumps(data) if data else None, capture_output=True, text=True, cwd=cwd, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except FileNotFoundError:
        return None
    if r.returncode and not may_fail:
        sys.exit(f"GitHub said no: {(r.stderr or r.stdout).strip()[:500]}\nNothing more was sent. Tell the owner these words; keep the files.")
    return None if r.returncode else r.stdout.strip()


def private() -> tuple[bool, bool]:
    """(is it private, does gh work). Stops if that cannot be found out."""
    said = run("gh", "api", f"repos/{REPO}", "--jq", ".private", may_fail=True)
    if said is not None:
        return said == "true", True
    try:                                                             # a stranger sees only public repositories
        with urllib.request.urlopen(f"https://api.github.com/repos/{REPO}", timeout=20) as r:
            return bool(json.load(r)["private"]), False
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return True, False
        sys.exit(f"cannot find out whether {REPO} is private (api.github.com says {e.code}): nothing was sent")
    except OSError as e:
        sys.exit(f"cannot find out whether {REPO} is private (api.github.com: {e}): nothing was sent")


def by_gh(folder: str, files: list[Path]) -> None:
    for p in files:
        if p.stat().st_size > LARGE:
            if run("gh", "release", "view", folder, "--repo", REPO, may_fail=True) is None:
                run("gh", "release", "create", folder, "--repo", REPO, "--title", folder.upper(), "--notes", "Clips of this card.")
            run("gh", "release", "upload", folder, str(p), "--repo", REPO, "--clobber")
            print(f"https://github.com/{REPO}/releases/download/{folder}/{p.name}")
            continue
        where = f"repos/{REPO}/contents/{folder}/{p.name}"
        old = run("gh", "api", where, "--jq", ".sha", may_fail=True)
        run("gh", "api", "-X", "PUT", where, "--input", "-", data={"message": f"{folder}: {p.name}", "content": base64.b64encode(p.read_bytes()).decode(), **({"sha": old} if old else {})})
        print(f"https://github.com/{REPO}/blob/main/{folder}/{p.name}")


def by_git(folder: str, files: list[Path]) -> None:
    beside = HERE.parents[2] / REPO.split("/")[1]
    clone = beside if (beside / ".git").exists() else Path(os.environ.get("TIA_WORK", HERE / "out")) / "share"
    if not (clone / ".git").exists():
        run("git", "clone", "--quiet", "--depth", "1", f"https://github.com/{REPO}", str(clone))
    who = ["-c", "user.name=tia share", "-c", "user.email=noreply@github.com"]
    (clone / folder).mkdir(exist_ok=True)
    names = []
    for p in files:
        if p.stat().st_size > LARGE:                                 # join them again with: cat name.part-* > name
            run("split", "-b", str(int(LARGE)), "-d", str(p), str(clone / folder / f"{p.name}.part-"))
            names += sorted(q.name for q in (clone / folder).glob(f"{p.name}.part-*"))
        else:
            shutil.copyfile(p, clone / folder / p.name)
            names.append(p.name)
    run("git", "add", "--", *(f"{folder}/{n}" for n in names), cwd=clone)
    if run("git", "diff", "--cached", "--quiet", may_fail=True, cwd=clone) is None:
        run("git", *who, "commit", "--quiet", "-m", f"{folder}: {', '.join(names)}"[:200], cwd=clone)
    for _ in range(5):                                               # other accounts push at the same time
        if run("git", "push", "--quiet", "origin", "HEAD:main", may_fail=True, cwd=clone) is not None:
            break
        run("git", *who, "pull", "--quiet", "--rebase", "origin", "main", may_fail=True, cwd=clone)
    else:
        run("git", "push", "origin", "HEAD:main", cwd=clone)
    for n in names:
        print(f"https://github.com/{REPO}/blob/main/{folder}/{n}")


def main() -> None:
    a = sys.argv[1:]
    test = a[:1] == ["--test"]
    if not test and (len(a) < 2 or not re.fullmatch(r"[a-z]\d(-\w+)?", a[0].lower())):
        sys.exit(__doc__)
    files = [Path(p) for p in a[1:]]
    for p in files:
        if not p.is_file():
            sys.exit(f"no file {p}: nothing was sent")
    is_private, with_gh = private()
    if not is_private:
        sys.exit(f"{REPO} is public: nothing was sent")
    with tempfile.TemporaryDirectory() as tmp:
        if test:
            files = [Path(tmp) / "hello.txt"]
            files[0].write_text("This machine can hand over files.\n")
        for i, p in enumerate(files):
            if p.suffix.lower() in PICTURES:
                import cv2
                files[i] = Path(tmp) / f"{p.stem}.jpg"
                cv2.imwrite(str(files[i]), cv2.imread(str(p)), [cv2.IMWRITE_JPEG_QUALITY, 93])
        (by_gh if with_gh else by_git)("t0" if test else a[0].lower(), files)


if __name__ == "__main__":
    main()
