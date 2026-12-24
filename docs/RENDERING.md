# Rendering infrastructure (Workstream A)

Style-independent rendering utilities for Remotion + Three.js. Code: `core/render/` (browser-safe) and
`core/render/node/` (Node only; never import it from a composition).

Status: **validated component** on the 4 vCPU / no-GPU render box (real renders, benchmarks and
verification below).

## Commands

| Command | What it does |
|---|---|
| `npm run diagnose` | Checks Node, CPU/RAM/disk, FFmpeg/FFprobe, render browser, Remotion version consistency, three/postprocessing compatibility, and probes WebGL inside the real render browser. `--quick` skips the WebGL probe, `--json <file>` saves the report. |
| `npm run render -- <CompositionId> [options]` | Renders with a quality preset, writes a JSON render log to `out/logs/`, validates the output with FFprobe. |
| `npm run probe -- <file> [--width --height --fps --frames --frame-code]` | FFprobe a file and validate it against expectations. |
| `npm run render:verify` | Determinism, frame completeness, levels and format checks with real renders → `out/verify/report.md`. |
| `npm run benchmark [-- --only <name>]` | Benchmark matrix → `docs/benchmarks/<date>-<host>.{json,md}`. |
| `npm run effects:benchmark [-- --only Water,Grass]` | Cost per frame of each effect in `core/effects`, with and without it in the same scene → `out/effects/costs.json`. |
| `npm run smoke` | Phase 01 scaffold WebGL smoke still (Remotion CLI). |

`render` options: `--quality draft|preview|standard|production`, `--frames A-B`, `--still N`,
`--out file`, `--props '{json}'`, `--concurrency N|50%`, `--scale`, `--width --height --fps`,
`--crf`, `--image-format jpeg|png`, `--audio mix.wav`, `--verify-frame-code`, `--job job.json`, `--no-log`.
A job file follows `RenderJobSchema` (`core/render/presets.ts`).

## Canvas formats and quality presets

Compositions are authored at their full canvas size; presets change only the **output scale** and the
encoder, so preview and production share the same layout. Default canvas: 9:16, 1440×2560, 30 fps
(`FORMATS` in `core/render/formats.ts`). Other formats (`horizontal-16x9`, `hd-16x9`, `square-1x1`,
`portrait-4x5`, or `makeFormat(aspect, longEdge, fps)`) and any width/height/fps can be set per job;
fps must be one of 24, 25, 30, 48, 50, 60. Output dimensions must be even (H.264 yuv420p) and are checked
before rendering.

| Preset | Scale | Output (default canvas) | Frame capture | CRF | x264 | Use |
|---|---:|---|---|---:|---|---|
| draft | 0.25 | 360×640 | JPEG 70 | 30 | veryfast | motion/timing checks |
| preview | 0.5 | 720×1280 | JPEG 85 | 23 | veryfast | daily development |
| standard | 1 | 1440×2560 | JPEG 92 | 20 | medium | full-size review |
| production | 1 | 1440×2560 | PNG | 16 | slow | final delivery |

All presets encode H.264, `yuv420p`, color space `bt709`. Default concurrency is `"50%"` of CPU cores.

Platform safe zones are **not** part of the engine. `marginSafeArea()` gives generic action/title-safe
margins; a project or delivery profile passes its own insets (the test card draws them via `safeArea`).

## Segments and several browsers

`renderSegmented` (`core/render/node/segments.ts`) renders a video in short silent segments and joins them without
encoding again. `project:render` uses it; `npm run render` still renders in one piece.

- **Several browsers with one tab each** instead of one browser with several tabs. The software renderer has one
  drawing process per browser, and all its tabs wait for it. Measured on 4 vCPU, total time including start:

  | Scene | 1 browser, 2 tabs | 2 browsers | 4 browsers |
  |---|---:|---:|---:|
  | Glucose molecule, preview, 24 frames | 15.0 s | 9.4 s | 7.9 s |
  | Golden meadow, preview, 12 frames | 25.2 s | 14.4 s | 12.5 s |
  | Glucose molecule, 1440×2560 PNG, 12 frames | 27.9 s (1.6 GB) | – | 12.4 s (3.0 GB) |

  The default is one browser per core, as far as there are 2.5 GB of free memory for each.
- **A segment is named after its frames and everything that decides its pictures** (code, data, files, settings,
  browser version, processor type). A file with that name is used again; anything else is rendered.
- **Checked:** a joined test card has every frame code once and in order, even time stamps, and the same pictures as a
  render in one piece (51 dB at near-lossless quality; at preview quality the encoder's own noise differs, about 35 dB).
- **Sharing with other machines and what is reused:** [PRODUCTION_WORKFLOW.md](PRODUCTION_WORKFLOW.md#what-a-second-render-costs).

## Sound

`--audio <file>` (job field `audio: { file, bitrate }`) puts a finished sound track on the video as AAC, 256 kbit/s
by default. The composition itself is rendered muted. The file starts at frame 0 of the composition, so
`--frames A-B` takes the matching part, and the output fails validation if sound and picture differ by more than
0.05 s. Make the file with `npm run audio -- mix`: see [core/audio](../core/audio/README.md) and ADR-018.

## Three.js: use `StudioCanvas`

`StudioCanvas` (`core/render/components/StudioCanvas.tsx`) wraps `ThreeCanvas`, sizes it to the
composition and sets the WebGL pixel ratio to the render scale. React Three Fiber's default `dpr` of
`[1, 2]` clamps a 0.5 preview back to 1, so the scene is drawn at full size and then thrown away.
Measured: preview of the test card **7.33 fps with StudioCanvas vs 4.29 fps with the R3F default (1.7×)**.
Style Packs should use `StudioCanvas` (or pass `dpr={outputPixelRatio()}` to `ThreeCanvas`).

## Environment

| Variable | Default | Purpose |
|---|---|---|
| `STUDIO_GL` | `swangle` | WebGL backend. `swangle` = ANGLE on SwiftShader (CPU). On a GPU machine try `angle-egl`, `angle` or `egl`. |
| `STUDIO_BROWSER_EXECUTABLE` | newest `/opt/pw-browsers/chromium_headless_shell-*` | Render browser. If none is found, Remotion downloads Chrome Headless Shell from `remotion.media`, which the cloud sandbox cannot reach. |
| `STUDIO_FFMPEG`, `STUDIO_FFPROBE` | `PATH`, then Remotion's bundled binaries | Used by probe / frame tools. |

`remotion.config.ts` uses the same resolution, so `npx remotion render|still|studio` and the scripts
render identically. Note: `Config.*` settings only affect the Remotion CLI; the scripts pass
everything explicitly.

## Render logs and error reporting

Every `npm run render` writes `out/logs/<time>-<composition>-<quality>.json`: job, resolved settings,
machine and toolchain, timings (bundle / select / render / validate), render fps, slowest frames,
peak memory per process class (Node, browser, encoder) and mean CPU, FFprobe output, validation
issues and the frame-code result. A failed render records the error message, stack and frame (when
Remotion reports one) and exits with code 1.

## Validation tools

- `probeMedia()` / `validateOutput()` (`node/ffprobe.ts`): width, height, fps, exact frame count,
  duration, codec, pixel format, color space, audio presence and audio/video drift.
- **Frame code** (`frame-code.ts`, `FrameCodeStrip`): test compositions draw the frame number as a
  19-cell black/white strip (sync, 16 bits, parity, sync). `verifyFrameCodes()` decodes it from every
  output frame and reports missing, duplicated, reordered or unreadable frames.
- `extractFrames()`, `representativeFrames()`, `streamRawFrames()`, `hashFrames()`,
  `readImageRgb()`, `compareImages()` (`node/frames.ts`). Frame-accurate seeking is used for
  extraction (seek a quarter frame early).
- Test compositions: `Core-Render-TestCard` (75 % bars, gray steps, ramp, Vietnamese diacritics,
  shadowed 3D scene with 4 000 instances, sweep line, clock hand, frame code, safe-area guides),
  `Core-Render-TestCardLight` (no 3D load), `Core-Render-WebGLDiagnostics`.

## Benchmarks (measured 2026-12-21)

4 × Intel Xeon @ 2.30 GHz, 16.9 GB RAM, no GPU, `gl=swangle`, Chrome Headless Shell 158.
Full table: [benchmarks/2026-12-21-4cpu-vm.md](benchmarks/2026-12-21-4cpu-vm.md).

| Run (Core-Render-TestCard) | Output | Concurrency | fps | Peak memory |
|---|---|---:|---:|---:|
| preview | 720×1280 | 1 | 7.33 | 1.4 GB |
| preview | 720×1280 | **2** | **10.94** | 1.3 GB |
| preview | 720×1280 | 4 | 9.57 | 1.8 GB |
| preview, R3F default dpr | 720×1280 | 1 | 4.29 | 1.4 GB |
| draft | 360×640 | 2 | 15.66 | 1.1 GB |
| standard (JPEG) | 1440×2560 | 2 | 4.22 | 1.9 GB |
| production (PNG) | 1440×2560 | 2 | 3.61 | 1.9 GB |
| production (PNG), 90 frames | 1440×2560 | 50 % | 4.60 | 2.7 GB |

Findings: 2 parallel tabs beat 1 by 1.5× and 4 tabs are slower than 2 (SwiftShader already uses
several threads), hence the `"50%"` default. Later measurements showed that several *browsers* are faster still: see
[Segments and several browsers](#segments-and-several-browsers). PNG capture costs ~15 % over JPEG 92 at full size.
Mean machine CPU stayed at 25–60 %, so the bottleneck is per-frame browser/WebGL latency, not raw CPU.
Rough planning figures for this test card: 60 s of video ≈ 3 min preview, ≈ 7–8 min production.
What single effects cost: [SHADER_RESEARCH.md](SHADER_RESEARCH.md).

## Verification (measured 2026-12-21)

`npm run render:verify` — all checks PASS ([evidence/core-render/verify-report.md](evidence/core-render/verify-report.md)):

- Stills at frames 0, 45, 120 are **pixel-identical** across two separate browser launches.
- Two 60-frame preview renders (concurrency 1 vs 2) decode to **60/60 identical frames**.
- Frame code: 60/60 frames present, in order, no duplicates (contrast margin 126/127).
- Levels: gray steps exact (max Δ 0) in PNG capture; max Δ 1/255 after JPEG + H.264 yuv420p bt709 (tv range).
- The same 1440×2560@30 composition renders at 1920×1080@24 (preview → 960×540, 24 frames) and validates.

Evidence: `docs/evidence/core-render/` (stills, contact sheet, diagnostics). Preview and production MP4s
are kept outside git in the project files folder (`renders/core-engine/`).

## Known limitations

- CPU-only WebGL (SwiftShader): heavy shaders, high instance counts, volumetrics and postprocessing are
  slow. Determinism is verified on one machine and one browser build; different Chrome or SwiftShader
  versions may produce slightly different pixels.
- The memory sampler classifies processes by command line (Linux `/proc`); on a desktop it could also
  count an unrelated Chrome. On macOS/Windows only the Node process is measured.
- Remotion cannot download its browser inside the sandbox (`remotion.media` blocked); a local headless
  shell is required (present at `/opt/pw-browsers`).
- Remotion licensing (installed `node_modules/remotion/LICENSE.md`, 4.0.550): free for individuals,
  for-profit organisations with up to 3 employees and non-profits, including commercial videos; other
  for-profit organisations need a Company License (https://www.remotion.dev/docs/license/pricing).
