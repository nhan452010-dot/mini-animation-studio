import { describe, expect, it } from "vitest";
import { splitTokens } from "../markup";
import { buildCues, estimateWordTimings, withEstimatedWords } from "./build";
import { checkCues, cueAtFrame, cueFrames, wordState } from "./check";
import { parseSrt, parseVtt, toSrt, toVtt } from "./files";
import { SUBTITLE_RULES, type Cue } from "./types";

const SCRIPT = `Mỗi ngày, Mặt Trời gửi tới Trái Đất nguồn năng lượng khổng lồ. Lá cây hấp thụ ánh sáng, hút nước từ rễ và lấy khí \\ce{CO2} từ không khí.
Phản ứng quang hợp tạo ra đường glucose và khí oxy. Đúng vậy! Nhờ đó, một cây xanh trưởng thành có thể cung cấp đủ oxy cho 2 người trong suốt 1 năm.`;
const rules = SUBTITLE_RULES.vertical;
const KEEP = ["Mặt Trời", "Trái Đất", "quang hợp", "không khí", "năng lượng", "ánh sáng"];

describe("buildCues", () => {
  const words = estimateWordTimings(SCRIPT);
  const cues = buildCues(words, { ...rules, keepTogether: KEEP });
  it("keeps every word, in order, with matching timings", () => {
    expect(cues.map((c) => c.text).join(" ")).toBe(splitTokens(SCRIPT).join(" "));
    expect(cues.flatMap((c) => c.words!)).toEqual(words);
  });
  it("produces cues that pass every check", () => {
    expect(checkCues(cues, rules)).toEqual([]);
  });
  it("breaks at natural points", () => {
    const joined = cues.map((c) => c.text).join(" / ");
    for (const phrase of KEEP) expect(joined).not.toContain(phrase.replace(" ", " / "));
    expect(joined).not.toMatch(/(?: và| của| từ| cho| một| 1| 2) \//);
    expect(joined).toMatch(/khổng lồ\. \//);
  });
  it("never starts a cue late or ends it during its own words", () => {
    cues.forEach((c) => {
      expect(c.start).toBe(c.words![0].start);
      expect(c.end).toBeGreaterThanOrEqual(c.words![c.words!.length - 1].end - rules.minGap - 1e-9);
    });
  });
  it("stays valid for other shapes and speeds", () => {
    for (const r of [SUBTITLE_RULES.horizontal, SUBTITLE_RULES.vertical]) {
      for (const syllablesPerSecond of [3, 4, 5]) {
        const list = buildCues(estimateWordTimings(SCRIPT, { syllablesPerSecond }), r);
        expect(checkCues(list, r).filter((i) => i.severity === "error" || i.kind === "length" || i.kind === "too-long")).toEqual([]);
      }
    }
  });
  it("splits at pauses in real timings and rejects bad input", () => {
    const w = ["một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"].map((text, i) => ({ text, start: i * 0.3 + (i >= 4 ? 1.5 : 0), end: i * 0.3 + 0.28 + (i >= 4 ? 1.5 : 0) }));
    expect(buildCues(w, { ...rules, maxCharsPerLine: 14 })[0].text).toBe("một hai ba bốn");
    expect(() => buildCues([{ text: "a", start: 1, end: 0 }], rules)).toThrow(/before it starts/);
    expect(() => buildCues([{ text: "a", start: 1, end: 2 }, { text: "b", start: 0, end: 1 }], rules)).toThrow(/order/);
    expect(buildCues([], rules)).toEqual([]);
  });
  it("scales an estimate to a known duration", () => {
    const w = estimateWordTimings("Xin chào các bạn.", { start: 2, totalDuration: 3 });
    expect(w[0].start).toBe(2);
    expect(w[w.length - 1].end).toBeCloseTo(5);
    expect(withEstimatedWords({ start: 1, end: 3, text: "Xin\nchào" }).words).toHaveLength(2);
  });
});

describe("files", () => {
  const cues: Cue[] = [
    { start: 0.5, end: 2.25, text: "Khí \\ce{CO2} & nước" },
    { start: 3661.007, end: 3663, text: "Hai dòng\nnếu a < b" },
  ];
  it("writes and reads SRT", () => {
    const srt = toSrt(cues);
    expect(srt).toContain("1\n00:00:00,500 --> 00:00:02,250\nKhí CO₂ & nước\n");
    expect(srt).toContain("2\n01:01:01,007 --> 01:01:03,000\nHai dòng\nnếu a < b\n");
    expect(parseSrt(srt)).toEqual([{ start: 0.5, end: 2.25, text: "Khí CO₂ & nước" }, cues[1]]);
  });
  it("writes and reads VTT", () => {
    const vtt = toVtt(cues);
    expect(vtt.startsWith("WEBVTT\n\n00:00:00.500 --> 00:00:02.250\nKhí CO₂ &amp; nước\n")).toBe(true);
    expect(parseVtt(vtt)).toEqual(parseSrt(toSrt(cues)));
  });
  it("accepts BOM, CRLF, tags, settings, notes and decomposed text", () => {
    const src = `\uFEFFWEBVTT\r\n\r\nNOTE ghi chú\r\n\r\nintro\r\n00:01.000 --> 00:02.500 align:center\r\n<v Lan><i>${"Tiếng Việt".normalize("NFD")}</i>\r\n`;
    expect(parseVtt(src)).toEqual([{ start: 1, end: 2.5, text: "Tiếng Việt" }]);
    expect(() => parseSrt("1\nkhông có thời gian\n")).toThrow(/time range/);
    expect(() => parseSrt("1\n00:00:02,000 --> 00:00:01,000\nx\n")).toThrow(/before it starts/);
  });
});

describe("checks and frame lookup", () => {
  it("reports each kind of defect", () => {
    const kinds = (cues: Cue[]) => checkCues(cues, rules).map((i) => i.kind);
    expect(kinds([{ start: 0, end: 2, text: "Một hai" }, { start: 1.5, end: 3, text: "Ba" }])).toEqual(["overlap"]);
    expect(kinds([{ start: 0, end: 2, text: "Một" }, { start: 2.01, end: 4, text: "Ba" }])).toEqual(["gap"]);
    expect(kinds([{ start: 0, end: 0.2, text: "Một" }])).toEqual(["too-short"]);
    expect(kinds([{ start: 0, end: 9, text: "Một" }])).toEqual(["too-long"]);
    expect(kinds([{ start: 0, end: 1, text: "Một câu dài hơn mức đọc kịp" }])).toEqual(["reading-speed"]);
    expect(kinds([{ start: 0, end: 5, text: "chữ ".repeat(20).trim() }])).toEqual(["length"]);
    expect(kinds([{ start: 2, end: 1, text: " " }])).toEqual(["empty", "order"]);
    expect(kinds([{ start: 0, end: 2, text: "Một hai", words: [{ text: "Một", start: 0, end: 1 }] }])).toEqual(["words"]);
  });
  it("maps time to frames at any frame rate", () => {
    const cues: Cue[] = [{ start: 1, end: 2, text: "a" }, { start: 2.067, end: 3, text: "b" }];
    expect(cueFrames(cues[0], 30)).toEqual({ from: 30, to: 60 });
    expect(cueAtFrame(cues, 29, 30)).toBeNull();
    expect(cueAtFrame(cues, 30, 30)?.index).toBe(0);
    expect(cueAtFrame(cues, 60, 30)).toBeNull();
    expect(cueAtFrame(cues, 62, 30)?.index).toBe(1);
    expect(cueAtFrame(cues, 124, 60)?.index).toBe(1);
  });
  it("tracks the spoken word, holding it through silence", () => {
    const words = [{ start: 0 }, { start: 1 }];
    expect([0, 29, 30].map((f) => wordState(words, 0, f, 30))).toEqual(["active", "active", "past"]);
    expect([0, 29, 30, 300].map((f) => wordState(words, 1, f, 30))).toEqual(["future", "future", "active", "active"]);
  });
});
