import { describe, expect, it } from "vitest";
import { mergeThresholds, QaContextSchema } from "./config";
import { detectLocalFlicker, LocalFlickerScan } from "./video-detectors";

const { thresholds } = mergeThresholds([]);
const W = 120;
const H = 60;
type YCbCr = readonly [y: number, cb: number, cr: number];

/** One planar YCbCr frame; `at` gives the colour of a pixel. */
const frame = (at: (x: number, y: number) => YCbCr): Uint8Array => {
  const px = new Uint8Array(W * H * 3);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) at(x, y).forEach((v, p) => (px[(p * H + y) * W + x] = v));
  return px;
};
const GREY: YCbCr = [90, 128, 128];
const block = (x: number, y: number) => x >= 30 && x < 60 && y >= 15 && y < 45;

const check = (count: number, at: (f: number, x: number, y: number) => YCbCr, intentional = {}, skip?: Set<number>, visibleHeight?: number) => {
  const scan = new LocalFlickerScan(W, H, thresholds.flicker);
  for (let f = 0; f < count; f++) scan.push(frame((x, y) => at(f, x, y)));
  return detectLocalFlicker(scan.result, thresholds, QaContextSchema.parse({ intentional }), skip, visibleHeight);
};

describe("local flicker", () => {
  const blink = (f: number, x: number, y: number): YCbCr => (f >= 10 && f < 20 && f % 2 === 0 && block(x, y) ? [200, 128, 128] : GREY);

  it("finds a blinking block and where it is", () => {
    expect(check(30, blink)).toMatchObject([
      { check: "flicker", severity: "error", frames: [9, 19], measured: { areaPercent: 12.5, maxLumaJump: 110, maxChromaJump: 0 } },
    ]);
    expect(check(30, blink)[0]!.message).toContain("x 25-50 %, y 25-75 %");
    // Two frames on, two frames off.
    expect(check(30, (f, x, y) => (f % 4 < 2 && block(x, y) ? [200, 128, 128] : GREY))).toHaveLength(1);
  });

  it("finds a colour strobe of constant brightness", () => {
    const strobe = check(12, (f) => (f % 2 ? [90, 80, 200] : [90, 90, 60]));
    expect(strobe).toMatchObject([{ severity: "error", frames: [0, 11], measured: { areaPercent: 100, maxLumaJump: 0, maxChromaJump: 140 } }]);
    expect(strobe[0]!.message).toMatch(/^Colour flicker/);
  });

  it("ignores objects that move through the picture", () => {
    // Bars of different widths crossing at 12 px per frame, and one bar that swings back and forth.
    const bars = [0, 34, 52, 95, 141, 170];
    expect(check(40, (f, x) => (bars.some((b, i) => x >= f * 12 - b && x < f * 12 - b + 6 + i * 3) ? [220, 128, 128] : GREY))).toEqual([]);
    expect(check(60, (f, x) => (Math.abs(x - 60 - 40 * Math.sin(f / 5)) < 8 ? [220, 128, 128] : GREY))).toEqual([]);
  });

  it("ignores a cut, a single flash and changes that are too small or too few", () => {
    expect(check(30, (f) => (f < 12 ? GREY : [200, 100, 150]))).toEqual([]);
    expect(check(30, (f, x, y) => (f === 12 && block(x, y) ? [250, 128, 128] : GREY))).toEqual([]);
    expect(check(30, (f, x, y) => (f % 2 && block(x, y) ? [94, 128, 128] : GREY))).toEqual([]);
    expect(check(30, (f, x, y) => (f % 2 && x < 15 && y < 15 ? [200, 128, 128] : GREY))).toEqual([]);
  });

  it("respects declared ranges and frames already reported", () => {
    expect(check(30, blink, { flicker: [[10, 19]] })).toMatchObject([{ severity: "intentional" }]);
    expect(check(30, blink, { flicker: [[0, 1]] })).toMatchObject([{ severity: "error" }]);
    expect(check(30, blink, {}, new Set(Array.from({ length: 30 }, (_, f) => f)))).toEqual([]);
  });

  it("scales the position when the frame code band is cropped away", () => {
    expect(check(30, blink, {}, undefined, 0.8)[0]!.message).toContain("y 20-60 %");
  });
});
