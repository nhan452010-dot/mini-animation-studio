"""Writes script.json, storyboard.json and narration.json of projects/tia-lua-1200-nam/ from film.json, the SHOT.md files and docs/SOURCES.md.

    python3 tools/export_project.py       again after every change of a line, a time or a shot description

The film has one source of truth, and it is here. The studio's project folder only repeats it in the form that `npm run project:check` understands.
A line that is spoken across a cut joins its shots into one scene there (s03-s04), because the studio keeps a line inside its scene.
narration.json holds the planned times until the voice is recorded. brief.json, project.json and resources.json are written by hand.
"""
import json
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
TO = HERE.parents[1] / "projects" / HERE.name
READ = "2026-12-30"
STORY = {"L22", "L23"}                                               # cite a source for the real thing behind them, but are invented themselves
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
    """The table of docs/SOURCES.md: what each link supports, and which lines rest on it."""
    found, lines, last = {}, {}, []
    for row in (HERE / "docs" / "SOURCES.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in row.strip().strip("|").split("|")]
        if not row.startswith("|") or len(cells) != 4 or not re.match(r"L\d\d", cells[0]):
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
        spoken = re.match(r"(L\d\d)(?:(?: to |, )(L\d\d))?", cells[0])
        if spoken:
            a, b = int(spoken[1][1:]), int((spoken[2] or spoken[1])[1:])
            for n in range(a, b + 1):
                lines[f"L{n:02d}"] = list(last)
    return list(found.values()), lines


def parts(text: str) -> dict:
    """SHOT.md: '**Name.** text' paragraphs."""
    return {m[1].lower(): plain(m[2]) for m in re.finditer(r"^\*\*([^*]+?)\.\*\* (.+?)$", text, re.M)}


def main() -> None:
    film = json.loads((HERE / "film.json").read_text(encoding="utf-8"))
    links, of = sources()
    script = {
        "research": {"status": "done", "notes": "Pages opened and read on 30 December 2026. Limits of each claim: blender/tia-lua-1200-nam/docs/SOURCES.md."},
        "sources": links,
        "keepTogether": ["Thái hậu", "giả kim", "diêm tiêu", "thuốc trường sinh", "chuột đất", "pháo hoa", "Katakai", "sao băng", "nhịp tim"],
        "lines": [{"id": v["id"].lower(), "text": v["text"], "kind": "fact" if of.get(v["id"]) and v["id"] not in STORY else "story", "sources": of.get(v["id"], [])} for v in film["lines"]],
    }
    groups: list[list] = []
    for s in film["shots"]:
        if groups and any(v["t0"] < s["t0"] < v["t1"] for v in film["lines"]):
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
            "onScreenText": [x["text"] for x in film["labels"] if a <= x["t0"] < b], "lines": [v["id"].lower() for v in film["lines"] if a <= v["t0"] < b],
            "timing": {"seconds": round(b - a, 3), "leadIn": 0, "gap": 0, "tail": 0},
            "intentional": {k: v for k, v in still.items() if v},
        })
    voice = {"version": 1, "language": "vi", "lines": [{"id": v["id"].lower(), "start": v["t0"], "duration": round(v["t1"] - v["t0"], 3), "timing": "estimated"} for v in film["lines"]]}
    TO.mkdir(parents=True, exist_ok=True)
    for name, data in (("script", script), ("storyboard", {"scenes": scenes}), ("narration", voice)):
        (TO / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(TO / f"{name}.json")


if __name__ == "__main__":
    main()
