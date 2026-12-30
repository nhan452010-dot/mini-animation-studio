# Rules for this folder (in addition to the AGENTS.md at the root)

- Read `README.md` here, then your card in `tasks/<CARD>.md`. Do that card and nothing else.
- Change only files the card lists; `./tia scope <CARD>` must pass. `film.json`, `film/`, `previs/`, `docs/`, `run.py`, `tools/` and every `api.py` name are frozen.
- The repository is public: no renders, no sound files, no recordings, no downloaded pictures, no fonts, no models from the internet. Everything is made by code here.
- No external generation tools (image, video, 3D, audio, voice). Not authorised by the owner.
- Realistic people are backlit silhouettes in all historic shots. No readable faces, no brands, no flags, no copied works, no text in the picture except what `film.json` lists.
- A picture depends on `t` and seeds only. No state, no clock, no unseeded random numbers.
- Never state that something looks good or was tested unless you rendered it, opened the picture and looked at it. Say "not checked" otherwise.
- Do not lower a test, a sample count or a picture size to make a check pass.
- Code: short, plain, comments say why. `.venv/bin/ruff check .` is clean (rules in `ruff.toml`), lines up to 180 characters. No new Python packages beyond `setup.sh`.
- Owner decisions (script, look, sound, release) are recorded only with the owner's own words.
