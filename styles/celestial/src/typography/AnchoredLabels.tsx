import React, { useMemo } from "react";
import * as THREE from "three";
import { FONT_SANS } from "./fonts";

/**
 * Editorial callouts anchored to 3D points: each world point is projected with a replica of the frame's
 * camera, then drawn as a ring marker + elbow leader + Vietnamese label (DOM text, so diacritics shape
 * correctly). `reveal` (0..1 per label) draws the leader on and fades the text in. Break long labels with
 * "\n": the box follows the anchor, so automatic wrapping could re-flow while the anchor moves.
 */
export type AnchoredLabel = { id: string; world: [number, number, number]; text: string; side: 1 | -1; rise?: number; /** Leader reach in px @1440 (default 150). */ reach?: number; reveal: number };

export type AnchoredLabelsProps = {
  labels: AnchoredLabel[];
  camera: { position: [number, number, number]; target: [number, number, number]; fov: number; up?: [number, number, number] };
  width: number;
  height: number;
  color?: string;
  textColor?: string;
  /** Optional translucent backing plate (CSS colour) for labels that sit over bright surfaces. */
  plate?: string;
};

export const projectToScreen = (
  world: [number, number, number],
  cam: AnchoredLabelsProps["camera"],
  width: number,
  height: number,
): { x: number; y: number; depth: number } => {
  const c = new THREE.PerspectiveCamera(cam.fov, width / height, 0.01, 1e5);
  c.position.set(...cam.position);
  if (cam.up) c.up.set(...cam.up);
  c.lookAt(new THREE.Vector3(...cam.target));
  c.updateMatrixWorld();
  c.updateProjectionMatrix();
  const v = new THREE.Vector3(...world).project(c);
  return { x: (v.x * 0.5 + 0.5) * width, y: (-v.y * 0.5 + 0.5) * height, depth: v.z };
};

export const AnchoredLabels: React.FC<AnchoredLabelsProps> = ({ labels, camera, width, height, color = "#F6E7C8", textColor = "#F6EBD6", plate }) => {
  const u = width / 1440;
  const pts = useMemo(() => labels.map((l) => projectToScreen(l.world, camera, width, height)), [labels, camera, width, height]);
  return (
    <>
      {labels.map((l, i) => {
        const p = pts[i];
        const o = l.reveal;
        if (o <= 0.001) return null;
        const len = (l.reach ?? 150) * u;
        const margin = 36 * u;
        // keep the text box on screen: flip the leader if there is not enough room on the requested side
        const room = (side: number) => (side > 0 ? width - margin - (p.x + len + 12 * u) : p.x - len - 12 * u - margin);
        const side = room(l.side) < 260 * u && room(-l.side) > room(l.side) ? -l.side : l.side;
        const boxW = Math.min(560 * u, Math.max(200 * u, room(side)));
        const x2 = p.x + side * len;
        const y2 = p.y - (l.rise ?? 70) * u;
        const leader = Math.max(400 * u, Math.hypot(len, y2 - p.y) * 1.2);
        return (
          <svg key={l.id} width={width} height={height} style={{ position: "absolute", inset: 0, opacity: Math.min(1, o * 1.4), overflow: "visible" }}>
            <circle cx={p.x} cy={p.y} r={10 * u} fill="none" stroke={color} strokeWidth={2.4 * u} />
            <circle cx={p.x} cy={p.y} r={3 * u} fill={color} />
            <polyline
              points={`${p.x + side * 10 * u},${p.y - 4 * u} ${x2 - side * 30 * u},${y2} ${x2},${y2}`}
              fill="none"
              stroke={color}
              strokeWidth={2.2 * u}
              strokeDasharray={`${leader}`}
              strokeDashoffset={`${leader * (1 - o)}`}
            />
            <foreignObject x={side > 0 ? x2 + 12 * u : x2 - boxW - 12 * u} y={y2 - 32 * u} width={boxW} height={140 * u}>
              <div style={{ textAlign: side > 0 ? "left" : "right", opacity: o, marginTop: plate ? -8 * u : 0 }}>
                <span
                  style={{
                    display: "inline-block",
                    fontFamily: FONT_SANS,
                    fontWeight: 500,
                    fontSize: 40 * u,
                    lineHeight: 1.25,
                    whiteSpace: "pre-line",
                    color: textColor,
                    textShadow: "0 0 12px rgba(10,14,40,0.9)",
                    background: plate,
                    padding: plate ? `${6 * u}px ${16 * u}px ${8 * u}px` : 0,
                    borderRadius: 14 * u,
                  }}
                >
                  {l.text}
                </span>
              </div>
            </foreignObject>
          </svg>
        );
      })}
    </>
  );
};
