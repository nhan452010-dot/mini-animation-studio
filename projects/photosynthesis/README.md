# Photosynthesis · Phase 02, Stage 1

**For storyboard review.** 29 s, portrait 1440 × 2560 at 30 fps, CELESTIAL 0.2.0. The panels below
are real half-size sketches. The camera study tests only the second shot. The workflow reports the
components as registered because the boards have scene IDs. Production scenes, narration, the assembled
preview and both project approvals are still outstanding.

[Brief](brief.json) · [Script and sources](script.json) · [Storyboard data](storyboard.json) ·
[Resource choices](resources.json) · [Sound options](SOUND.md) · [Grass comparison](../../docs/evidence/photosynthesis/grass.md) ·
[Camera study](../../docs/evidence/photosynthesis/leaf.mp4) · [Clip QA](../../docs/evidence/photosynthesis/qa-report.md)

## Read the five panels

All timings are estimates. LUMI is silent. One narrator asks the question and gives the answer.
The scientific terms in the fourth panel have extra time for pronunciation. Sound cues are suggestions.

| | Time | Direction and voice |
| --- | --- | --- |
| ![LUMI and the leaf](../../docs/evidence/photosynthesis/dawn.jpg) | **A · 0–5 s** | Track two steps. Stop on the hand at the leaf, then let the edge catch the sun. Hear grass and a leaf brush. **“Một chiếc lá làm gì với nắng sớm?”** |
| ![Blade in transmitted light](../../docs/evidence/photosynthesis/leaf.jpg) | **B · 5–9 s** | Follow the glint in an inward arc. Hold at the surface and match into the cutaway. The field closes in to a thin airy rise. **“Hãy theo tia nắng vào bên trong lá.”** |
| ![Chloroplast cutaway](../../docs/evidence/photosynthesis/light.jpg) | **C · 9–15 s** | Arc to the thylakoid stacks. Show absorption, then water splitting and oxygen leaving. A harmonic and a soft release separate the events. **“Trong lục lạp, diệp lục hấp thụ ánh sáng. Khi nước bị tách, khí ôxy được giải phóng.”** |
| ![Carbon count above the later glucose example](../../docs/evidence/photosynthesis/carbon.jpg) | **D · 15–24 s** | Settle in the stroma. Count three carbons with three plucks. After a pause, pull back for the later six-carbon example. This panel combines the two beats for review. **“Chu trình Calvin dùng CO₂ để tạo G3P, một loại đường ba carbon. Qua nhiều bước nữa, cây có thể tạo glucose.”** |
| ![Net equation back in the meadow](../../docs/evidence/photosynthesis/return.jpg) | **E · 24–29 s** | Match out to the meadow. Stop after one second. Hold the simplified equation for four seconds as the wind returns. **“Nhờ quang hợp, cây tích trữ năng lượng của nắng trong đường.”** |

## Science continuity

- Follow the light as a change of scale. Disable the existing leaf's sugar-flow particles.
- Water enters the light reactions in C. The oxygen released comes from water. Energy and reducing power
  reach the Calvin cycle via ATP and NADPH. Keep the CO₂ path separate.
- D shows the net output of the cycle. Three CO₂ fixed over three turns give one net three-carbon G3P.
  Dots indicate a carbon count only. Six carbons for glucose require two such three-carbon equivalents
  and further reactions. Delay the glucose reveal until after the G3P beat.
- The last line of chemistry is the conventional net shorthand under light. The arrow summarizes many
  reactions. There is no direct assembly from water and carbon dioxide.

The source map in [script.json](script.json) includes the on-screen science and equation. The sources
are the publisher's [Biology 2e chapter files](https://github.com/openstax/osbooks-biology-bundle/blob/main/collections/biology-2e.collection.xml).
All pictures use the project's own procedural assets and bundled fonts. No external images, music, voice or models were added.

## Reproduce the boards and movement study

Use the repository render environment. On a Linux host with system Chromium set
`STUDIO_BROWSER_EXECUTABLE=/usr/bin/chromium` and `STUDIO_GL=swangle` in the environment.

```sh
npm run project:status -- photosynthesis
for pair in dawn:114 leaf:46 light:124 carbon:224 return:100
do
  npm run render -- "Project-photosynthesis-Scene-${pair%:*}" --quality preview --still "${pair#*:}" --out "out/stage1/${pair%:*}.png"
done
npm run render -- Project-photosynthesis-Scene-leaf --quality preview --concurrency 2 --out out/stage1/leaf.mp4
npm run qa -- out/stage1/leaf.mp4 --expect 720x1280@30 --frames 120 --style celestial --context projects/photosynthesis/leaf-qa.json
```

The arc uses the existing camera and easing modules. Frames 0–11 and 108–119 hold the camera.
Frames 12–107 move from −18° to +17° and from 5.95 to 1.18 scene units at a fixed 34° vertical field
of view. The light and air can move during the holds. The lens stops outside the blade. The transition
to the cutaway is reserved for the next approved stage.

## Inspection notes

Reviewed the five renders and sampled the silent clip across the move. At macro scale the first pass
showed gaps where the secondary veins should meet the midrib. They now start on its axis. The opening
glint now sits at the fingertip. The lighting condition on the equation fits on one line, and the carbon
panel names the three CO₂ inputs for one net G3P. The actual timed build, hand interaction and the
inward and outward scale transitions still require production work after review.

The unannotated technical check flagged the last 0.4 seconds (frames 108–119) as frozen. This matches
the planned landing hold in the lens study. The [QA context](leaf-qa.json) declares this range only.
The second pass used the identical MP4 and default thresholds. The camera path is checked separately
by the frame-sampling unit test. The clip has no audio or text.
