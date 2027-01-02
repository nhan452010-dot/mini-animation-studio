"""Writes script.json, storyboard.json and narration.json of projects/tia-lua-1200-nam/ from film.json, the SHOT.md files and docs/SOURCES.md.

    python3 tools/export_project.py       again after every change of a caption, a time or a shot description

The film has one source of truth, and it is here. The studio's project folder only repeats it in the form that `npm run project:check` understands.
The film has no voice. Its "lines" there are the captions, and narration.json only holds their times: c01 is the first caption of film.json.
A caption that stays across a cut joins its shots into one scene (s27-s28), because the studio keeps a line inside its scene.
brief.json, project.json and resources.json are written by hand.
"""
import json
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TO = HERE.parents[1] / "projects" / HERE.name
READ = "2026-12-30"
STORY = {"S23"}                                                      # cites a source for the real thing behind it, but is invented itself
SILENCE = [(25.32, 25.75), (44.78, 45.0), (59.0, 59.5)]              # docs/SOUND.md: nothing at all
BLACK = [(44.78, 45.0), (59.0, 59.5), (64.2, 64.5)]


def plain(s: str) -> str:
    """Markdown to one line of plain text."""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", s)).strip()


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40].strip("-")


def sources() -> tuple[list, dict]:
    """The table of docs/SOURCES.md: what each link supports, and which shots rest on it."""
    found, shots, last = {}, {}, []
    for row in (HERE / "docs" / "SOURCES.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if not row.startswith("|") or len(cells) != 4 or not re.match(r"S\d\d", cells[0]):
            continue
        ids = []
        for title, url in re.findall(r"\[([^\]]+)\]\((\S+?)\)(?=[\s,;:.)]|$)", cells[2]):
            key = next((k for k, v in found.items() if v["url"] == url), slug(title))
            if key in found:
                found[key]["supports"] += " · " + plain(cells[1])
            else:
                found[key] = {"id": key, "title": title, "url": url, "accessed": READ, "supports": plain(cells[1])}
            ids.append(key)
        last = ids or (last if cells[2] == "same" else [])
        m = re.match(r"S(\d\d)(?:(?: to |, )S(\d\d))?", cells[0])
        for n in range(int(m[1]), int(m[2] or m[1]) + 1):
            shots[f"S{n:02d}"] = list(last)
    return list(found.values()), shots


def parts(text: str) -> dict:
    """SHOT.md: '**Name.** text' paragraphs."""
    return {m[1].lower(): plain(m[2]) for m in re.finditer(r"^\*\*([^*]+?)\.\*\* (.+?)$", text, re.M)}


def captions(film: dict) -> list[dict]:
    """Each caption as one line of text, with the shot in which it begins."""
    out = []
    for n, c in enumerate(film["captions"], 1):
        rows = [r["text"] if "count" not in r else r["text"].replace("#", f'{r["count"][0]} → {r["count"][1]}' if isinstance(r["count"][0], int) else f'{r["count"][0][1]} → {r["count"][-1][1]}') for r in c["rows"]]
        out.append({"id": f"c{n:02d}", "t0": c["t0"], "t1": c["t1"], "text": " ".join(rows), "rows": rows, "shot": next(s["id"] for s in film["shots"] if s["t0"] <= c["t0"] < s["t1"])})
    return out


def main() -> None:
    film = json.loads((HERE / "film.json").read_text(encoding="utf-8"))
    words = captions(film)
    links, of = sources()
    script = {
        "research": {"status": "done", "notes": "Pages opened and read on 30 December 2026. Limits of each claim: blender/tia-lua-1200-nam/docs/SOURCES.md."},
        "sources": links,
        "lines": [{"id": v["id"], "text": v["text"], "kind": "fact" if of.get(v["shot"]) and v["shot"] not in STORY else "story", "sources": of.get(v["shot"], [])} for v in words],
    }
    groups: list[list] = []
    for s in film["shots"]:
        if groups and any(v["t0"] < s["t0"] < v["t1"] for v in words):
            groups[-1].append(s)
        else:
            groups.append([s])
    scenes = []
    for g in groups:
        a, b = g[0]["t0"], g[-1]["t1"]
        text = [parts((HERE / "shots" / s["id"].lower() / "SHOT.md").read_text(encoding="utf-8")) for s in g]

        def told(*names: str) -> str:
            return " ".join((f'{s["id"]}: ' if len(g) > 1 else "") + " ".join(p[k] for k in names if k in p) for s, p in zip(g, text))
        still = {k: [[round(max(a, x) - a, 3), round(min(b, y) - a, 3)] for x, y in v if x < b and y > a] for k, v in (("black", BLACK), ("silence", SILENCE))}
        scenes.append({
            "id": "-".join(s["id"].lower() for s in g), "title": " · ".join(s["name"] for s in g), "purpose": told("feeling"), "visual": told("picture", "light"),
            "camera": told("camera"), "motion": told("cut in / out", "cut in", "cut out"), "sound": told("sound"),
            "onScreenText": [r for v in words if a <= v["t0"] < b for r in v["rows"]], "lines": [v["id"] for v in words if a <= v["t0"] < b],
            "timing": {"seconds": round(b - a, 3), "leadIn": 0, "gap": 0, "tail": 0},
            "intentional": {k: v for k, v in still.items() if v},
        })
    times = {"version": 1, "language": "vi", "lines": [{"id": v["id"], "start": v["t0"], "duration": round(v["t1"] - v["t0"], 3), "timing": "estimated"} for v in words]}
    TO.mkdir(parents=True, exist_ok=True)
    for name, data in (("script", script), ("storyboard", {"scenes": scenes}), ("narration", times)):
        (TO / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(TO / f"{name}.json")


if __name__ == "__main__":
    main()
