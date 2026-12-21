/**
 * Color interpolation in linear light (perceptually smoother than mixing sRGB values).
 * Colors are [r, g, b, a] with r, g, b in 0..1 (sRGB encoded) and a in 0..1.
 */
export type RGBA = readonly [number, number, number, number];

export const parseHex = (hex: string): RGBA => {
  let h = hex.trim().replace(/^#/, '');
  if (h.length === 3 || h.length === 4) h = h.split('').map((c) => c + c).join('');
  if (!/^[0-9a-f]{6}([0-9a-f]{2})?$/i.test(h)) throw new Error(`parseHex: invalid color "${hex}"`);
  const n = (i: number) => parseInt(h.slice(i, i + 2), 16) / 255;
  return [n(0), n(2), n(4), h.length === 8 ? n(6) : 1];
};

const toByte = (v: number) => Math.round(Math.min(1, Math.max(0, v)) * 255);

export const toHex = (c: RGBA, withAlpha = false): string =>
  '#' + [c[0], c[1], c[2], ...(withAlpha ? [c[3]] : [])].map((v) => toByte(v).toString(16).padStart(2, '0')).join('');

export const toCss = (c: RGBA): string => `rgba(${toByte(c[0])}, ${toByte(c[1])}, ${toByte(c[2])}, ${+c[3].toFixed(4)})`;

export const srgbToLinear = (v: number): number => (v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4));
export const linearToSrgb = (v: number): number => (v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(v, 1 / 2.4) - 0.055);

/** Mixes two colors in linear light. Accepts hex strings or RGBA tuples. */
export const mixColor = (a: RGBA | string, b: RGBA | string, t: number): RGBA => {
  const ca = typeof a === 'string' ? parseHex(a) : a;
  const cb = typeof b === 'string' ? parseHex(b) : b;
  const m = (x: number, y: number) => linearToSrgb(srgbToLinear(x) + (srgbToLinear(y) - srgbToLinear(x)) * t);
  return [m(ca[0], cb[0]), m(ca[1], cb[1]), m(ca[2], cb[2]), ca[3] + (cb[3] - ca[3]) * t];
};

/** Samples a multi-stop gradient at t in [0, 1]. Stops are [position, color]. */
export const sampleGradient = (stops: readonly (readonly [number, RGBA | string])[], t: number): RGBA => {
  if (stops.length === 0) throw new Error('sampleGradient: no stops');
  const first = stops[0], last = stops[stops.length - 1];
  const norm = (c: RGBA | string) => (typeof c === 'string' ? parseHex(c) : c);
  if (t <= first[0]) return norm(first[1]);
  if (t >= last[0]) return norm(last[1]);
  for (let i = 0; i < stops.length - 1; i++) {
    const [p0, c0] = stops[i], [p1, c1] = stops[i + 1];
    if (t >= p0 && t <= p1) return mixColor(c0, c1, p1 === p0 ? 0 : (t - p0) / (p1 - p0));
  }
  return norm(last[1]);
};
