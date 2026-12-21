/**
 * Minimal RGB bitmap drawing used for QA artefacts (contact sheets, waveforms, diff images), so
 * they work with any FFmpeg build (Remotion's bundled FFmpeg has no drawtext/tile filters).
 */
export interface Bitmap {
  width: number;
  height: number;
  /** RGB24, row-major. */
  data: Uint8Array;
}

export type Rgb = [number, number, number];

export function createBitmap(width: number, height: number, fill: Rgb = [0, 0, 0]): Bitmap {
  const data = new Uint8Array(width * height * 3);
  for (let i = 0; i < width * height; i++) data.set(fill, i * 3);
  return { width, height, data };
}

export function fillRect(img: Bitmap, x: number, y: number, w: number, h: number, c: Rgb, alpha = 1): void {
  const x0 = Math.max(0, Math.floor(x));
  const y0 = Math.max(0, Math.floor(y));
  const x1 = Math.min(img.width, Math.ceil(x + w));
  const y1 = Math.min(img.height, Math.ceil(y + h));
  for (let yy = y0; yy < y1; yy++) {
    for (let xx = x0; xx < x1; xx++) {
      const i = (yy * img.width + xx) * 3;
      for (let k = 0; k < 3; k++) img.data[i + k] = Math.round(img.data[i + k]! * (1 - alpha) + c[k]! * alpha);
    }
  }
}

export function strokeRect(img: Bitmap, x: number, y: number, w: number, h: number, c: Rgb, t = 2): void {
  fillRect(img, x, y, w, t, c);
  fillRect(img, x, y + h - t, w, t, c);
  fillRect(img, x, y, t, h, c);
  fillRect(img, x + w - t, y, t, h, c);
}

/** Copies an RGB source (same layout) into `img` at (x, y). */
export function blit(img: Bitmap, src: Bitmap, x: number, y: number): void {
  for (let yy = 0; yy < src.height; yy++) {
    const ty = y + yy;
    if (ty < 0 || ty >= img.height) continue;
    for (let xx = 0; xx < src.width; xx++) {
      const tx = x + xx;
      if (tx < 0 || tx >= img.width) continue;
      const s = (yy * src.width + xx) * 3;
      const d = (ty * img.width + tx) * 3;
      img.data[d] = src.data[s]!;
      img.data[d + 1] = src.data[s + 1]!;
      img.data[d + 2] = src.data[s + 2]!;
    }
  }
}

// 5×7 glyphs, one string of 35 bits per character (rows top to bottom).
const GLYPHS: Record<string, string> = {
  "0": "01110100011001110101110011000101110",
  "1": "00100011000010000100001000010001110",
  "2": "01110100010000100010001000100011111",
  "3": "11110000010000101110000010000111110",
  "4": "00010001100101010010111110001000010",
  "5": "11111100001111000001000011000101110",
  "6": "00110010001000011110100011000101110",
  "7": "11111000010001000100010000100001000",
  "8": "01110100011000101110100011000101110",
  "9": "01110100011000101111000010001001100",
  ":": "00000011000110000000011000110000000",
  ".": "00000000000000000000000000110001100",
  "-": "00000000000000011111000000000000000",
  "/": "00001000100001000100010000100010000",
  f: "00110010010100011100010000100001000",
  s: "00000000000111010000011100000111110",
  x: "00000000001000101010001000101010001",
  " ": "00000000000000000000000000000000000",
};

/** Draws text with the built-in 5×7 font (digits, ": . - / f s x" and space). Returns the width drawn. */
export function drawText(img: Bitmap, text: string, x: number, y: number, c: Rgb, scale = 2): number {
  let cx = x;
  for (const ch of text) {
    const g = GLYPHS[ch] ?? GLYPHS[" "]!;
    for (let row = 0; row < 7; row++) {
      for (let col = 0; col < 5; col++) {
        if (g[row * 5 + col] === "1") fillRect(img, cx + col * scale, y + row * scale, scale, scale, c);
      }
    }
    cx += 6 * scale;
  }
  return cx - x;
}

export const textHeight = (scale = 2) => 7 * scale;
