/**
 * Generic camera demo composition: renders a neutral scene through a demo shot and
 * overlays a technical HUD (shot info, speed readout, top-view path plot, speed graph).
 */
import React, { useMemo } from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { ThreeCanvas } from '@remotion/three';
import { ShotCamera } from '../react/ShotCamera';
import { NeutralScene } from './NeutralScene';
import { demoShots, SUBJECT, trackedSubject, FLY_PATH } from './shots';
import { cameraPathSvg, sampleCameraPath, seriesSvg } from '../visualize';
import { validateCameraShot } from '../validation';
import { quatToYawPitchRoll } from '../../animation/math/quat';
import { RAD2DEG } from '../../animation/math/scalar';

/** One decimal without "-0.0": the sign would come and go and re-wrap the readout on every frame. */
const degrees = (radians: number) => {
  const v = Math.round(radians * RAD2DEG * 10) / 10;
  return (v === 0 ? 0 : v).toFixed(1);
};

export interface CameraDemoProps {
  shotId: string;
  /** Show the technical overlay (default true). */
  hud?: boolean;
}

export const CameraDemo: React.FC<CameraDemoProps> = ({ shotId, hud = true }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const demo = demoShots.find((d) => d.id === shotId);
  if (!demo) throw new Error(`Unknown camera demo "${shotId}"`);
  const { shot } = demo;
  const samples = useMemo(() => sampleCameraPath(shot, fps, 1), [shot, fps]);
  const report = useMemo(() => validateCameraShot(shot, fps), [shot, fps]);
  const state = samples.states[Math.min(frame, samples.states.length - 1)];
  const ypr = quatToYawPitchRoll(state.quaternion);
  const u = width / 1440; // HUD scale relative to the default 1440 px width
  const markers = [{ position: SUBJECT, label: 'subject' }, ...(shotId === 'FlyThrough' ? FLY_PATH.map((p, i) => ({ position: p, label: String(i) })) : [])];
  const plot = useMemo(
    () => (f: number) =>
      cameraPathSvg(samples, { plane: 'top', width: 520, height: 520, markers, highlight: f, cuts: (shot as { cuts?: number[] }).cuts, title: demo.title }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [samples],
  );
  const graph = seriesSvg(report.series.speed, { width: 520, height: 140, label: 'speed u/s', highlight: frame });
  const mono: React.CSSProperties = { fontFamily: 'DejaVu Sans Mono, Menlo, Consolas, monospace', color: '#e8ebef' };

  return (
    <AbsoluteFill style={{ backgroundColor: '#20242a' }}>
      <ThreeCanvas width={width} height={height}>
        <ShotCamera shot={shot} />
        <NeutralScene
          movingSubject={shotId === 'Tracking' ? trackedSubject(frame / fps) : undefined}
          showWall={shotId === 'Reveal'}
          macroTarget={shotId === 'Macro'}
        />
      </ThreeCanvas>
      {hud ? (
        <>
          <div style={{ ...mono, position: 'absolute', left: 48 * u, top: 64 * u, fontSize: 44 * u, lineHeight: 1.35, textShadow: '0 2px 6px #000' }}>
            <div style={{ fontSize: 60 * u, fontWeight: 700 }}>{demo.title}</div>
            <div style={{ opacity: 0.8, maxWidth: 1300 * u }}>{demo.description}</div>
            <div style={{ marginTop: 18 * u, opacity: 0.95 }}>
              frame {String(frame).padStart(3, '0')}/{shot.durationInFrames - 1} · {(frame / fps).toFixed(2)} s · {fps} fps
            </div>
            <div>
              pos [{state.position.map((v) => v.toFixed(2)).join(', ')}] · fov {state.fov.toFixed(1)}° · focus {state.focusDistance.toFixed(2)}
            </div>
            <div>
              yaw {degrees(ypr.yaw)}° · pitch {degrees(ypr.pitch)}° · roll {degrees(ypr.roll)}° · speed {report.series.speed[Math.min(frame, report.series.speed.length - 1)].toFixed(2)} u/s
            </div>
            <div style={{ color: report.ok ? '#9be59b' : '#ff8a8a' }}>
              motion validation: {report.ok ? 'PASS' : `FAIL (${report.issues.length})`}
            </div>
          </div>
          <div
            style={{ position: 'absolute', right: 48 * u, bottom: 64 * u, width: 520 * u, opacity: 0.92 }}
          >
            <img src={`data:image/svg+xml;utf8,${encodeURIComponent(plot(frame))}`} style={{ width: '100%', display: 'block' }} />
            <img src={`data:image/svg+xml;utf8,${encodeURIComponent(graph)}`} style={{ width: '100%', display: 'block', marginTop: 8 * u }} />
          </div>
        </>
      ) : null}
    </AbsoluteFill>
  );
};
