import * as THREE from "three";
import { Pose } from "./poses";

/**
 * LUMI's petal mantle: one continuous cloth surface with a scalloped (petal-lobed) hem, worn over the
 * shoulders and back. It replaces the earlier ring of separate petals, which opened into thin, gapped
 * blades in flight poses and read as insect wings. Because the mantle is a single membrane, spreading it
 * widens one broad, curved sail; the lobes and a second, offset inner layer keep the petal identity.
 *
 * All coordinates are spine-local (waist at y = 0, +z forward). Column u ∈ [0, 1] runs around the back
 * from the left-front shoulder to the right-front shoulder; v ∈ [0, 1] runs from the collar to the hem.
 */
export type MantleLayer = {
  /** Number of petal lobes across the arc. */
  lobes: number;
  /** Half of the arc covered, in radians, measured from the centre back. */
  halfArc: number;
  /** Lobe peaks sit at the lobe centres (outer) or between them (inner, offset by half a lobe). */
  offset: boolean;
  /** Length multiplier and scallop depth (0 = straight hem). */
  length: number;
  scallop: number;
  /** Outward angle offset (negative tucks the layer under the outer one) and collar radius scale. */
  tiltOffset: number;
  radius: number;
  /** Colour multiplier applied to the gradient (inner layer is darker, for depth). */
  shade: number;
};

export const MANTLE_OUTER: MantleLayer = { lobes: 5, halfArc: 1.85, offset: false, length: 1, scallop: 0.17, tiltOffset: 0, radius: 1, shade: 1 };
export const MANTLE_INNER: MantleLayer = { lobes: 5, halfArc: 1.74, offset: true, length: 1.04, scallop: 0.4, tiltOffset: -0.07, radius: 0.97, shade: 0.74 };

const COLLAR_Y = 0.13;
const COLLAR_RX = 0.118;
const COLLAR_RZ = 0.1;
const BEND = 0.05;
const PLEAT = 0.014;
const SEG_PER_LOBE = 14;
const V_SEG = 16;

const angleOf = (layer: MantleLayer, u: number) => Math.PI + (u * 2 - 1) * layer.halfArc;
const backnessOf = (a: number) => Math.cos(a - Math.PI) * 0.5 + 0.5;

/** Lobe profile in [0, 1]: 1 at a lobe centre, 0 at the notch between two lobes. */
const lobeOf = (layer: MantleLayer, u: number) => {
  const phase = Math.PI * layer.lobes * u;
  return Math.abs(layer.offset ? Math.cos(phase) : Math.sin(phase));
};

/** Column length: longer down the back, scalloped hem, inner layer tapered at the front edges. */
const lengthOf = (layer: MantleLayer, u: number) => {
  const a = angleOf(layer, u);
  const base = (0.22 + 0.2 * backnessOf(a)) * layer.length;
  let len = base * (1 - layer.scallop * (1 - Math.pow(lobeOf(layer, u), 0.6)));
  if (layer.offset) {
    const edge = THREE.MathUtils.smoothstep(Math.min(u, 1 - u), 0, 0.6 / layer.lobes);
    len *= 0.62 + 0.38 * edge;
  }
  return len;
};

/** Outward angle of a column from vertical, for the pose (same response curve as the old petals). */
export const mantleTilt = (layer: MantleLayer, u: number, pose: Pose, time: number, wind: number) => {
  const a = angleOf(layer, u);
  const side = Math.abs(Math.sin(a));
  const flutter = Math.sin(time * 4.1 + u * 7.0) * 0.05 * (0.3 + wind) + Math.sin(time * 1.7 + u * 3.2) * 0.03 * wind;
  return 0.16 + layer.tiltOffset + pose.petalSpread * (0.18 + 1.2 * side) + pose.petalLift * (0.25 + 0.35 * backnessOf(a)) + flutter;
};

export const createMantleGeometry = (layer: MantleLayer, baseColor: string, tipColor: string) => {
  const uSeg = layer.lobes * SEG_PER_LOBE;
  const count = (uSeg + 1) * (V_SEG + 1);
  const pos = new Float32Array(count * 3);
  const uv = new Float32Array(count * 2);
  const col = new Float32Array(count * 3);
  const c0 = new THREE.Color(baseColor);
  const c1 = new THREE.Color(tipColor);
  const c = new THREE.Color();
  for (let j = 0; j <= V_SEG; j++) {
    const v = j / V_SEG;
    for (let i = 0; i <= uSeg; i++) {
      const u = i / uSeg;
      const k = j * (uSeg + 1) + i;
      uv.set([u, v], k * 2);
      c.copy(c0).lerp(c1, THREE.MathUtils.smoothstep(v, 0.15, 1.0));
      // each lobe is slightly lighter at its centre, so the petals read individually
      c.multiplyScalar(layer.shade * (0.9 + 0.1 * lobeOf(layer, u)));
      col.set([c.r, c.g, c.b], k * 3);
    }
  }
  const idx: number[] = [];
  for (let j = 0; j < V_SEG; j++) {
    for (let i = 0; i < uSeg; i++) {
      const a = j * (uSeg + 1) + i;
      const b = a + uSeg + 1;
      idx.push(a, b, a + 1, b, b + 1, a + 1);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  g.setAttribute("color", new THREE.BufferAttribute(col, 3));
  g.setIndex(idx);
  return g;
};

/** Point on the mantle surface (spine-local) for column u at distance s along it, offset along the normal. */
const surfacePoint = (layer: MantleLayer, u: number, v: number, tilt: number, spread: number, normalOffset: number, out: THREE.Vector3) => {
  const a = angleOf(layer, u);
  // spreading fans the columns out toward the sides; the soft limit keeps the front columns from swinging
  // forward past the shoulders (they gather at the side instead of wrapping around the arms)
  const m = Math.abs(a - Math.PI) * (1 + spread * 0.35);
  const limit = 1.62 + (1 - spread) * 3;
  const fanned = Math.PI + Math.sign(a - Math.PI) * limit * Math.tanh(m / limit);
  const rx = Math.sin(fanned);
  const rz = Math.cos(fanned);
  const s = v * lengthOf(layer, u);
  const st = Math.sin(tilt);
  const ct = Math.cos(tilt);
  // D = down along the column, N = outward normal of the column plane
  const n = BEND * v * v + normalOffset;
  out.set(
    Math.sin(a) * COLLAR_RX * layer.radius + rx * (st * s + ct * n),
    COLLAR_Y - ct * s + st * n,
    Math.cos(a) * COLLAR_RZ * layer.radius - 0.008 + rz * (st * s + ct * n),
  );
  return out;
};

/** Writes the posed mantle into `geo` (created by createMantleGeometry for the same layer). */
export const deformMantle = (geo: THREE.BufferGeometry, layer: MantleLayer, pose: Pose, time: number, wind: number) => {
  const pos = geo.attributes.position as THREE.BufferAttribute;
  const uSeg = layer.lobes * SEG_PER_LOBE;
  const p = new THREE.Vector3();
  const tilts = new Float32Array(uSeg + 1);
  for (let i = 0; i <= uSeg; i++) tilts[i] = mantleTilt(layer, i / uSeg, pose, time, wind);
  for (let j = 0; j <= V_SEG; j++) {
    const v = j / V_SEG;
    for (let i = 0; i <= uSeg; i++) {
      const u = i / uSeg;
      const lobe = lobeOf(layer, u);
      // pleats: lobe centres bulge outward, notches fold in; a soft wave travels along the hem in wind
      const pleat = PLEAT * (lobe * lobe - 0.35) * Math.pow(v, 1.2);
      const wave = Math.sin(time * 3.0 + u * 12.0) * 0.008 * wind * v * v;
      // the outer layer tilts a little more toward the hem, so it stays over the inner one
      const tilt = tilts[i] + v * 0.05 * (layer.offset ? 0 : 1);
      surfacePoint(layer, u, v, tilt, pose.petalSpread, pleat + wave, p);
      pos.setXYZ(j * (uSeg + 1) + i, p.x, p.y, p.z);
    }
  }
  pos.needsUpdate = true;
  geo.computeVertexNormals();
  geo.computeBoundingSphere();
};

/**
 * Frame for an ornament on the centre back of the mantle: position and rotation (Euler XYZ order applied as
 * rotation-y then rotation-x, as in `<group rotation={[0, y, 0]}><group rotation={[x, 0, 0]}>`).
 */
export const mantleCentreFrame = (layer: MantleLayer, v: number, pose: Pose, time: number, wind: number) => {
  const tilt = mantleTilt(layer, 0.5, pose, time, wind) + v * 0.05;
  const attach: [number, number, number] = [0, COLLAR_Y, -COLLAR_RZ * layer.radius - 0.008];
  const s = v * lengthOf(layer, 0.5);
  const normal = BEND * v * v + PLEAT * 0.65 * Math.pow(v, 1.2) + 0.012;
  return { attach, tilt, along: s, normal };
};
