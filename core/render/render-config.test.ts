import { describe, expect, it } from "vitest";
import { aspectLabel, FORMATS, makeFormat, marginSafeArea, parseAspect, toEven } from "./formats";
import { checkFrameSequence, decodeFrameCode, DEFAULT_FRAME_CODE_REGION, encodeFrameCode, FRAME_CODE_CELLS, FRAME_CODE_MAX } from "./frame-code";
import { DEFAULT_CONCURRENCY, QUALITY_PRESETS, QualityPresetSchema, RenderJobSchema, resolveRenderSettings } from "./presets";

const canvas = { width: 1440, height: 2560, fps: 30, durationInFrames: 150 };

describe("formats", () => {
  it("defaults to 9:16 1440x2560 @ 30 fps", () => {
    expect(FORMATS["vertical-9x16"]).toMatchObject({ width: 1440, height: 2560, fps: 30 });
    expect(aspectLabel(1440, 2560)).toBe("9:16");
  });

  it("builds custom formats with even dimensions", () => {
    expect(makeFormat("4:5", 2000)).toMatchObject({ width: 1600, height: 2000 });
    expect(makeFormat("16:9", 1921)).toMatchObject({ width: 1922, height: 1080 });
    expect(makeFormat("21:9", 2560).height % 2).toBe(0);
    expect(toEven(1081)).toBe(1082);
    expect(() => parseAspect("wide")).toThrow();
    expect(parseAspect("9x16")).toEqual([9, 16]);
  });

  it("computes platform-neutral safe areas", () => {
    expect(marginSafeArea(1440, 2560, 0.05)).toEqual({ top: 128, right: 72, bottom: 128, left: 72 });
  });
});

describe("quality presets", () => {
  it("are valid against the preset schema", () => {
    for (const p of Object.values(QUALITY_PRESETS)) expect(QualityPresetSchema.parse(p)).toEqual(p);
  });

  it("scale the output, not the composition", () => {
    const preview = resolveRenderSettings("preview", canvas);
    expect(preview.output).toEqual({ width: 720, height: 1280 });
    expect(preview.composition).toEqual(canvas);
    expect(preview.concurrency).toBe(DEFAULT_CONCURRENCY);
    expect(resolveRenderSettings("production", canvas)).toMatchObject({ output: { width: 1440, height: 2560 }, imageFormat: "png", jpegQuality: undefined });
  });

  it("apply per-job overrides for resolution, fps and encoder", () => {
    const s = resolveRenderSettings("standard", canvas, { width: 1920, height: 1080, fps: 24, crf: 18, concurrency: 1 });
    expect(s.composition).toMatchObject({ width: 1920, height: 1080, fps: 24 });
    expect(s.output).toEqual({ width: 1920, height: 1080 });
    expect(s).toMatchObject({ crf: 18, concurrency: 1 });
  });

  it("rejects odd or fractional output sizes", () => {
    expect(() => resolveRenderSettings("preview", { ...canvas, width: 1442, height: 2562 })).toThrow(/odd dimension/);
    expect(() => resolveRenderSettings("preview", { ...canvas, width: 1441 })).toThrow(/whole numbers/);
  });

  it("validates render jobs", () => {
    expect(RenderJobSchema.parse({ compositionId: "Core-Render-TestCard" })).toMatchObject({ quality: "preview", inputProps: {}, overrides: {} });
    expect(() => RenderJobSchema.parse({ compositionId: "bad id" })).toThrow();
    expect(() => RenderJobSchema.parse({ compositionId: "X", overrides: { fps: 29 } })).toThrow(/fps must be one of/);
    expect(RenderJobSchema.parse({ compositionId: "X", overrides: { concurrency: "50%" } }).overrides.concurrency).toBe("50%");
  });
});

describe("frame code", () => {
  /** Paints the strip into a synthetic grayscale frame, the way the composition draws it. */
  const paint = (frame: number, width = 360, height = 640, noise = 0) => {
    const img = new Uint8Array(width * height).fill(40);
    const r = DEFAULT_FRAME_CODE_REGION;
    const cells = encodeFrameCode(frame);
    const cellW = (r.width * width) / FRAME_CODE_CELLS;
    for (let y = Math.floor(r.y * height); y < Math.floor((r.y + r.height) * height); y++) {
      for (let x = Math.floor(r.x * width); x < Math.floor((r.x + r.width) * width); x++) {
        const c = Math.min(FRAME_CODE_CELLS - 1, Math.floor((x - r.x * width) / cellW));
        const base = cells[c] ? 255 : 0;
        img[y * width + x] = Math.max(0, Math.min(255, base + Math.round(Math.sin(x * 12.9898 + y * 78.233) * noise)));
      }
    }
    return img;
  };

  it("round-trips frame numbers, including the extremes", () => {
    for (const f of [0, 1, 2, 149, 1799, 54321, FRAME_CODE_MAX]) expect(decodeFrameCode(paint(f), 360, 640).frame).toBe(f);
  });

  it("survives compression-like noise", () => {
    expect(decodeFrameCode(paint(1234, 360, 640, 60), 360, 640).frame).toBe(1234);
  });

  it("reports unreadable frames instead of guessing", () => {
    expect(decodeFrameCode(new Uint8Array(360 * 640).fill(128), 360, 640)).toMatchObject({ frame: null, error: "contrast" });
    const flipped = paint(77);
    // Corrupt one data cell: parity must catch it.
    const r = DEFAULT_FRAME_CODE_REGION;
    const cellW = (r.width * 360) / FRAME_CODE_CELLS;
    const x0 = Math.floor(r.x * 360 + cellW * 16);
    for (let y = Math.floor(r.y * 640); y < Math.floor((r.y + r.height) * 640); y++) {
      for (let x = x0; x < x0 + Math.floor(cellW); x++) flipped[y * 360 + x] = flipped[y * 360 + x]! > 127 ? 0 : 255;
    }
    expect(decodeFrameCode(flipped, 360, 640).error).toBe("parity");
    expect(() => encodeFrameCode(-1)).toThrow();
  });

  it("detects missing, duplicated, reordered and unreadable frames", () => {
    expect(checkFrameSequence([0, 1, 2, 3], [0, 1, 2, 3]).ok).toBe(true);
    const r = checkFrameSequence([0, 1, 1, 3, 2, null], [0, 1, 2, 3, 4]);
    expect(r).toMatchObject({ ok: false, missing: [4], duplicated: [1], outOfOrder: [4], unreadable: [5] });
  });
});
