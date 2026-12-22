import { describe, expect, it } from "vitest";
import reference from "./demo/fixtures/timing-reference.json";
import { alignScript, alignToSpeech, snapToSpeech, wordsFromCharacters, wordsFromTranscript } from "./timing";

const heard = (text: string, step = 0.5) => text.split(" ").map((w, i) => ({ text: w, start: i * step, end: i * step + 0.4 }));
const round = (v: number) => Math.round(v * 1000) / 1000;

describe("wordsFromCharacters", () => {
  it("joins characters, including decomposed accents", () => {
    const characters = [..."Xin chào, bạn".normalize("NFD")];
    const words = wordsFromCharacters({
      characters,
      character_start_times_seconds: characters.map((_, i) => i / 10),
      character_end_times_seconds: characters.map((_, i) => (i + 1) / 10),
    });
    expect(words.map((w) => w.text)).toEqual(["Xin", "chào,", "bạn"]);
    expect(words[0]).toMatchObject({ start: 0, end: 0.3 });
    expect(() => wordsFromCharacters({ characters: ["a"], character_start_times_seconds: [], character_end_times_seconds: [0] })).toThrow(/incomplete/);
  });
});

describe("wordsFromTranscript", () => {
  it("reads Whisper and ElevenLabs shapes", () => {
    expect(wordsFromTranscript({ segments: [{ words: [{ word: " Xin", start: 0, end: 1 }] }, { words: [{ word: " chào", start: 1, end: 2 }] }] }).map((w) => w.text)).toEqual(["Xin", "chào"]);
    expect(wordsFromTranscript({ words: [{ text: "Xin", start: 0, end: 1, type: "word" }, { text: " ", start: 1, end: 1, type: "spacing" }, { text: "(cười)", start: 1, end: 2, type: "audio_event" }] })).toHaveLength(1);
    expect(() => wordsFromTranscript({ segments: [{}] })).toThrow(/word_timestamps/);
    expect(() => wordsFromTranscript(null)).toThrow(/No word timings/);
  });
});

describe("alignScript", () => {
  it("keeps the script's words and takes the recording's times", () => {
    const { words, matched } = alignScript("Khí \\ce{CO2} tan trong nước.", heard("khí xê ô hai tan trong nước"));
    expect(words.map((w) => w.text)).toEqual(["Khí", "\\ce{CO2}", "tan", "trong", "nước."]);
    expect(words[1]).toMatchObject({ start: 0.5, end: 1.9 });
    expect(words[2]!.start).toBe(2);
    expect(matched).toBe(0.8);
  });
  it("tolerates wrong tones, missed words and extra words", () => {
    const { words, matched } = alignScript("Lá cây hấp thụ ánh sáng", heard("ờ la cây thu ánh sáng"));
    expect(words.map((w) => round(w.start))).toEqual([0.5, 1, 1.4, 1.5, 2, 2.5]);
    expect(matched).toBeCloseTo(5 / 6);
    words.forEach((w, i) => expect(w.start).toBeGreaterThanOrEqual(i ? words[i - 1]!.start : 0));
  });
  it("reports a recording of something else", () => {
    expect(alignScript("Lá cây hấp thụ", heard("một hai ba bốn")).matched).toBe(0);
    expect(() => alignScript("", heard("một"))).toThrow(/empty/);
  });
  it("stays within 0.1 s of the true word starts on the test recordings", () => {
    for (const [id, truth] of Object.entries(reference.starts)) {
      const { script, ...transcript } = reference.whisper[id as keyof typeof reference.whisper];
      const { words } = alignScript(script, wordsFromTranscript(transcript));
      expect(words).toHaveLength(truth.length);
      words.forEach((w, i) => expect(Math.abs(w.start - truth[i]!), `${id} ${w.text}`).toBeLessThan(0.1));
    }
  });
});

describe("alignToSpeech", () => {
  it("puts pauses at punctuation", () => {
    const words = alignToSpeech("Một hai ba bốn, năm sáu.\nBảy tám chín.", [{ start: 0.2, end: 1.2 }, { start: 1.6, end: 2.1 }, { start: 3, end: 3.8 }]);
    expect(words.map((w) => w.text).join(" ")).toBe("Một hai ba bốn, năm sáu. Bảy tám chín.");
    expect(words[0]!.start).toBe(0.2);
    expect(words[3]!.end).toBeCloseTo(1.2);
    expect(words[4]!.start).toBeCloseTo(1.6);
    expect(words[6]!.start).toBeCloseTo(3);
    expect(words[8]!.end).toBeCloseTo(3.8);
  });
  it("copes with more pauses than words and none at all", () => {
    expect(alignToSpeech("Một hai", [{ start: 0, end: 0.3 }, { start: 0.4, end: 0.5 }, { start: 1, end: 1.5 }]).map((w) => w.start)).toEqual([0, 1]);
    expect(alignToSpeech("Một hai.", [{ start: 1, end: 2 }]).map((w) => w.start)).toEqual([1, 1.5]);
  });
});

describe("snapToSpeech", () => {
  it("moves edges that lie in silence, and only those", () => {
    const words = [{ text: "a", start: 0, end: 0.5 }, { text: "b", start: 0.5, end: 1.4 }, { text: "c", start: 1.4, end: 2 }];
    const snapped = snapToSpeech(words, [{ start: 0.2, end: 1.05 }, { start: 1.46, end: 2.05 }]);
    expect(snapped.map((w) => [w.start, w.end])).toEqual([[0.2, 0.5], [0.5, 1.05], [1.4, 2]]);
    expect(words[0]!.start).toBe(0);
  });
});
