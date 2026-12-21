/**
 * Neutral technical demonstrations of core/animation. Pure SVG (no WebGL), so they
 * render fast and make the math visible: curves, springs, staggering, fields,
 * particles and morphing. Not artistic presets of any Style Pack.
 */
import React, { useMemo } from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { Easing, easingNames, getEasing } from '../easing';
import { progress } from '../time';
import { spring, springFromDuration } from '../spring';
import { anticipate, followThrough, dragChain, inertia } from '../principles';
import { staggerDelay, staggeredProgress } from '../stagger';
import { createTimeline } from '../timeline';
import { createWindField } from '../wind';
import { createParticleSystem } from '../particles';
import { createMorph, regularPolygon, toSvgPath } from '../shape';
import { createCatmullRomPath } from '../path';
import { mixColor, toCss } from '../color';
import { wave, wiggle } from '../oscillate';
import type { Vec2 } from '../math/vec';

const W = 1440, H = 2560;
const C = { bg: '#16191d', panel: '#1e2228', grid: '#2c323a', text: '#e8ebef', dim: '#8a939f', a: '#4f8cff', b: '#ff7a45', w: '#f2f2f2' };
const font = 'DejaVu Sans Mono, Menlo, Consolas, monospace';

const Frame: React.FC<{ title: string; subtitle: string; children: React.ReactNode }> = ({ title, subtitle, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return (
    <AbsoluteFill style={{ backgroundColor: C.bg }}>
      <svg width="100%" height="100%" viewBox={`0 0 ${W} ${H}`}>
        <text x={60} y={120} fill={C.text} fontFamily={font} fontSize={64} fontWeight={700}>{title}</text>
        <text x={60} y={185} fill={C.dim} fontFamily={font} fontSize={34}>{subtitle}</text>
        <text x={60} y={H - 60} fill={C.dim} fontFamily={font} fontSize={30}>
          frame {String(frame).padStart(3, '0')} · {(frame / fps).toFixed(2)} s · deterministic (frame + seed only)
        </text>
        {children}
      </svg>
    </AbsoluteFill>
  );
};

const Label: React.FC<{ x: number; y: number; children: React.ReactNode; size?: number; color?: string }> = ({ x, y, children, size = 26, color = C.dim }) => (
  <text x={x} y={y} fill={color} fontFamily={font} fontSize={size}>{children}</text>
);

// ---------------------------------------------------------------------------

export const EasingDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const t = progress(frame, 15, 90);
  const cols = 3, cw = 420, ch = 186, x0 = 60, y0 = 230;
  return (
    <Frame title="Easing library" subtitle="31 curves · dot = value at t · bar = output">
      {easingNames.map((name, i) => {
        const e = getEasing(name);
        const cx = x0 + (i % cols) * (cw + 30), cy = y0 + Math.floor(i / cols) * (ch + 10);
        const pw = cw - 40, ph = 96, px = cx + 20, py = cy + 52;
        // Plot area allows overshoot: y range [-0.4, 1.4].
        const Y = (v: number) => py + ph - ((v + 0.4) / 1.8) * ph;
        const d = Array.from({ length: 61 }, (_, k) => `${k ? 'L' : 'M'}${(px + (k / 60) * pw).toFixed(1)} ${Y(e(k / 60)).toFixed(1)}`).join(' ');
        const v = e(t);
        return (
          <g key={name}>
            <rect x={cx} y={cy} width={cw} height={ch} rx={14} fill={C.panel} />
            <Label x={cx + 20} y={cy + 38} color={C.text}>{name}</Label>
            <line x1={px} y1={Y(0)} x2={px + pw} y2={Y(0)} stroke={C.grid} />
            <line x1={px} y1={Y(1)} x2={px + pw} y2={Y(1)} stroke={C.grid} />
            <path d={d} stroke={C.a} strokeWidth={3} fill="none" />
            <circle cx={px + t * pw} cy={Y(v)} r={8} fill={C.b} />
            <rect x={px} y={cy + ch - 22} width={Math.max(0, Math.min(pw, v * pw))} height={10} fill={C.w} opacity={0.8} />
          </g>
        );
      })}
    </Frame>
  );
};

// ---------------------------------------------------------------------------

export const SpringsDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const bounces = [-0.5, 0, 0.3, 0.6];
  const startX = 200, endX = 1240;
  const head = (f: number): Vec2 => [720 + 420 * wave(f / fps, { frequency: 0.35 }), 1720 + 120 * wave(f / fps, { frequency: 0.7, phase: 0.25 })];
  const chain = dragChain(frame, 12, 2, head);
  const flick = inertia(Math.max(0, (frame - 20) / fps), 1400, 2.2);
  const stopFrame = 75;
  const antic = anticipate(progress(frame, 10, 65), { amount: 0.15, overshoot: 0.08 });
  return (
    <Frame title="Springs & principles" subtitle="springs · anticipation · follow-through · overlap · inertia">
      <Label x={60} y={300} color={C.text} size={34}>springFromDuration(0.8 s, bounce)</Label>
      {bounces.map((b, i) => {
        const v = spring({ frame, fps, delay: 10, config: springFromDuration(0.8, b) });
        const y = 380 + i * 130;
        return (
          <g key={b}>
            <line x1={startX} y1={y} x2={endX} y2={y} stroke={C.grid} strokeWidth={4} />
            <line x1={endX} y1={y - 40} x2={endX} y2={y + 40} stroke={C.dim} strokeDasharray="6 6" />
            <circle cx={startX + (endX - startX) * v} cy={y} r={34} fill={i === 0 ? C.dim : C.a} />
            <Label x={60} y={y + 10}>{`b=${b}`}</Label>
          </g>
        );
      })}
      <Label x={60} y={980} color={C.text} size={34}>anticipate (wind-up 15%, overshoot 8%)</Label>
      <line x1={startX} y1={1080} x2={endX} y2={1080} stroke={C.grid} strokeWidth={4} />
      <rect x={startX + (endX - startX) * antic - 40} y={1040} width={80} height={80} rx={10} fill={C.b} />
      <Label x={60} y={1230} color={C.text} size={34}>follow-through after stop @ frame {stopFrame}</Label>
      {(() => {
        const travel = progress(frame, 15, stopFrame - 15, { easing: Easing.cubic.in });
        const x = startX + (endX - 200 - startX) * travel;
        const wobble = followThrough(frame, fps, stopFrame, { amplitude: 30, frequency: 2, decay: 3 });
        return (
          <g>
            <rect x={x} y={1300} width={120} height={120} fill={C.w} />
            <rect x={x + 120} y={1300} width={14} height={160} fill={C.dim} transform={`rotate(${wobble} ${x + 127} 1300)`} />
          </g>
        );
      })()}
      <Label x={60} y={1540} color={C.text} size={34}>overlapping action: 12 links, 2-frame lag each</Label>
      <polyline points={chain.map((p) => p.join(',')).join(' ')} fill="none" stroke={C.a} strokeWidth={6} />
      {chain.map((p, i) => (
        <circle key={i} cx={p[0]} cy={p[1]} r={26 - i * 1.6} fill={i === 0 ? C.b : C.a} opacity={1 - i * 0.05} />
      ))}
      <Label x={60} y={2020} color={C.text} size={34}>inertia: flick at 1400 px/s, friction 2.2</Label>
      <line x1={120} y1={2140} x2={1320} y2={2140} stroke={C.grid} strokeWidth={4} />
      <circle cx={120 + flick} cy={2140} r={36} fill={C.w} />
      <Label x={60} y={2260}>{`x = ${flick.toFixed(1)} px (limit ${(1400 / 2.2).toFixed(1)})`}</Label>
    </Frame>
  );
};

// ---------------------------------------------------------------------------

export const StaggerDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const cols = 8, rows = 8, size = 104, gap = 20, gx = (W - cols * size - (cols - 1) * gap) / 2, gy = 270;
  const tl = useMemo(
    () => createTimeline().add('grid', 60, 10).add('row', 40, '-=20').add('random', 40, '<+=10').add('hold', 20).build(),
    [],
  );
  return (
    <Frame title="Stagger & timeline" subtitle="grid stagger from center · row from edges · seeded random order">
      {Array.from({ length: cols * rows }, (_, i) => {
        const p = staggeredProgress(frame, i, cols * rows, tl.get('grid').start, 24, { each: 4, grid: [cols, rows], from: 'center', itemEasing: Easing.back.out });
        const x = gx + (i % cols) * (size + gap), y = gy + Math.floor(i / cols) * (size + gap);
        const s = size * p;
        const tint = staggerDelay(i, cols * rows, { each: 1, grid: [cols, rows], from: 'center' }) / 5;
        return <rect key={i} x={x + (size - s) / 2} y={y + (size - s) / 2} width={s} height={s} rx={12} fill={toCss(mixColor('#4f8cff', '#f2f2f2', tint))} />;
      })}
      <Label x={60} y={1340} color={C.text} size={34}>from: 'edges'</Label>
      {Array.from({ length: 12 }, (_, i) => {
        const p = staggeredProgress(frame, i, 12, tl.get('row').start, 20, { each: 4, from: 'edges', itemEasing: Easing.cubic.out });
        return <rect key={i} x={90 + i * 108} y={1520 - 100 * p} width={80} height={100 * p} fill={C.b} />;
      })}
      <Label x={60} y={1640} color={C.text} size={34}>from: 'random' (seed 7)</Label>
      {Array.from({ length: 12 }, (_, i) => {
        const p = staggeredProgress(frame, i, 12, tl.get('random').start, 16, { each: 2, from: 'random', seed: 7, itemEasing: Easing.quad.out });
        return <circle key={i} cx={130 + i * 108} cy={1740} r={40 * p} fill={C.w} />;
      })}
      <Label x={60} y={1900} color={C.text} size={34}>timeline segments (playhead = current frame)</Label>
      {tl.segments.map((s, i) => {
        const X = (f: number) => 200 + (f / (tl.duration + 10)) * 1160;
        const y = 1950 + i * 80;
        return (
          <g key={s.name}>
            <Label x={60} y={y + 42}>{s.name}</Label>
            <rect x={X(s.start)} y={y} width={X(s.end) - X(s.start)} height={56} rx={8} fill={C.panel} stroke={C.dim} />
            <rect x={X(s.start)} y={y} width={(X(s.end) - X(s.start)) * tl.progress(s.name, frame)} height={56} rx={8} fill={C.a} opacity={0.7} />
          </g>
        );
      })}
      <line x1={200 + (frame / (tl.duration + 10)) * 1160} y1={1930} x2={200 + (frame / (tl.duration + 10)) * 1160} y2={2290} stroke={C.b} strokeWidth={4} />
    </Frame>
  );
};

// ---------------------------------------------------------------------------

export const FieldsDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const wind = useMemo(() => createWindField({ seed: 11, direction: [1, 0, -0.2], strength: 1, turbulence: 0.3, turbulenceScale: 0.35 }), []);
  const particles = useMemo(
    () => createParticleSystem({ seed: 5, count: 260, lifetime: [2.5, 4.5], emitter: { type: 'disc', radius: 1.2 }, direction: [0, 1, 0], spread: 0.5, speed: [1.5, 3], gravity: [0.9, 0.2, 0], drag: 0.5, turbulence: 1.2, turbulenceScale: 0.5, size: [6, 14], prewarm: true }),
    [],
  );
  // Wind field panel: world [0..14] x [0..10] mapped into the upper panel (x -> x, z -> y).
  const px = 60, py = 260, pw = 1320, ph = 940, sx = pw / 14, sy = ph / 10;
  // Particle panel: world x in [-5, 9], y in [-1, 12] mapped into the lower panel (y up).
  const qx = 60, qy = 1300, qw = 1320, qh = 1100;
  const toQ = (x: number, y: number): Vec2 => [qx + ((x + 3) / 13) * qw, qy + qh - ((y + 1.5) / 10) * qh];
  return (
    <Frame title="Fields & particles" subtitle="wind (gusts + curl turbulence) · closed-form particles with trails">
      <defs>
        <clipPath id="windPanel"><rect x={px} y={py} width={pw} height={ph} rx={16} /></clipPath>
        <clipPath id="particlePanel"><rect x={qx} y={qy} width={qw} height={qh} rx={16} /></clipPath>
      </defs>
      <rect x={px} y={py} width={pw} height={ph} rx={16} fill={C.panel} />
      <g clipPath="url(#windPanel)">
      {Array.from({ length: 15 * 11 }, (_, i) => {
        const gxw = i % 15, gzw = Math.floor(i / 15);
        const v = wind.sample([gxw, 0, gzw], t);
        const g = wind.gust([gxw, 0, gzw], t);
        const x = px + gxw * sx * 0.93 + 40, y = py + gzw * sy * 0.88 + 50;
        const len = 22;
        return (
          <line key={i} x1={x} y1={y} x2={x + v[0] * len} y2={y + v[2] * len} stroke={toCss(mixColor('#4f8cff', '#ff7a45', g))} strokeWidth={5} strokeLinecap="round" />
        );
      })}
      </g>
      <Label x={px + 20} y={py + ph - 20}>arrows: wind velocity (XZ plane) · color: gust envelope</Label>
      <rect x={qx} y={qy} width={qw} height={qh} rx={16} fill={C.panel} />
      <g clipPath="url(#particlePanel)">
      {particles.at(t).map((p) => {
        if (!p.alive) return null;
        // Trail: the same particle evaluated at earlier times (pure function of time).
        const trail = Array.from({ length: 6 }, (_, k) => particles.particle(p.index, t - k * 0.05))
          .filter((q) => q.alive && q.cycle === p.cycle)
          .map((q) => toQ(q.position[0], q.position[1]));
        const [x, y] = toQ(p.position[0], p.position[1]);
        const fade = Math.sin(Math.PI * p.life);
        return (
          <g key={p.index} opacity={fade}>
            {trail.length > 1 ? <polyline points={trail.map((q) => q.join(',')).join(' ')} stroke={C.a} strokeWidth={2} fill="none" opacity={0.6} /> : null}
            <circle cx={x} cy={y} r={p.size * (1 - 0.5 * p.life)} fill={toCss(mixColor('#f2f2f2', '#ff7a45', p.random))} />
          </g>
        );
      })}
      </g>
      <Label x={qx + 20} y={qy + qh - 20}>260 slots · gravity + linear drag (exact) · curl turbulence · prewarmed</Label>
    </Frame>
  );
};

// ---------------------------------------------------------------------------

export const MorphDemo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const shapes = useMemo(() => {
    const star = regularPolygon(5, 300, [0, 0], -Math.PI / 2, 130);
    const circle = regularPolygon(96, 260);
    const square = regularPolygon(4, 300, [0, 0], Math.PI / 4);
    const tri = regularPolygon(3, 300, [0, 0], -Math.PI / 2);
    return [createMorph(star, circle, 128), createMorph(circle, square, 128), createMorph(square, tri, 128), createMorph(tri, star, 128)];
  }, []);
  const seg = 36;
  const i = Math.min(3, Math.floor(frame / seg));
  const p = Easing.cubic.inOut(progress(frame % seg, 6, seg - 12));
  const shape = shapes[i](frame >= seg * 4 ? 1 : p);
  const path = useMemo(() => createCatmullRomPath([[160, 1600, 0], [500, 1450, 0], [900, 1750, 0], [1280, 1500, 0], [1100, 2150, 0], [500, 2250, 0], [260, 1950, 0]], { closed: true }), []);
  const u = (frame / (fps * 5)) % 1;
  const pos = path.pointAt(u), tan = path.tangentAt(u);
  const pathD = path.sample(160).map((q, k) => `${k ? 'L' : 'M'}${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join(' ') + ' Z';
  const fill = toCss(mixColor('#4f8cff', '#ff7a45', (i + p) / 4));
  const jiggle = wiggle(frame / fps, { amplitude: 6, frequency: 1.5, seed: 2 });
  return (
    <Frame title="Morphing & paths" subtitle="resample + align + interpolate · arc-length path following">
      <g transform={`translate(720 ${820 + jiggle})`}>
        <path d={toSvgPath(shape)} fill={fill} stroke={C.w} strokeWidth={4} />
        {shape.filter((_, k) => k % 8 === 0).map((q, k) => <circle key={k} cx={q[0]} cy={q[1]} r={6} fill={C.w} />)}
      </g>
      <Label x={60} y={1290}>128 points, start index aligned to minimise travel · color mixed in linear light</Label>
      <path d={pathD} stroke={C.grid} strokeWidth={6} fill="none" />
      {path.sample(40).map((q, k) => <circle key={k} cx={q[0]} cy={q[1]} r={4} fill={C.dim} />)}
      <line x1={pos[0]} y1={pos[1]} x2={pos[0] + tan[0] * 90} y2={pos[1] + tan[1] * 90} stroke={C.b} strokeWidth={6} />
      <circle cx={pos[0]} cy={pos[1]} r={24} fill={C.w} />
      <Label x={60} y={2400}>closed centripetal Catmull-Rom · evenly spaced dots = constant speed</Label>
    </Frame>
  );
};
