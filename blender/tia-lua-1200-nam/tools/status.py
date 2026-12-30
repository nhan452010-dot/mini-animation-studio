"""Who has done what:   ./tia status      Read from the files, so nobody has to keep a list."""
import json

from scope import HERE, card


def main() -> None:
    film = json.loads((HERE / "film.json").read_text(encoding="utf-8"))
    done = {s["id"]: (HERE / "shots" / s["id"].lower() / "shot.py").exists() for s in film["shots"]}
    seconds = sum(s["t1"] - s["t0"] for s in film["shots"] if done[s["id"]])
    for path in sorted((HERE / "tasks").glob("[A-Z][0-9].md")):
        c = card(path.stem)
        shots = [s["id"] for s in film["shots"] if s["card"] == path.stem]
        state = " ".join(f'{i} {"real" if done[i] else "storyboard"}' for i in shots)
        report = "report" if (HERE / "tasks" / "reports" / f"{path.stem.lower()}.md").exists() else "no report yet"
        print(f'{path.stem}  {c["title"][:58]:58}  {report:14} {state}')
    asked = sorted((HERE / "tasks" / "requests").glob("*.md"))
    print(f'\n{sum(done.values())} of {len(done)} shots are real, {seconds:g} of {film["seconds"]:g} seconds. Open requests: {", ".join(p.stem for p in asked) or "none"}')


if __name__ == "__main__":
    main()
