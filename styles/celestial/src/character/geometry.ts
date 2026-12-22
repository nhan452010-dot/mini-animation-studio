import * as THREE from "three";

/** Sweep a circle (optionally elliptical) of varying radius along a curve. Caps the start. */
export const taperedTube = (
  curve: THREE.Curve<THREE.Vector3>,
  radius: (t: number) => number,
  tubular = 48,
  radial = 16,
  ellipse: [number, number] = [1, 1],
) => {
  const frames = curve.computeFrenetFrames(tubular, false);
  const pos: number[] = [];
  const nor: number[] = [];
  const uv: number[] = [];
  const idx: number[] = [];
  const p = new THREE.Vector3();
  const n = new THREE.Vector3();
  for (let i = 0; i <= tubular; i++) {
    const t = i / tubular;
    curve.getPointAt(t, p);
    const r = radius(t);
    const N = frames.normals[i];
    const B = frames.binormals[i];
    for (let j = 0; j <= radial; j++) {
      const a = (j / radial) * Math.PI * 2;
      const s = Math.sin(a);
      const c = -Math.cos(a);
      n.set(c * N.x * ellipse[0] + s * B.x * ellipse[1], c * N.y * ellipse[0] + s * B.y * ellipse[1], c * N.z * ellipse[0] + s * B.z * ellipse[1]);
      pos.push(p.x + r * n.x, p.y + r * n.y, p.z + r * n.z);
      n.normalize();
      nor.push(n.x, n.y, n.z);
      uv.push(j / radial, t);
    }
  }
  for (let i = 0; i < tubular; i++) {
    for (let j = 0; j < radial; j++) {
      const a = i * (radial + 1) + j;
      const b = (i + 1) * (radial + 1) + j;
      idx.push(a, b, a + 1, b, b + 1, a + 1);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
};

/** Tapered limb between two local points (along +Y), rounded ends. */
export const limbGeometry = (length: number, r0: number, r1: number, radial = 14, seg = 6) => {
  const pts: THREE.Vector2[] = [];
  const capSteps = 5;
  for (let i = 0; i <= capSteps; i++) {
    const a = (i / capSteps) * (Math.PI / 2);
    pts.push(new THREE.Vector2(Math.sin(a) * r0, -Math.cos(a) * r0 * 0.6 + 0));
  }
  for (let i = 1; i < seg; i++) {
    const t = i / seg;
    const r = THREE.MathUtils.lerp(r0, r1, t) * (1 + Math.sin(t * Math.PI) * 0.08);
    pts.push(new THREE.Vector2(r, t * length));
  }
  for (let i = 0; i <= capSteps; i++) {
    const a = (i / capSteps) * (Math.PI / 2);
    pts.push(new THREE.Vector2(Math.cos(a) * r1, length + Math.sin(a) * r1 * 0.6));
  }
  // lathe builds around Y; our limbs hang along -Y, so flip
  const g = new THREE.LatheGeometry(pts, radial);
  g.rotateX(Math.PI);
  return g;
};

/** The Seed Star emblem: a vesica (almond) frame with a four-point star inside. Faces +Z. */
export const seedStarShapes = (size: number) => {
  const outer = new THREE.Shape();
  const h = size * 0.5;
  const w = size * 0.32;
  outer.moveTo(0, h);
  outer.quadraticCurveTo(w * 1.35, 0, 0, -h);
  outer.quadraticCurveTo(-w * 1.35, 0, 0, h);
  const inner = new THREE.Path();
  const hi = h * 0.8;
  const wi = w * 0.78;
  inner.moveTo(0, hi);
  inner.quadraticCurveTo(-wi * 1.35, 0, 0, -hi);
  inner.quadraticCurveTo(wi * 1.35, 0, 0, hi);
  outer.holes.push(inner);
  const star = new THREE.Shape();
  const R = size * 0.27;
  const r = size * 0.06;
  for (let k = 0; k < 8; k++) {
    const a = (k / 8) * Math.PI * 2 + Math.PI / 2;
    const rad = k % 2 === 0 ? (k % 4 === 0 ? R : R * 0.62) : r;
    const x = Math.cos(a) * rad;
    const y = Math.sin(a) * rad;
    if (k === 0) star.moveTo(x, y);
    else star.lineTo(x, y);
  }
  star.closePath();
  return [outer, star];
};
