/**
 * Writes the synthetic sounds and the narration timings of the core/audio demos.
 *
 *   npx tsx scripts/audio/make-fixtures.ts
 *
 * The narration recordings are made once, with eSpeak NG and Whisper: see core/audio/README.md.
 */
import { readFileSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { bandLevels, detectBeats } from "../../core/audio/analysis";
import { synthMusic } from "../../core/audio/demo/synth";
import { decodeAudio, writeWav } from "../../core/audio/node/decode";
import { sourceFacts } from "../../core/audio/node/measure";
import { MusicAnalysisSchema } from "../../core/audio/schema";
import { resolveBinary, runBinary } from "../../core/render/node/environment";

const DIR = "core/audio/demo/fixtures";
const at = (name: string) => path.join(DIR, name);
const save = (name: string, data: unknown) => writeFileSync(at(name), `${JSON.stringify(data)}\n`);

// Four bars at 100 BPM: exactly 9.6 s, so the file loops on the beat.
const { pcm } = synthMusic({ bpm: 100, seconds: 9.6 });
writeWav("out/audio/music.wav", pcm);
runBinary(resolveBinary("ffmpeg"), ["-y", "-v", "error", "-i", "out/audio/music.wav", "-c:a", "libmp3lame", "-b:a", "96k", at("music.mp3")]);
rmSync("out/audio/music.wav");
const mono = decodeAudio(at("music.mp3"), { sampleRate: 24000, mono: true }).channels[0]!;
const round = (v: number) => Math.round(v * 1000) / 1000;
save("music.json", MusicAnalysisSchema.parse({ version: 1, duration: round(mono.length / 24000), ...detectBeats(mono, 24000), levels: bandLevels(mono, 24000, 30) }));

// A 30 ms tick with a hard start: its onset is the moment to compare with the picture.
const tick = Float32Array.from({ length: 1440 }, (_, i) => 0.7 * Math.cos((2 * Math.PI * 1000 * i) / 48000) * (1 - i / 1440) ** 2);
writeWav(at("tick.wav"), { sampleRate: 48000, channels: [tick] });

save("sources.json", Object.fromEntries(["music.mp3", "tick.wav"].map((f) => [f, sourceFacts(at(f))])));
console.log(readFileSync(at("sources.json"), "utf8"));
