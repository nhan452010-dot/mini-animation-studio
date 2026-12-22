/**
 * Audio tools.
 *
 *   npm run audio -- measure <file…>                      loudness, true peak and duration
 *   npm run audio -- measure <audio.json|narration.json> --root <assets>
 *                                                         the same, written into the configuration
 *   npm run audio -- analyze <music> --out music.json     tempo, beats and band levels for motion
 *   npm run audio -- align <voice> --id line-01 --script line.txt --out line.json
 *                    [--characters el.json | --transcript whisper.json]
 *                                                         word timings of one narration line
 *   npm run audio -- mix <audio.json> [--narration narration.json] --root <assets> --seconds 30 --out mix.wav
 *   npm run audio -- mux <video.mp4> <mix.wav> --out <out.mp4>
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { parseArgs } from "node:util";
import { bandLevels, detectBeats, detectSpeech } from "../core/audio/analysis";
import { decodeAudio } from "../core/audio/node/decode";
import { sourceFacts } from "../core/audio/node/measure";
import { mixdown, muxAudio } from "../core/audio/node/mixdown";
import { isPlaced } from "../core/audio/plan";
import { AudioMixSchema, MusicAnalysisSchema, NarrationLineSchema, NarrationSchema, type TimingSource } from "../core/audio/schema";
import { alignScript, alignToSpeech, snapToSpeech, wordsFromCharacters, wordsFromTranscript } from "../core/audio/timing";

const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    out: { type: "string", short: "o" },
    id: { type: "string" },
    script: { type: "string" },
    characters: { type: "string" },
    transcript: { type: "string" },
    narration: { type: "string" },
    root: { type: "string", default: "." },
    seconds: { type: "string" },
    fps: { type: "string", default: "30" },
    bitrate: { type: "string" },
  },
});
const [command, ...files] = positionals;
const need = (v: string | undefined, what: string): string => {
  if (v) return v;
  console.error(`Missing ${what}. See the comment at the top of scripts/audio.ts.`);
  process.exit(2);
};
const json = (file: string): unknown => JSON.parse(readFileSync(file, "utf8"));
const save = (file: string, data: unknown) => {
  mkdirSync(path.dirname(path.resolve(file)), { recursive: true });
  writeFileSync(file, `${JSON.stringify(data)}\n`);
  console.log(`wrote ${file}`);
};
interface Sourced {
  file?: string;
  source?: unknown;
}
const ms = (v: number) => Math.round(v * 1000) / 1000;

if (command === "measure") {
  need(files[0], "a file");
  for (const f of files) {
    if (f.endsWith(".json")) {
      const config = json(f) as { tracks?: Sourced[]; lines?: Sourced[] };
      const items = [...(config.tracks ?? []), ...(config.lines ?? [])].filter((i) => i.file);
      for (const item of items) item.source = sourceFacts(path.join(values.root, item.file!));
      (config.lines ? NarrationSchema : AudioMixSchema).parse(config);
      writeFileSync(f, `${JSON.stringify(config, null, 2)}\n`);
      console.log(`${f}: ${items.length} file(s) measured`);
      continue;
    }
    const s = sourceFacts(f);
    console.log(`${f}: ${s.duration} s, ${s.lufs ?? "silent"} LUFS, true peak ${s.truePeakDb ?? "-inf"} dBTP`);
  }
} else if (command === "analyze") {
  const file = need(files[0], "a music file");
  const pcm = decodeAudio(file, { sampleRate: 24000, mono: true });
  const x = pcm.channels[0]!;
  const beats = detectBeats(x, 24000);
  console.log(`${file}: ${beats.bpm ? `${beats.bpm} BPM, ${beats.beats.length} beats` : "no steady beat found"}, confidence ${beats.confidence}`);
  save(need(values.out, "--out"), MusicAnalysisSchema.parse({ version: 1, duration: ms(x.length / 24000), ...beats, levels: bandLevels(x, 24000, 60) }));
} else if (command === "align") {
  const file = need(files[0], "a voice file");
  const script = readFileSync(need(values.script, "--script"), "utf8").trim();
  const speech = detectSpeech(decodeAudio(file, { sampleRate: 24000, mono: true }).channels[0]!, 24000);
  let timing: TimingSource = "silence-alignment";
  let words;
  if (values.characters || values.transcript) {
    const heard = values.characters
      ? wordsFromCharacters((json(values.characters) as { alignment?: never }).alignment ?? (json(values.characters) as never))
      : snapToSpeech(wordsFromTranscript(json(values.transcript!)), speech);
    const aligned = alignScript(script, heard);
    words = aligned.words;
    timing = values.characters ? "tts-alignment" : "recognition";
    console.log(`${Math.round(aligned.matched * 100)} % of the script found in the recording`);
    if (aligned.matched < 0.6) console.warn("WARNING: most of the script was not found. Is this the right recording?");
  } else words = alignToSpeech(script, speech);
  const source = sourceFacts(file);
  save(need(values.out, "--out"), NarrationLineSchema.parse({
    id: need(values.id, "--id"),
    file: path.relative(values.root!, file).split(path.sep).join("/"),
    duration: source.duration,
    words: words.map((w) => ({ text: w.text, start: ms(w.start), end: ms(Math.min(w.end, source.duration)) })),
    timing,
    source,
  }));
} else if (command === "mix") {
  const narration = values.narration ? NarrationSchema.parse(json(values.narration)) : undefined;
  if (narration && !isPlaced(narration)) throw new Error("Every narration line needs a start here; the project timeline fills them in.");
  const fps = Number(values.fps);
  const r = mixdown({
    mix: AudioMixSchema.parse(json(need(files[0], "an audio.json"))),
    narration,
    root: values.root!,
    output: need(values.out, "--out"),
    fps,
    durationInFrames: Math.round(Number(need(values.seconds, "--seconds")) * fps),
  });
  for (const i of r.issues) console.log(`${i.severity}: ${i.id}: ${i.message}`);
  console.log(`${r.output}: ${r.durationSec} s, ${r.clips} clips, ${r.lufs ?? "silent"} LUFS, true peak ${r.truePeakDb} dBTP, limiter up to ${r.maxReductionDb} dB`);
} else if (command === "mux") {
  const output = need(values.out, "--out");
  muxAudio({ video: need(files[0], "a video"), audio: need(files[1], "a sound track"), output, bitrate: values.bitrate });
  console.log(`wrote ${output}`);
} else {
  console.error("Commands: measure, analyze, align, mix, mux. See the comment at the top of scripts/audio.ts.");
  process.exit(2);
}
