import path from "node:path";
import { describe, expect, it } from "vitest";
import { marginSafeArea } from "../render/formats";
import { neutralFonts } from "./fonts/neutral";
import { fitText, fitTextGroup, layoutText, overflows, type TextLayout } from "./layout";
import { markupToPlain, parseMarkup, splitTokens, type Run } from "./markup";
import { fontCodePoints, missingCharacters } from "./node/font-coverage";
import { layoutNumber } from "./number-layout";
import { formatNumber } from "./numbers";
import { placeBox } from "./placement";
import { NEUTRAL_PRESETS, resolvePreset } from "./presets";
import { unitStyle } from "./reveal";
import { SCIENTIFIC_SYMBOLS } from "./symbols";
import { testMeasurer } from "./test-measurer";
import type { TextStyle } from "./types";
import { bindsToNext, graphemeCount, isNumberWithUnit, normalizeText, stripDiacritics, upperVi, VIETNAMESE_LETTERS } from "./vietnamese";

const style: TextStyle = { fontFamily: "Test", fontWeight: 400, fontSize: 100, lineHeight: 1.4 };
const lay = (t: string, maxWidth: number, o: Partial<Parameters<typeof layoutText>[3]> = {}) => layoutText(t, style, testMeasurer, { maxWidth, ...o });
const lines = (l: TextLayout) => l.lines.map((x) => x.words.map((w) => w.plain).join(" "));

describe("vietnamese", () => {
  it("lists all letters once, precomposed", () => {
    expect(new Set(VIETNAMESE_LETTERS).size).toBe(146);
    expect(VIETNAMESE_LETTERS.every((c) => [...c].length === 1)).toBe(true);
  });
  it("normalizes decomposed input and counts graphemes", () => {
    const nfd = "Tiếng Việt".normalize("NFD");
    expect(nfd.length).toBeGreaterThan(10);
    expect(normalizeText(nfd)).toBe("Tiếng Việt");
    expect(graphemeCount(nfd)).toBe(10);
  });
  it("handles case and diacritics", () => {
    expect(upperVi("đường ấy")).toBe("ĐƯỜNG ẤY");
    expect(stripDiacritics("Đặng Thuỳ Trâm")).toBe("Dang Thuy Tram");
  });
  it("knows words that bind to the next one", () => {
    expect(bindsToNext("của")).toBe(true);
    expect(bindsToNext("Những")).toBe(true);
    expect(bindsToNext("là,")).toBe(false);
    expect(bindsToNext("nước")).toBe(false);
    expect(isNumberWithUnit("300", "km")).toBe(true);
    expect(isNumberWithUnit("2,5", "triệu.")).toBe(true);
    expect(isNumberWithUnit("300", "người")).toBe(false);
  });
});

describe("fonts", () => {
  const resolve = (url: string) => path.join(process.cwd(), url.replace(/^\/@fs/, "").replace(process.cwd(), "").replace(/\?.*$/, ""));
  it.each([400, 500, 600, 700])("neutral set covers Vietnamese in one family and all symbols at weight %i", (weight) => {
    expect(missingCharacters(neutralFonts.faces, VIETNAMESE_LETTERS, { families: ["Be Vietnam Pro"], weight, resolve })).toEqual([]);
    expect(missingCharacters(neutralFonts.faces, SCIENTIFIC_SYMBOLS, { weight, resolve })).toEqual([]);
  });
  it("detects what a font lacks", () => {
    const latin = neutralFonts.faces.filter((f) => f.family === "Be Vietnam Pro");
    expect(missingCharacters(latin, "aα⇌", { weight: 400, resolve })).toEqual(["α", "⇌"]);
    expect(fontCodePoints(resolve(latin[0].url)).has("a".codePointAt(0)!)).toBe(true);
  });
});

describe("markup", () => {
  const runs = (s: string): Run[][] => parseMarkup(s).paragraphs[0].map((w) => w.runs);
  const show = (rs: Run[]): string =>
    rs.map((r) => (r.kind === "text" ? { base: r.text, sub: `_${r.text}`, sup: `^${r.text}` }[r.script] : r.kind === "stack" ? `[${r.sup}/${r.sub}]` : `<${r.arrow}>`)).join("|");
  it.each([
    ["\\ce{H2O}", "H|_2|O"],
    ["\\ce{6CO2}", "6CO|_2"],
    ["\\ce{SO4^2-}", "SO|_4|^2−"],
    ["\\ce{Fe^3+}", "Fe|^3+"],
    ["\\ce{Na+}", "Na|^+"],
    ["\\ce{OH-}", "OH|^−"],
    ["\\ce{Ca(OH)2}", "Ca(OH)|_2"],
    ["\\ce{[Cu(NH3)4]^2+}", "[Cu(NH|_3|)|_4|]|^2+"],
    ["\\ce{CuSO4.5H2O}", "CuSO|_4|·5H|_2|O"],
    ["\\ce{^{14}_{6}C}", "[14/6]|C"],
    ["\\ce{(C2H4)_n}", "(C|_2|H|_4|)|_n"],
    ["\\ce{CH2=CH2}", "CH|_2|=CH|_2"],
    ["\\m{x_i^2}", "x|[2/i]"],
    ["\\m{10^{-19}}", "10|^−19"],
    ["\\m{\\Delta T}", "ΔT"],
    ["\\m{x \\ne \\pm \\infty}", "x ≠ ±∞"],
    ["\\m{\\lambda = 5}", "λ = 5"],
    ["\\m{5\\times 10^3}", "5 × 10|^3"],
    ["m²", "m|^2"],
    ["CO₂,", "CO|_2|,"],
  ])("%s", (src, expected) => {
    expect(runs(src).map(show).join(" ")).toBe(expected);
  });
  it("parses equations with conditions and exports readable text", () => {
    const eq = "\\ce{2KClO3 ->[t°, MnO2] 2KCl + 3O2 ^}";
    expect(parseMarkup(eq).paragraphs[0]).toHaveLength(6);
    expect(markupToPlain(eq)).toBe("2KClO₃ →(t°, MnO₂) 2KCl + 3O₂ ↑");
    expect(markupToPlain("\\ce{N2 + 3H2 <=> 2NH3}")).toBe("N₂ + 3H₂ ⇌ 2NH₃");
    expect(markupToPlain("Khí \\ce{CO2}, \\m{6,022 \\times 10^{23}} hạt")).toBe("Khí CO₂, 6,022 × 10²³ hạt");
  });
  it("splits tokens outside formulas and joins attached punctuation", () => {
    expect(splitTokens("Đốt \\ce{2H2 + O2 -> 2H2O}, rồi  nghỉ")).toEqual(["Đốt", "\\ce{2H2 + O2 -> 2H2O},", "rồi", "nghỉ"]);
    const p = parseMarkup("(\\ce{CO2}) và");
    expect(p.paragraphs[0].map((w) => show(w.runs))).toEqual(["(|CO|_2|)", "và"]);
    expect(p.sourceCount).toBe(2);
  });
  it("numbers source tokens like splitTokens", () => {
    for (const s of ["a \\ce{A + B} c", "\\ce{A + B},x y", "x\\m{a = b} \\m{c}", "một\nhai ba"]) {
      const p = parseMarkup(s);
      expect(p.sourceCount).toBe(splitTokens(s).length);
      expect(Math.max(...p.paragraphs.flat().map((w) => w.source))).toBe(p.sourceCount - 1);
    }
  });
  it("rejects broken markup", () => {
    expect(() => parseMarkup("\\ce{H2O")).toThrow(/unclosed/);
    expect(() => parseMarkup("\\m{\\foo}")).toThrow(/unknown symbol/);
    expect(() => parseMarkup("\\m{x^{a_b}}")).toThrow(/nested/);
  });
});

describe("layout", () => {
  const long = "Ánh sáng mặt trời đi qua lá cây và biến nước thành năng lượng của sự sống";
  it("never exceeds the width and keeps every word in order", () => {
    for (const width of [500, 730, 1000, 1500]) {
      for (const wrap of ["greedy", "balanced"] as const) {
        const l = lay(long, width, { wrap });
        expect(l.overflow.width).toBe(false);
        expect(lines(l).join(" ")).toBe(long);
        for (const line of l.lines) {
          const last = line.words[line.words.length - 1];
          expect(last.x + last.width).toBeCloseTo(line.width);
          expect(line.width).toBeLessThanOrEqual(width + 0.01);
        }
      }
    }
  });
  it("balances without adding lines and avoids ending a line with a function word", () => {
    const g = lay(long, 1500, { wrap: "greedy" });
    const b = lay(long, 1500);
    expect(b.lines.length).toBe(g.lines.length);
    const spread = (l: TextLayout) => Math.max(...l.lines.map((x) => x.width)) - Math.min(...l.lines.map((x) => x.width));
    expect(spread(b)).toBeLessThan(spread(g));
    for (const line of b.lines.slice(0, -1)) expect(bindsToNext(line.words[line.words.length - 1].plain)).toBe(false);
  });
  it("keeps numbers with units and chosen phrases together", () => {
    for (let width = 700; width < 1600; width += 50) {
      const l = lines(lay("Trái Đất cách Mặt Trời khoảng 150 triệu km", width, { keepTogether: ["Trái Đất", "Mặt Trời"] }));
      expect(l.some((x) => /150$|triệu$|Trái$|Mặt$/.test(x))).toBe(false);
    }
  });
  it("honours newlines and reports overflow", () => {
    expect(lines(lay("Một\nHai ba", 2000))).toEqual(["Một", "Hai ba"]);
    expect(lay("Một hai ba bốn", 300, { maxLines: 2 }).overflow.lines).toBe(true);
    expect(lay("Supercalifragilistic", 300).overflow.width).toBe(true);
    expect(lay("a\nb\nc", 300, { maxHeight: 200 }).overflow.height).toBe(true);
    expect(lay("", 300).lines).toHaveLength(1);
  });
  it("shrinks to fit and finds the largest size", () => {
    const o = { maxWidth: 900, maxLines: 2, minFontSize: 20 };
    const l = fitText(long, style, testMeasurer, o);
    expect(overflows(l)).toBe(false);
    expect(l.fontSize).toBeLessThan(100);
    expect(overflows(layoutText(long, { ...style, fontSize: l.fontSize + 0.5 }, testMeasurer, o))).toBe(true);
    expect(overflows(fitText(long, style, testMeasurer, { ...o, minFontSize: 90 }))).toBe(true);
    expect(new Set(fitTextGroup(["ngắn", long], style, testMeasurer, o).map((x) => x.fontSize)).size).toBe(1);
  });
  it("shrinks rather than split a phrase, and splits only as a last resort", () => {
    const o = { maxWidth: 420, maxLines: 3, minFontSize: 20, keepTogether: ["Quang hợp"] };
    expect(lines(fitText("Quang hợp", style, testMeasurer, o))).toEqual(["Quang hợp"]);
    const forced = fitText("Quang hợp", style, testMeasurer, { ...o, minFontSize: 95 });
    expect([forced.lines.length, forced.splitsPhrase, overflows(forced)]).toEqual([2, true, false]);
  });
  it("spreads lines only when stacked marks would touch", () => {
    const tight = { ...style, lineHeight: 1.1 };
    const at = (t: string) => layoutText(t, tight, testMeasurer, { maxWidth: 2000 }).lines[1].top;
    expect(at("anh\nem")).toBeCloseTo(110);
    expect(at("ẬẶ\nẾỀ")).toBeCloseTo((0.24 + 1.12 + 0.05) * 100);
  });
  it("stretches arrows to their conditions and keeps labels off the shaft", () => {
    const [a, arrow, b] = lay("\\ce{A ->[xúc tác, t°][p] B}", 2000).lines[0].words;
    const shape = arrow.pieces[0];
    const [label] = arrow.pieces.slice(1);
    expect(shape.kind).toBe("arrow");
    expect(shape.width).toBeGreaterThan(label.width);
    expect(label.rise).toBeGreaterThan(shape.rise);
    expect(b.x).toBeGreaterThan(a.x + a.width + arrow.width);
  });
  it("uppercases text but not formulas", () => {
    const l = layoutText("khí \\ce{NaCl}", { ...style, uppercase: true }, testMeasurer, { maxWidth: 2000 });
    expect(l.lines[0].words.flatMap((w) => w.pieces.map((p) => (p.kind === "text" ? p.text : "")))).toEqual(["KHÍ", "NaCl"]);
  });
});

describe("numbers", () => {
  it.each<[number, Parameters<typeof formatNumber>[1], string]>([
    [1234567.891, { decimals: 2 }, "1.234.567,89"],
    [1234567.891, { decimals: 2, locale: "en" }, "1,234,567.89"],
    [-0.4, {}, "0"],
    [-1500, {}, "−1.500"],
    [12, { signed: true, suffix: " %" }, "+12 %"],
    [2500000, { notation: "compact", decimals: 1 }, "2,5 triệu"],
    [999999, { notation: "compact" }, "1 triệu"],
    [999.6, { notation: "compact" }, "1 nghìn"],
    [6.022e23, { notation: "scientific", decimals: 3 }, "\\m{6,022 \\times 10^{23}}"],
    [2024, { grouping: false }, "2024"],
  ])("%s", (v, f, out) => expect(formatNumber(v, f)).toBe(out));
  it("rejects values it cannot show", () => {
    expect(() => formatNumber(NaN)).toThrow();
    expect(() => formatNumber(1e22)).toThrow(/scientific/);
  });
  it("uses equal digit cells", () => {
    const a = layoutNumber("1.111", style, testMeasurer);
    const b = layoutNumber("8.888", style, testMeasurer);
    expect(a.width).toBe(b.width);
  });
});

describe("placement, presets, reveal", () => {
  const canvas = { width: 1440, height: 2560 };
  const safe = marginSafeArea(1440, 2560, 0.1);
  it("anchors in the safe area and clamps offsets", () => {
    expect(placeBox(canvas, safe, { width: 400, height: 100 }, "bottom")).toMatchObject({ x: 520, y: 2204 });
    expect(placeBox(canvas, safe, { width: 400, height: 100 }, "bottom-right", { x: 500, y: 500 })).toMatchObject({ x: 896, y: 2204 });
    expect(placeBox(canvas, safe, { width: 400, height: 100 }, "top-left")).toMatchObject({ x: 144, y: 256 });
  });
  it("resolves presets by the short edge", () => {
    const a = resolvePreset(NEUTRAL_PRESETS.subtitle, canvas);
    const b = resolvePreset(NEUTRAL_PRESETS.subtitle, { width: 2560, height: 1440 });
    expect(a).toEqual(b);
    expect(a.style.fontSize).toBeCloseTo(72);
    expect(() => resolvePreset({ ...NEUTRAL_PRESETS.body, minSize: 0.5 }, canvas)).toThrow(/minSize/);
  });
  it("animates from hidden to exactly neutral", () => {
    const r = { unit: "word", start: 10, duration: 10, each: 5, dy: 0.5, blur: 0.1 } as const;
    expect(unitStyle(10, 0, 3, 100, r)).toEqual({ opacity: 0, transform: "translate(0px, 50px) scale(1)", filter: "blur(10px)" });
    expect(unitStyle(20, 0, 3, 100, r)).toEqual({ opacity: 1, transform: undefined, filter: undefined });
    expect(unitStyle(20, 2, 3, 100, r).opacity).toBe(0);
    expect(unitStyle(60, 0, 1, 100, r, { unit: "word", start: 40, duration: 20 }).opacity).toBe(0);
  });
});
