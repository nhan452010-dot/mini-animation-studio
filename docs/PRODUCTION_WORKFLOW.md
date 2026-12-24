# Production workflow

How a request becomes a finished video. Every video project lives in `projects/<id>/` as a few small data
files plus its scenes. The studio reads those files to work out what is done and what is next, so the
status never depends on someone's memory.

```sh
npm run project:new -- my-video --style <style-id> --duration 60 --title "…"
npm run project:status -- my-video      # the sixteen steps, and what to do next
npm run project:check                   # all projects; errors fail (also in CI), unfinished work does not
npm run project:render -- my-video      # preview, technical QA and a record of both
npm run project:approve -- my-video --gate storyboard --by <owner> --quote "<their words>"
npm run project:render -- my-video --quality production
```

`projects/sample-blue-sky/` is a complete example made with the neutral test style. It proves the process;
it is not artwork.

## The sixteen steps

| # | Step | Where | Finished when |
|---|---|---|---|
| 1 | Creative brief | `brief.json` | The owner's request is copied word for word; topic, audience, objective and key messages are filled in; every guess is listed in `assumptions` |
| 2 | Research | `script.json` → `research`, `sources` | Every line marked `fact` cites a source that was opened and read |
| 3 | Script | `script.json` → `lines` | One entry per sentence that is spoken or shown |
| 4 | Storyboard | `storyboard.json` | Every line is in exactly one scene, the length matches the target, **and the owner approved it** |
| 5 | Style Pack | `project.json` | The pack is installed and its exact version is locked |
| 6 | Find existing assets | `resources.json` | Each asset need lists what was searched |
| 7 | Find existing components | `resources.json` | The same for components, shaders, presets and engine capabilities |
| 8 | Decide what is missing | `resources.json` | Each need is `reuse`, `adapt`, `create` or `drop`, with a reason |
| 9 | Build the scenes | `index.ts`, `scenes/` | One component per storyboard scene; the project is listed in `projects/index.ts` (`project:new` does that) |
| 10 | Narration and audio | `narration.json`, `audio.json`, `assets/` | Every line is recorded and the music is set, as far as the brief wants them ([Audio](#audio)) |
| 11 | Preview render | `renders.json` | A preview exists that shows the current files |
| 12 | Technical QA | `qa/preview/` | No errors; each warning was looked at |
| 13 | Artistic QA | `reviews.json` | Someone watched the preview and scored it with the Style Pack's rubric; the score reaches the minimum and nothing is a critical failure |
| 14 | Revision | `reviews.json` | No open issues, **and the owner approved the preview** |
| 15 | Production render | `renders.json`, `qa/production/` | Rendered at full quality from the approved files, technical QA passed |
| 16 | Delivery | `project.json` | The owner has the file, new resources have a promotion decision, and status is `delivered` |

Steps may be prepared in parallel, and an agent may continue with work that can be undone while the owner
decides. Only one thing is blocked by the tools: a **production render is refused while an earlier step is
unfinished**.

### The two decisions of the owner

- **Storyboard**: cheap to change. Afterwards every change costs building and rendering time.
- **Preview**: the last look before the slow full-quality render.

`project:approve` records the owner's own words with a fingerprint of what they saw. If the brief, script or
storyboard changes later, the storyboard approval becomes outdated and the status says so. Any change in the
project's folder that can affect the picture does the same to the preview approval. **An agent never records an
approval that the owner did not give.**

A change in the engine, the Style Pack or a shared asset that the video uses makes the preview outdated, so it has
to be rendered and reviewed again before the production render. The approval stays, with a warning: compare the
two previews, and ask the owner again if the picture looks different. Delivered videos are not affected.

## Files

The schemas in `core/workflow/schemas.ts` are the reference and explain each field. A mistyped or unknown
field is an error.

- **`project.json`**: id, style and version, secondary styles, language, length, canvas, fps, safe area, QA
  thresholds, status, delivery. Only `projectId`, `primaryStyle` and `durationSeconds` are required.

  ```json
  {
    "projectId": "example-video",
    "primaryStyle": "celestial",
    "styleVersion": "1.0.0",
    "secondaryStyles": [],
    "language": "vi",
    "durationSeconds": 60,
    "width": 1440,
    "height": 2560,
    "fps": 30
  }
  ```

  `purpose: "test"` marks a technical sample: no owner approvals and no minimum score. Use it only for videos
  that will never be shown as finished work.
- **`script.json`**: `kind: "fact"` means the sentence can be wrong and needs a source; everything else is
  `"story"`. `keepTogether` lists compound words that must not be split across two lines.
- **`storyboard.json`**: purpose, picture, camera, motion and sound of each scene, plus the script lines it
  carries. `intentional` tells technical QA about deliberate stillness, darkness, flicker or silence.
- **`resources.json`**: what the video needs and how each need is met. See
  [RESOURCE_LIBRARY.md](RESOURCE_LIBRARY.md).
- **`narration.json`**, **`audio.json`**: recordings and sound. See [Audio](#audio).
- **`reviews.json`**: the owner's approvals and the artistic reviews. `renders.json` is written by the tools.

A text that starts with `TODO` counts as unfinished work, not as an error. That is how the template works.

## Timing

Nobody types frame numbers. A scene is as long as its lines plus three pauses (`leadIn` 0.4 s, `gap` 0.25 s,
`tail` 0.6 s by default) or exactly `timing.seconds`. A transition overlaps the end of the scene before it
and must be shorter than the scene it leads into.
When a recording gets longer, all later scenes move.

- Without a recording, line lengths are **estimated** from the text, and the status says so.
- With one file per line, the pauses above separate the lines.
- With one continuous recording, each line has a fixed start; scenes are cut in the silence between lines.
- The video may differ from `durationSeconds` by 5 % (at least 1 s). More than that is an error: change the
  script, the storyboard or the target.

## Building scenes

`defineVideoProject()` turns the files into Remotion compositions: `Project-<id>-Main` and one
`Project-<id>-Scene-<scene>` per scene, so a scene can be opened or rendered on its own.

```tsx
export const ShortWaves: React.FC = () => {
  const frame = useCurrentFrame();       // counts from the start of the scene
  const { timing, line } = useScene();   // length of the scene; frames of a script line, to sync to words
  …
};
```

The optional `Overlay` is drawn above all scenes and is the place for subtitles (`useProjectVideo().cues`).
Run `npm run typecheck` before rendering: the renderer itself does not check types.

## Audio

The formats and tools belong to `core/audio` ([README](../core/audio/README.md)). A project adds two files, both
passed to `defineVideoProject()`:

- **`narration.json`**: one entry per recorded script line, with the same id. Put the recordings in an asset
  folder, for example `assets/narration/line-01.mp3` with its `metadata.json`, and write the path as
  `narration/line-01.mp3`. Leave `start` out: the timeline places the lines. Set it only for one continuous
  recording.
- **`audio.json`**: music, ambience, effects, ducking and loudness. A track's `file` can name:

  | Path | Where the file is |
  |---|---|
  | `music/theme.mp3` | the project's own `assets/` |
  | `@shared/<asset>/<file>` | `assets/shared/<asset>/` |
  | `@style/<pack>/<asset>/<file>` | the assets of a Style Pack |
  | `@cue/<name>` | the sound that the video's style gives this name ([sound identity](STYLE_PACK_SPEC.md#sound-identity)) |

From then on the recording decides the length of each scene, the subtitles follow the spoken words, and
`project:render` mixes and masters the sound before it renders. The Studio plays the same files unmastered.
`npm run project:check` reports missing files, lines without a script entry, word timings that are only a draft,
and a recording without a note on who speaks and how it may be used.

To move a picture with a word, ask for the word instead of a frame: `useScene().line("intro").at("mọi màu")`.

In a video with only a voice, ordinary pauses between lines (up to 2 s) are not reported as missing sound. With
music, any silence is.

## What a second render costs

`project:render` renders the video in segments of at most 90 frames that also end at scene borders, and keeps them in
`out/projects/<id>/segments-<quality>/`. A segment is used again as long as nothing that can change its picture has
changed, so the second render of a video does only what is new:

| Change | Rendered again |
|---|---|
| Sound, music, loudness | nothing; the sound is mixed again and joined with the same pictures |
| Code of one scene | that scene, and the transitions it takes part in |
| Shared code (`core/`, the Style Pack), project settings, packages | everything |

`--fresh` removes the kept segments, also from a shared folder, and renders everything again; start that machine before
its helpers. The render record says how many frames were reused (`reusedFrames`). Technical
QA always checks the whole joined video.

**Several machines.** Give every machine the same commit and a folder they all see:

```sh
npm run project:render -- my-video --quality production --share /mnt/shared/my-video            # one machine
npm run project:render -- my-video --quality production --share /mnt/shared/my-video --helper   # each of the others
```

A machine claims a segment before it renders it and takes over the segment of a machine that has been silent for four
minutes. A helper stops when nothing is left; the machine without `--helper` joins the segments, adds the sound and
runs QA. Machines whose browser or processor type differs do not share segments, because their pictures could differ.

## Rendering a delivered video again

`renders.json` keeps the commit, engine and style versions and the SHA-256 of each file as it was rendered; the
videos themselves are not in git. A storage service may add metadata to its copy, which changes that hash. Then
compare the picture and sound: `ffmpeg -i <file> -map 0 -c copy -f streamhash -`. To render one again, check out the commit and run the same command. `dirty: true`
means other files had changed on top of that commit, so commit before the production render. Pull requests
are merged by squashing, which leaves the branch's own commits outside `main`: merge first and render from
`main` when the video must stay reproducible.

## What is deliberately not automated

Writing the script, choosing what to reuse, judging the picture, approving and publishing are decisions, not
commands. There is no scheduler or upload step; add them when several real videos need them.
