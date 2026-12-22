/**
 * Checks core/audio on real files: word timings, mixing, loudness, and picture/sound sync of a render.
 *
 *   npm run audio:verify                              report in out/audio-verify/report.md
 *   npm run audio:verify -- --evidence docs/evidence/audio   also writes the report there
 */
import { copyFileSync, mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { detectBeats, detectSpeech } from "../core/audio/analysis";
import { DEMO_FPS, DEMO_SECONDS, demoMix, demoMusic, demoNarration, SYNC_SECONDS, syncMix } from "../core/audio/demo/config";
import reference from "../core/audio/demo/fixtures/timing-reference.json";
import { decodeAudio, writeWav } from "../core/audio/node/decode";
import { measureLoudness } from "../core/audio/node/measure";
import { mixdown } from "../core/audio/node/mixdown";
import { toMono } from "../core/audio/pcm";
import { planAudio, speechSpans } from "../core/audio/plan";
import { AudioMixSchema, NEUTRAL_SOUND } from "../core/audio/schema";
import { beatsInVideo } from "../core/audio/sync";
import { alignScript, alignToSpeech, snapToSpeech, wordsFromTranscript } from "../core/audio/timing";
import { resolveBinary, runBinary } from "../core/render/node/environment";
import { bundleStudio, runRender } from "../core/render/node/render";
import { estimateWordTimings } from "../core/typography/subtitles/build";

const { values } = parseArgs({ options: { evidence: { type: "string" } } });
const OUT = "out/audio-verify";
const FIXTURES = "core/audio/demo/fixtures";
mkdirSync(OUT, { recursive: true });

const rows: { ok: boolean; what: string; result: string; limit: string }[] = [];
const check = (what: string, ok: boolean, result: string, limit: string) => {
  rows.push({ ok, what, result, limit });
  console.log(`${ok ? "PASS" : "FAIL"}  ${what}: ${result} (${limit})`);
};
const ms = (s: number) => `${(s * 1000).toFixed(0)} ms`;
const mean = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;

// Word timings: the synthesizer reported when it started each word -----------------------------------
const errors = { estimated: [] as number[], pauses: [] as number[], recognition: [] as number[] };
for (const [id, truth] of Object.entries(reference.starts)) {
  const { script, ...transcript } = reference.whisper[id as keyof typeof reference.whisper];
  const voice = decodeAudio(path.join(FIXTURES, `${id}.mp3`), { sampleRate: 24000, mono: true }).channels[0]!;
  const speech = detectSpeech(voice, 24000);
  const compare = (key: keyof typeof errors, words: { start: number }[]) => {
    if (words.length !== truth.length) throw new Error(`${id}: ${words.length} words, expected ${truth.length}`);
    words.forEach((w, i) => errors[key].push(Math.abs(w.start - truth[i]!)));
  };
  compare("estimated", estimateWordTimings(script, { totalDuration: voice.length / 24000 }));
  compare("pauses", alignToSpeech(script, speech));
  compare("recognition", alignScript(script, snapToSpeech(wordsFromTranscript(transcript), speech)).words);
}
const summary = (v: number[]) => `mean ${ms(mean(v))}, worst ${ms(Math.max(...v))}`;
check("Word starts from Whisper alignment", mean(errors.recognition) < 0.04 && Math.max(...errors.recognition) < 0.1, summary(errors.recognition), "mean < 40 ms, worst < 100 ms");
check("Word starts from pauses only", mean(errors.pauses) < 0.2, summary(errors.pauses), "mean < 200 ms");
rows.push({ ok: true, what: "For comparison: estimated from the script", result: summary(errors.estimated), limit: "no limit" });

// Beats -----------------------------------------------------------------------------------------------
const music = decodeAudio(path.join(FIXTURES, "music.mp3"), { sampleRate: 24000, mono: true }).channels[0]!;
const beats = detectBeats(music, 24000);
const beatError = beats.beats.map((b) => Math.abs(b - Math.round(b / 0.6) * 0.6));
check("Beats of the 100 BPM test loop", beats.beats.length === 16 && Math.max(...beatError) < 0.015, `${beats.bpm} BPM, ${beats.beats.length} beats, worst ${ms(Math.max(...beatError))}`, "16 beats, worst < 15 ms");

// Mixdown ---------------------------------------------------------------------------------------------
const demo = { root: FIXTURES, fps: DEMO_FPS, durationInFrames: DEMO_SECONDS * DEMO_FPS };
const mix = mixdown({ ...demo, mix: demoMix, narration: demoNarration, output: `${OUT}/mix.wav` });
const { targetLufs, maxTruePeakDb } = NEUTRAL_SOUND.master;
check("Mix loudness", Math.abs(mix.lufs! - targetLufs) <= 0.3, `${mix.lufs} LUFS`, `${targetLufs} ± 0.3`);
check("Mix true peak", mix.truePeakDb! <= maxTruePeakDb, `${mix.truePeakDb} dBTP`, `≤ ${maxTruePeakDb}`);
const aac = `${OUT}/mix.m4a`;
runBinary(resolveBinary("ffmpeg"), ["-y", "-v", "error", "-i", `${OUT}/mix.wav`, "-c:a", "aac", "-b:a", "256k", aac]);
const encoded = measureLoudness(aac);
check("The same after AAC encoding", encoded.truePeakDb! <= maxTruePeakDb && Math.abs(encoded.lufs! - targetLufs) <= 0.3, `${encoded.lufs} LUFS, ${encoded.truePeakDb} dBTP`, `${targetLufs} ± 0.3, ≤ ${maxTruePeakDb}`);

// Ducking: a loop of steady noise, so its level only changes when the mix changes it.
const noise = `${OUT}/noise.wav`;
runBinary(resolveBinary("ffmpeg"), ["-y", "-v", "error", "-f", "lavfi", "-i", "anoisesrc=d=5:c=pink:a=0.3:seed=1:r=48000", noise]);
const bed = { ...demoMix.tracks[0]!, id: "bed", file: "noise.wav", source: undefined, loop: undefined, fadeIn: undefined, fadeOut: undefined, start: 0 };
const silentVoice = { ...demoNarration, lines: demoNarration.lines.map((l) => ({ ...l, file: undefined })) };
mixdown({ ...demo, root: OUT, durationInFrames: 5 * DEMO_FPS, mix: { ...demoMix, tracks: [bed] }, narration: { ...silentVoice, lines: silentVoice.lines.slice(0, 1).map((l) => ({ ...l, duration: 3, words: [] })) }, output: `${OUT}/ducked.wav` });
const ducked = toMono(decodeAudio(`${OUT}/ducked.wav`));
const level = (from: number, to: number) => {
  const part = ducked.subarray(from * 48000, to * 48000);
  return 10 * Math.log10(part.reduce((a, v) => a + v * v, 0) / part.length);
};
const drop = level(0.2, 1.4) - level(2, 4.6);
check("Ducking under speech", Math.abs(drop - NEUTRAL_SOUND.ducking.amount) < 0.5, `${drop.toFixed(2)} dB lower`, `${NEUTRAL_SOUND.ducking.amount} ± 0.5 dB`);

// Loop: the test music repeats on the beat.
const plan = planAudio(demoMix, demoNarration, demo);
const heard = beatsInVideo(demoMix.tracks[0]!, demoMusic, DEMO_SECONDS);
const gaps = heard.slice(1).map((b, i) => b - heard[i]!);
check("Beat distance across the loop point", plan.clips.filter((c) => c.kind === "music").length === 2 && gaps.every((g) => Math.abs(g - 0.6) < 0.01), `${ms(Math.min(...gaps))} to ${ms(Math.max(...gaps))}`, "600 ± 10 ms");

// A constant signal whose length is no whole number of milliseconds: a gap or overlap of one sample is a step.
writeWav(`${OUT}/constant.wav`, { sampleRate: 48000, channels: [new Float32Array(1000).fill(0.25)] });
const constant = (crossfade: number) => AudioMixSchema.parse({ version: 1, tracks: [{ id: "constant", kind: "music", file: "constant.wav", loop: { crossfade } }] });
mixdown({ root: OUT, fps: 30, durationInFrames: 60, mix: constant(0), output: `${OUT}/loop.wav` });
const looped = decodeAudio(`${OUT}/loop.wav`).channels[0]!;
const jump = looped.subarray(1, -200).reduce((top, v, i) => Math.max(top, Math.abs(v - looped[i]!)), 0);
check("Loop of 1000 samples, 96 times", jump < 0.001, `largest step ${jump.toFixed(5)}`, "< 0.001 of full scale");
let refused = "";
try {
  mixdown({ root: OUT, fps: 30, durationInFrames: 60, mix: constant(1), output: `${OUT}/loop-bad.wav` });
} catch (e) {
  refused = String(e);
}
check("Crossfade longer than an unmeasured loop", refused.includes("crossfade"), refused ? "refused" : "accepted", "refused");

// Sync: ticks and flashes in rendered videos ------------------------------------------------------------
const ffmpeg = resolveBinary("ffmpeg");
function syncOf(video: string): number[] {
  const size = 16;
  const raw = runBinary(ffmpeg, ["-v", "error", "-i", video, "-vf", `scale=${size}:${size},format=gray`, "-f", "rawvideo", "-"]);
  const flashes: number[] = [];
  for (let f = 0; f * size * size < raw.length; f++) if (raw[f * size * size]! > 128) flashes.push(f / DEMO_FPS);
  const x = toMono(decodeAudio(video));
  const top = x.reduce((a, v) => Math.max(a, Math.abs(v)), 0);
  const ticks: number[] = [];
  for (let i = 0; i < x.length; i++) if (Math.abs(x[i]!) > top * 0.4 && (!ticks.length || i / 48000 - ticks[ticks.length - 1]! > 0.5)) ticks.push(i / 48000);
  if (flashes.length !== SYNC_SECONDS - 1 || ticks.length !== flashes.length) throw new Error(`${video}: ${flashes.length} flashes, ${ticks.length} ticks, expected ${SYNC_SECONDS - 1}`);
  return ticks.map((t, i) => t - flashes[i]!);
}
const { serveUrl } = await bundleStudio();
mixdown({ root: FIXTURES, fps: DEMO_FPS, durationInFrames: SYNC_SECONDS * DEMO_FPS, mix: syncMix, output: `${OUT}/sync.wav` });
for (const [name, audio] of [["mixdown", { file: `${OUT}/sync.wav` }], ["Studio playback", undefined]] as const) {
  const output = `${OUT}/sync-${audio ? "mixdown" : "live"}.mp4`;
  const log = await runRender({ serveUrl, quiet: true, logDir: null, job: { compositionId: "Core-Audio-Sync", quality: "standard", output, audio } });
  if (log.status !== "ok") throw new Error(`Render failed: ${log.error?.message}`);
  const d = syncOf(output);
  check(`Sound against picture, ${name}`, d.every((v) => Math.abs(v) < 0.01), `${d.map((v) => (v * 1000).toFixed(1)).join(", ")} ms`, "within 10 ms");
}
// A partial render must start at the right place in the sound track.
const part = await runRender({ serveUrl, quiet: true, logDir: null, job: { compositionId: "Core-Audio-Sync", quality: "standard", frameRange: [45, 74], output: `${OUT}/sync-part.mp4`, audio: { file: `${OUT}/sync.wav` } } });
if (part.status !== "ok") throw new Error(`Render failed: ${part.error?.message}`);
const partial = toMono(decodeAudio(`${OUT}/sync-part.mp4`));
const loudest = partial.reduce((a, v) => Math.max(a, Math.abs(v)), 0);
const first = partial.findIndex((v) => Math.abs(v) > loudest * 0.4) / 48000;
check("Sound of a partial render (frames 45-74)", Math.abs(first - 0.5) < 0.01, `tick at ${first.toFixed(4)} s`, "0.5 s ± 10 ms");

const failed = rows.filter((r) => !r.ok).length;
const report = [
  "# Audio verification", "",
  `${failed ? `**${failed} check(s) failed.**` : "All checks passed."} Speech: ${speechSpans(demoNarration).length} spans, ${errors.recognition.length} words, eSpeak NG test voice.`, "",
  "| | Check | Result | Limit |", "|---|---|---|---|",
  ...rows.map((r) => `| ${r.limit === "no limit" ? "–" : r.ok ? "PASS" : "**FAIL**"} | ${r.what} | ${r.result} | ${r.limit} |`), "",
].join("\n");
writeFileSync(`${OUT}/report.md`, report);
if (values.evidence) {
  mkdirSync(values.evidence, { recursive: true });
  copyFileSync(`${OUT}/report.md`, path.join(values.evidence, "verify-report.md"));
}
process.exit(failed ? 1 : 0);
