# Tia lửa 1.200 năm

[Film and shot instructions](../../blender/tia-lua-1200-nam/README.md) · [assembly card](../../blender/tia-lua-1200-nam/tasks/C7.md)

The owner has not approved the script, storyboard or pictures. The files `script.json`, `storyboard.json` and `narration.json` come from
`python3 blender/tia-lua-1200-nam/tools/export_project.py`. Never edit those exports by hand. The sources for the people, fire,
relighting and ember listed in `resources.json` are the film's `kits/world`, `kits/pyro` and `kits/ember`.

## Render a private draft

Run from the studio root after `npm ci` and the film setup. The repository is public. Keep inputs and recordings in a dedicated private
folder outside the checkout. Remotion can serve **all files** under `--public-dir` during rendering. Point it only at this film's inputs.
The output folder `out/` is ignored. Share review files only through `./tia share C7`.

```sh
blender/tia-lua-1200-nam/tia film --previs --preset draft --jobs 4
media="$(mktemp -d)"
cp blender/tia-lua-1200-nam/out/film-draft-previs.mp4 "$media/board.mp4"
npx remotion render Project-tia-lua-1200-nam-Main out/board.mp4 --public-dir="$media" --props='{"film":"board.mp4"}'
npx remotion still Project-tia-lua-1200-nam-Cover out/cover.png --public-dir="$media" --props='{"film":"board.mp4"}'
```

The film is 1920 × 1080 at 30 fps. The last frame is 3479. Use footage without burned-in words, in film order, with no extra frame
at the join. The single-frame cover uses the S17 bloom. Scene compositions such as `Project-tia-lua-1200-nam-Scene-s03-s04`
keep global speech and label times. Their frame numbers start at zero. Without a source the edit shows shot IDs and time on a dark field.

## Replace the media

Pass an external JSON file to `--props` for both the main film and scene previews. Each path is relative to the private directory
or an HTTP(S) URL. Use either `film` for one continuous file or `clips` for the folder containing `s01.mp4` through `s28.mp4`.
Every clip begins at its cut in [film.json](../../blender/tia-lua-1200-nam/film.json). Embedded sound is always muted.

```json
{
  "clips": "shots",
  "timing": "timing.json",
  "audio": {
    "voice": "voice.wav",
    "music": "music.wav",
    "beat": "beat.wav",
    "hits": "hits.wav",
    "texture": "texture.wav"
  }
}
```

- All audio tracks are optional, aligned at film zero, including pauses. Use stereo 48 kHz files with enough headroom to sum.
  [Sound.tsx](Sound.tsx) sets preview levels and ducks music and texture when the voice is present. For delivery, master the original
  stems and voice with the sound kit and mux once. The Remotion preview has no mastering limiter.
- Omit `timing` for estimated words. Supply [studio narration lines](../../core/audio/README.md) in a JSON object with a `lines` array.
  The lowercase ID matches the script. Times are seconds, `start` is absolute in the film (defaults to the planned start), and each word
  is relative to its line. Supply the displayed tokens with punctuation. Any missing lines keep their planned timings. Example for testing
  with illustrative values only:

```json
{
  "lines": [{
    "id": "l11", "start": 43.1, "duration": 0.5, "timing": "recognition",
    "words": [{"text": "Stronti.", "start": 0.1, "end": 0.4}]
  }]
}
```

Text uses the REALISTIC font set (Be Vietnam Pro and Lora, SIL OFL 1.1 via the studio's installed Fontsource packages).
