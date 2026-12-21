/**
 * Camera path visualization: frustum geometry for 3D debug drawing and
 * dependency-free SVG plots (top / side / front views, speed graphs) for docs,
 * QA reports and on-screen overlays.
 */
import { DEG2RAD } from '../animation/math/scalar';
import { type Vec3, add3, scale3 } from '../animation/math/vec';
import { quatForward, quatRight, quatUp } from '../animation/math/quat';
import type { CameraShot, CameraState } from './types';

/** World-space corners of the view frustum slice at `depth` (TL, TR, BR, BL). */
export const frustumCorners = (s: CameraState, aspect: number, depth = 1): [Vec3, Vec3, Vec3, Vec3] => {
  const h = Math.tan((s.fov * DEG2RAD) / 2) * depth;
  const w = h * aspect;
  const f = quatForward(s.quaternion), r = quatRight(s.quaternion), u = quatUp(s.quaternion);
  const c = add3(s.position, scale3(f, depth));
  const at = (x: number, y: number) => add3(c, add3(scale3(r, x * w), scale3(u, y * h)));
  return [at(-1, 1), at(1, 1), at(1, -1), at(-1, -1)];
};

export interface PathSamples {
  states: CameraState[];
  positions: Vec3[];
  forwards: Vec3[];
}

export const sampleCameraPath = (shot: CameraShot, fps: number, step = 1): PathSamples => {
  const states: CameraState[] = [];
  for (let f = 0; f < shot.durationInFrames; f += step) states.push(shot.evaluate(f, fps));
  if ((shot.durationInFrames - 1) % step !== 0) states.push(shot.evaluate(shot.durationInFrames - 1, fps));
  return { states, positions: states.map((s) => s.position), forwards: states.map((s) => quatForward(s.quaternion)) };
};

export type PlotPlane = 'top' | 'side' | 'front';

export interface PathPlotOptions {
  plane?: PlotPlane;
  width?: number;
  height?: number;
  /** Extra points to draw (subjects, targets), included in the bounds. */
  markers?: readonly { position: Vec3; label?: string }[];
  /** Draw a frustum wedge every N samples (default ~8 wedges). */
  frustumEvery?: number;
  aspect?: number;
  /** Index of the sample to highlight (e.g. the current frame). */
  highlight?: number;
  /** Indices where cuts happen (path is broken there). */
  cuts?: readonly number[];
  title?: string;
  /** Colors (defaults are neutral technical colors). */
  colors?: { background?: string; grid?: string; path?: string; slow?: string; fast?: string; frustum?: string; text?: string; highlight?: string };
  /** Fixed world bounds [minA, minB, maxA, maxB] in plot axes; auto when omitted. */
  bounds?: readonly [number, number, number, number];
}

const project = (p: Vec3, plane: PlotPlane): [number, number] =>
  plane === 'top' ? [p[0], p[2]] : plane === 'side' ? [p[2], p[1]] : [p[0], p[1]];

const hexToRgb = (h: string): [number, number, number] => {
  const x = h.replace('#', '');
  return [parseInt(x.slice(0, 2), 16), parseInt(x.slice(2, 4), 16), parseInt(x.slice(4, 6), 16)];
};
const mixHex = (a: string, b: string, t: number): string => {
  const A = hexToRgb(a), B = hexToRgb(b);
  return `rgb(${A.map((v, i) => Math.round(v + (B[i] - v) * t)).join(',')})`;
};
const esc = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]!);

/**
 * SVG plot of a camera path. Path segments are colored by speed (slow -> fast),
 * wedges show where the camera looks, and the highlight marks the current sample.
 * Y axis of the plot: top view = +Z downward (as seen from above), side/front = +Y up.
 */
export const cameraPathSvg = (samples: PathSamples, o: PathPlotOptions = {}): string => {
  const plane = o.plane ?? 'top';
  const W = o.width ?? 400, H = o.height ?? 400;
  const col = { background: '#111418', grid: '#2a2f36', path: '#9aa4b2', slow: '#4f8cff', fast: '#ff7a45', frustum: '#c8d0da', text: '#c8d0da', highlight: '#ffffff', ...o.colors };
  const pts2 = samples.positions.map((p) => project(p, plane));
  const markers2 = (o.markers ?? []).map((m) => ({ ...m, p: project(m.position, plane) }));
  let [minA, minB, maxA, maxB] = o.bounds ?? [Infinity, Infinity, -Infinity, -Infinity];
  if (!o.bounds) {
    for (const [a, b] of [...pts2, ...markers2.map((m) => m.p)]) {
      minA = Math.min(minA, a); maxA = Math.max(maxA, a); minB = Math.min(minB, b); maxB = Math.max(maxB, b);
    }
    const pad = Math.max(maxA - minA, maxB - minB, 1) * 0.12;
    minA -= pad; maxA += pad; minB -= pad; maxB += pad;
  }
  const span = Math.max(maxA - minA, maxB - minB);
  const scale = (Math.min(W, H) - 20) / span;
  const cx = (minA + maxA) / 2, cy = (minB + maxB) / 2;
  const flipY = plane !== 'top';
  const toSvg = ([a, b]: [number, number]): [number, number] => [W / 2 + (a - cx) * scale, H / 2 + (flipY ? -1 : 1) * (b - cy) * scale];

  const parts: string[] = [];
  parts.push(`<rect width="${W}" height="${H}" fill="${col.background}"/>`);
  // Grid, 1 unit spacing (or coarser for large scenes).
  const gridStep = Math.pow(10, Math.floor(Math.log10(span / 2)));
  for (let g = Math.ceil((cx - span) / gridStep) * gridStep; g <= cx + span; g += gridStep) {
    const [x] = toSvg([g, cy]);
    if (x >= 0 && x <= W) parts.push(`<line x1="${x.toFixed(1)}" y1="0" x2="${x.toFixed(1)}" y2="${H}" stroke="${col.grid}" stroke-width="1"/>`);
  }
  for (let g = Math.ceil((cy - span) / gridStep) * gridStep; g <= cy + span; g += gridStep) {
    const [, y] = toSvg([cx, g]);
    if (y >= 0 && y <= H) parts.push(`<line x1="0" y1="${y.toFixed(1)}" x2="${W}" y2="${y.toFixed(1)}" stroke="${col.grid}" stroke-width="1"/>`);
  }
  // Speed-colored path.
  const cuts = new Set(o.cuts ?? []);
  const steps = pts2.map((p, i) => (i === 0 ? 0 : Math.hypot(p[0] - pts2[i - 1][0], p[1] - pts2[i - 1][1])));
  const maxStep = Math.max(1e-9, ...steps);
  for (let i = 1; i < pts2.length; i++) {
    if (cuts.has(i)) continue;
    const [x1, y1] = toSvg(pts2[i - 1]);
    const [x2, y2] = toSvg(pts2[i]);
    parts.push(`<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${x2.toFixed(1)}" y2="${y2.toFixed(1)}" stroke="${mixHex(col.slow, col.fast, steps[i] / maxStep)}" stroke-width="3" stroke-linecap="round"/>`);
  }
  // Frustum wedges.
  const every = o.frustumEvery ?? Math.max(1, Math.floor(samples.states.length / 8));
  const aspect = o.aspect ?? 9 / 16;
  const wedgeDepth = span * 0.06;
  for (let i = 0; i < samples.states.length; i += every) {
    const s = samples.states[i];
    const corners = frustumCorners(s, aspect, wedgeDepth).map((c) => toSvg(project(c, plane)));
    const p = toSvg(project(s.position, plane));
    const d = corners.map((c) => `M${p[0].toFixed(1)} ${p[1].toFixed(1)} L${c[0].toFixed(1)} ${c[1].toFixed(1)}`).join(' ');
    parts.push(`<path d="${d}" stroke="${col.frustum}" stroke-opacity="0.45" stroke-width="1" fill="none"/>`);
  }
  // Markers.
  for (const m of markers2) {
    const [x, y] = toSvg(m.p);
    parts.push(`<rect x="${(x - 4).toFixed(1)}" y="${(y - 4).toFixed(1)}" width="8" height="8" fill="none" stroke="${col.text}" stroke-width="1.5"/>`);
    if (m.label) parts.push(`<text x="${(x + 7).toFixed(1)}" y="${(y + 4).toFixed(1)}" fill="${col.text}" font-family="monospace" font-size="11">${esc(m.label)}</text>`);
  }
  // Start / end.
  if (pts2.length) {
    const [sx, sy] = toSvg(pts2[0]);
    const [ex, ey] = toSvg(pts2[pts2.length - 1]);
    parts.push(`<circle cx="${sx.toFixed(1)}" cy="${sy.toFixed(1)}" r="4" fill="${col.slow}"/>`);
    parts.push(`<circle cx="${ex.toFixed(1)}" cy="${ey.toFixed(1)}" r="4" fill="none" stroke="${col.fast}" stroke-width="2"/>`);
  }
  if (o.highlight !== undefined && samples.states[o.highlight]) {
    const s = samples.states[o.highlight];
    const corners = frustumCorners(s, aspect, wedgeDepth * 1.8).map((c) => toSvg(project(c, plane)));
    const p = toSvg(project(s.position, plane));
    parts.push(`<path d="M${p[0].toFixed(1)} ${p[1].toFixed(1)} ${corners.map((c) => `L${c[0].toFixed(1)} ${c[1].toFixed(1)}`).join(' ')} Z" fill="${col.highlight}" fill-opacity="0.15" stroke="${col.highlight}" stroke-width="1.5"/>`);
    parts.push(`<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="5" fill="${col.highlight}"/>`);
  }
  const label = `${o.title ? esc(o.title) + ' · ' : ''}${plane} view`;
  parts.push(`<text x="8" y="16" fill="${col.text}" font-family="monospace" font-size="12">${label}</text>`);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${parts.join('')}</svg>`;
};

/** Simple line graph of a series (e.g. speed per frame) as SVG. */
export const seriesSvg = (
  values: readonly number[],
  { width = 400, height = 120, color = '#4f8cff', background = '#111418', label = '', highlight }: { width?: number; height?: number; color?: string; background?: string; label?: string; highlight?: number } = {},
): string => {
  const max = Math.max(1e-9, ...values);
  const pts = values.map((v, i) => `${((i / Math.max(1, values.length - 1)) * (width - 16) + 8).toFixed(1)},${(height - 8 - (v / max) * (height - 28)).toFixed(1)}`);
  const hl =
    highlight !== undefined && values[highlight] !== undefined
      ? `<line x1="${((highlight / Math.max(1, values.length - 1)) * (width - 16) + 8).toFixed(1)}" y1="20" x2="${((highlight / Math.max(1, values.length - 1)) * (width - 16) + 8).toFixed(1)}" y2="${height - 8}" stroke="#ffffff" stroke-opacity="0.6"/>`
      : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}"><rect width="${width}" height="${height}" fill="${background}"/><polyline points="${pts.join(' ')}" fill="none" stroke="${color}" stroke-width="2"/>${hl}<text x="8" y="14" fill="#c8d0da" font-family="monospace" font-size="11">${esc(label)} (max ${max.toFixed(2)})</text></svg>`;
};
