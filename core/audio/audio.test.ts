import { describe, expect, it } from "vitest";
import { bandLevels, detectBeats, detectSpeech } from "./analysis";
import { synthMusic } from "./demo/synth";
import { automationDb, clipFades, dbToGain, duckAmount, fadeGain, gainToDb } from "./gain";
import { limit, truePeaks } from "./limiter";
import { toMono } from "./pcm";
import { isPlaced, narrationWords, placeInSequence, planAudio, speechSpans } from "./plan";
import { AudioMixSchema, NarrationSchema, NEUTRAL_SOUND, SoundIdentitySchema, type AudioMixInput } from "./schema";
import { beatAt, beatPulse, beatsInVideo, snapToBeat } from "./sync";

const line = (id: string, over = {}) => ({
  id, file: `narration/${id}.wav`, duration: 2, timing: "tts-alignment" as const,
  words: [{ text: "Xin", start: 0.1, end: 0.8 }, { text: "chào", start: 0.9, end: 1.8 }],
  source: { duration: 2, lufs: -20, truePeakDb: -5 }, ...over,
});
const narration = (...lines: ReturnType<typeof line>[]) => NarrationSchema.parse({ version: 1, language: "vi", lines });
const mix = (tracks: AudioMixInput["tracks"], over = {}) => AudioMixSchema.parse({ version: 1, tracks, ...over });
const source = { duration: 10, lufs: -18, truePeakDb: -2 };
const video = { fps: 30, durationInFrames: 900 };

describe("schemas", () => {
  it("rejects paths outside the assets folder", () => {
    for (const file of ["../secret.wav", "/etc/a.wav", "C:/a.wav", "a\\b.wav", "a//b.wav", "https://x.y/a.mp3"])
      expect(AudioMixSchema.safeParse({ version: 1, tracks: [{ id: "a", kind: "music", file }] }).success, file).toBe(false);
  });
  it("rejects impossible timings, repeated ids and lines longer than their file", () => {
    const bad = (l: object) => NarrationSchema.safeParse({ version: 1, language: "vi", lines: [l] }).success;
    expect(bad(line("a"))).toBe(true);
    expect(bad(line("a", { words: [{ text: "a", start: 1, end: 0.5 }] }))).toBe(false);
    expect(bad(line("a", { words: [{ text: "a", start: 1, end: 3 }] }))).toBe(false);
    expect(bad(line("a", { trim: 1 }))).toBe(false);
    expect(() => narration(line("a"), line("a"))).toThrow(/used twice/);
  });
  it("ships a valid neutral identity", () => {
    expect(SoundIdentitySchema.parse(NEUTRAL_SOUND)).toEqual(NEUTRAL_SOUND);
  });
});

describe("gain curves", () => {
  it("converts and fades", () => {
    expect(gainToDb(dbToGain(-12))).toBeCloseTo(-12);
    expect(fadeGain(0.5, "equal-power") ** 2 * 2).toBeCloseTo(1);
    for (const c of ["linear", "equal-power", "exponential"] as const) expect([fadeGain(-1, c), fadeGain(2, c)]).toEqual([0, 1]);
    expect(clipFades(5, 10, { seconds: 1, curve: "linear" }, { seconds: 1, curve: "linear" })).toBe(1);
    expect(clipFades(9.5, 10, undefined, { seconds: 1, curve: "linear" })).toBeCloseTo(0.5);
  });
  it("interpolates automation in dB", () => {
    const p = [{ at: 1, gain: 0 }, { at: 3, gain: -10 }];
    expect([0, 1, 2, 3, 9].map((t) => automationDb(t, p))).toEqual([0, 0, -5, -10, -10]);
  });
  it("is fully ducked when speech starts, and recovers after the hold", () => {
    const d = { attack: 0.2, hold: 0.3, release: 0.5 };
    const at = (t: number) => duckAmount(t, [{ start: 2, end: 4 }], d);
    expect([1.79, 2, 4, 4.29, 4.81].map(at)).toEqual([0, 1, 1, 1, 0]);
    expect(at(1.9)).toBeCloseTo(0.5);
    expect(at(4.55)).toBeCloseTo(0.5);
  });
});

describe("planAudio", () => {
  it("brings files to the level of their kind", () => {
    const plan = planAudio(mix([{ id: "m", kind: "music", file: "m.mp3", source, gain: 2 }]), placeInSequence(narration(line("a"))), video);
    const [voice, music] = plan.clips;
    expect(gainToDb(voice!.gainAt(0))).toBeCloseTo(-16 - -20);
    expect(gainToDb(music!.gainAt(9))).toBeCloseTo(-28 - -18 + 2);
    expect(gainToDb(music!.gainAt(1))).toBeCloseTo(-28 - -18 + 2 - 6); // ducked
  });
  it("keeps music down in pauses too short to recover", () => {
    const lowest = (gap: number) => {
      const plan = planAudio(mix([{ id: "m", kind: "music", file: "m.mp3", source }]), placeInSequence(narration(line("a"), line("b")), { gap }), video);
      const music = plan.clips.find((c) => c.id === "m")!;
      return Math.max(...Array.from({ length: 200 }, (_, i) => gainToDb(music.gainAt(1.8 + (i / 200) * gap))));
    };
    expect(lowest(0.8)).toBeCloseTo(-16);
    expect(lowest(3)).toBeCloseTo(-10);
  });
  it("loops without drifting and ends with the video", () => {
    const plan = planAudio(mix([{ id: "m", kind: "music", file: "m.mp3", source: { ...source, duration: 9.61 }, loop: { crossfade: 0.5 } }]), undefined, video);
    expect(plan.clips.map((c) => c.id)).toEqual(["m", "m#2", "m#3", "m#4"]);
    plan.clips.forEach((c, k) => expect(c.start).toBeCloseTo(k * 9.11));
    const last = plan.clips[3]!;
    expect(last.start + last.duration).toBeCloseTo(30);
    expect(last.from + last.frames).toBe(900);
    // Equal power across the crossfade.
    const [a, b] = plan.clips;
    expect(a!.gainAt(9.36) ** 2 + b!.gainAt(0.25) ** 2).toBeCloseTo(dbToGain(-10) ** 2);
  });
  it("reports what cannot play", () => {
    const issues = (m: ReturnType<typeof mix>, n?: ReturnType<typeof narration>) => planAudio(m, n && placeInSequence(n), { fps: 30, durationInFrames: 90 }).issues.map((i) => `${i.severity} ${i.id}`);
    expect(issues(mix([{ id: "late", kind: "sfx", file: "a.wav", start: 5, source }]))).toEqual(["error late"]);
    expect(issues(mix([{ id: "loop", kind: "music", file: "a.wav", loop: {} }]))).toEqual(["error loop"]);
    expect(issues({ ...mix([]), tracks: [{ ...mix([{ id: "short", kind: "music", file: "a.wav", loop: { crossfade: 1 } }]).tracks[0]!, source: { ...source, duration: 1 } }] })).toEqual(["error short"]);
    expect(issues(mix([{ id: "raw", kind: "sfx", file: "a.wav" }]))).toEqual(["warning raw"]);
    expect(issues(mix([]), narration(line("a"), line("b")))).toEqual(["error b"]);
    expect(issues(mix([]), narration(line("a", { start: 0 }), line("b", { start: 1 })))).toEqual(["warning a"]);
  });
  it("keeps estimated lines silent but still ducks for them", () => {
    const n = narration(line("a", { file: undefined, source: undefined, timing: "estimated" }));
    expect(isPlaced(n)).toBe(false);
    const plan = planAudio(mix([{ id: "m", kind: "music", file: "m.mp3", source }]), placeInSequence(n), video);
    expect(plan.clips.map((c) => c.id)).toEqual(["m"]);
    expect(plan.issues).toEqual([]);
    expect(gainToDb(plan.clips[0]!.gainAt(1))).toBeCloseTo(-16);
  });
  it("gives words and speech in video time", () => {
    const n = placeInSequence(narration(line("a"), line("b")), { start: 1, gap: 1 });
    expect(narrationWords(n).map((w) => w.start)).toEqual([1.1, 1.9, 4.1, 4.9]);
    expect(speechSpans(n)).toEqual([{ start: 1.1, end: 2.8 }, { start: 4.1, end: 5.8 }]);
  });
  it("puts words in time order when lines are not", () => {
    const n = placeInSequence(narration(line("late", { start: 5 }), line("early", { start: 0 })));
    expect(narrationWords(n).map((w) => w.start)).toEqual([0.1, 0.9, 5.1, 5.9]);
  });
});

describe("limiter", () => {
  const rate = 48000;
  it("sees peaks between samples", () => {
    // A quarter of the sample rate, sampled 45° off its peaks: samples reach 0.707, the wave 1.
    const x = Float32Array.from({ length: 4800 }, (_, i) => Math.sin((Math.PI / 2) * i + Math.PI / 4));
    expect(Math.max(...x)).toBeCloseTo(0.707, 2);
    expect(Math.max(...truePeaks({ sampleRate: rate, channels: [x] }).subarray(100, 4700))).toBeCloseTo(1, 1);
  });
  it("holds the ceiling, keeps channels together and leaves quiet sound alone", () => {
    const loud = Float32Array.from({ length: rate }, (_, i) => (i > 20000 && i < 24000 ? 0.9 : 0.1) * Math.sin(i * 0.13));
    const quiet = loud.map((v) => v / 2);
    const { pcm, maxReductionDb } = limit({ sampleRate: rate, channels: [loud, quiet] }, 2, 0.8);
    expect(truePeaks(pcm).reduce((a, b) => Math.max(a, b), 0)).toBeLessThanOrEqual(0.801);
    expect(maxReductionDb).toBeCloseTo(20 * Math.log10(1.8 / 0.8), 1);
    expect(pcm.channels[0]![1000]).toBeCloseTo(loud[1000]! * 2, 6);
    for (const i of [1000, 21000, 25000]) expect(pcm.channels[1]![i]).toBeCloseTo(pcm.channels[0]![i]! / 2, 5);
  });
});

describe("limiter at the start of the sound", () => {
  it.each([0, 100, 239])("catches a peak at sample %i", (at) => {
    const x = new Float32Array(4800);
    x[at] = 0.9;
    const { pcm } = limit({ sampleRate: 48000, channels: [x] }, 2, 0.8);
    expect(truePeaks(pcm).reduce((a, b) => Math.max(a, b), 0)).toBeLessThanOrEqual(0.801);
  });
});

describe("analysis", () => {
  const rate = 24000;
  it.each([[72, 0, 0], [100, 0.3, 0], [128, 0, 0], [140, 0, 0.015]])("finds the beats at %i BPM", (bpm, offset, swing) => {
    const { pcm, beats } = synthMusic({ bpm, seconds: 16, sampleRate: rate, offset, swing, noise: 0.02 });
    const found = detectBeats(toMono(pcm), rate);
    expect(Math.abs(found.bpm! - bpm)).toBeLessThan(0.5);
    expect(found.confidence).toBeGreaterThan(0.7);
    expect(found.beats).toHaveLength(beats.length);
    found.beats.forEach((b, i) => expect(Math.abs(b - beats[i]!)).toBeLessThan(0.012));
  });
  it("has no confidence in sound without a pulse", () => {
    const { pcm } = synthMusic({ bpm: 0.01, seconds: 10, sampleRate: rate, noise: 0.3 });
    expect(detectBeats(toMono(pcm), rate).confidence).toBeLessThan(0.2);
    expect(detectBeats(new Float32Array(rate * 5), rate)).toEqual({ bpm: null, confidence: 0, beats: [] });
    expect(detectBeats(new Float32Array(10), rate).beats).toEqual([]);
  });
  it("separates bands", () => {
    const tone = Float32Array.from({ length: rate }, (_, i) => 0.5 * Math.sin((2 * Math.PI * 80 * i) / rate));
    const l = bandLevels(tone, rate, 60);
    expect(l.low).toHaveLength(60);
    expect(l.low[30]).toBeGreaterThan(0.95);
    expect(bandLevels(new Float32Array(rate), rate).low.every((v) => v === 0)).toBe(true);
  });
  it("finds speech at any recording level", () => {
    for (const gain of [0.5, 0.01]) {
      const x = Float32Array.from({ length: rate * 3 }, (_, i) => {
        const t = i / rate;
        return gain * ((t > 0.5 && t < 1.2) || (t > 1.25 && t < 1.5) || (t > 2 && t < 2.6) ? Math.sin(i * 0.3) : 0.0005);
      });
      const s = detectSpeech(x, rate);
      expect(s).toHaveLength(2);
      [0.5, 1.5, 2, 2.6].forEach((t, i) => expect(Math.abs([s[0]!.start, s[0]!.end, s[1]!.start, s[1]!.end][i]! - t)).toBeLessThan(0.011));
    }
    expect(detectSpeech(new Float32Array(rate), rate)).toEqual([]);
  });
});

describe("sync", () => {
  const beats = [1, 1.5, 2, 2.5];
  it("tells where in the beat a time is", () => {
    expect(beatAt(beats, 0.5)).toEqual({ index: -1, phase: 0, since: Infinity });
    expect(beatAt(beats, 1)).toEqual({ index: 0, phase: 0, since: 0 });
    expect(beatAt(beats, 1.75).phase).toBeCloseTo(0.5);
    expect(beatAt(beats, 2.75).phase).toBeCloseTo(0.5);
    expect(beatAt([], 1).index).toBe(-1);
  });
  it("pulses on chosen beats", () => {
    expect(beatPulse(beats, 0.9)).toBe(0);
    expect(beatPulse(beats, 1.12, { halfLife: 0.12 })).toBeCloseTo(0.5);
    expect(beatPulse(beats, 1.5, { every: 2, halfLife: 0.5 })).toBeCloseTo(0.5);
    expect(beatPulse(beats, 1, { every: 2, offset: 1 })).toBe(0);
    expect(beatPulse(beats, 1.5, { every: 2, offset: 1 })).toBe(1);
  });
  it("snaps only to a near beat", () => {
    expect([1.1, 1.3, 1.9, 5].map((t) => snapToBeat(t, beats, 0.15))).toEqual([1, 1.3, 2, 5]);
  });
  it("places beats with trim, loop and end", () => {
    const music = { version: 1 as const, duration: 2, bpm: 60, confidence: 1, beats: [0, 1], levels: { rate: 1, low: [], mid: [], high: [] } };
    expect(beatsInVideo({ start: 3, trim: 0, duration: undefined, loop: undefined }, music, 60)).toEqual([3, 4]);
    expect(beatsInVideo({ start: 3, trim: 0.5, duration: undefined, loop: undefined }, music, 60)).toEqual([3.5]);
    expect(beatsInVideo({ start: 1, trim: 0, duration: undefined, loop: { crossfade: 0 } }, music, 5.5)).toEqual([1, 2, 3, 4, 5]);
  });
});
