import { MeshBasicMaterial, MeshStandardMaterial, PerspectiveCamera, type WebGLRenderer } from 'three';
import { describe, expect, it } from 'vitest';
import { cloudNoiseData } from './cloud-noise';
import { createCloth } from './cloth';
import { TECHNIQUES } from './demo/techniques';
import { addNoiseSurface, addTranslucency, addWater, addWind, MAX_WAVES, waterHeight, waterPoint, type WaterWave } from './materials';
import { CloudLayerEffect, FilmGrainEffect, HeightFogEffect, InkOutlineEffect, LensBlurEffect, lensBlurRadius, LightShaftsEffect } from './post';
import { compositions } from './demo';

const noRenderer = {} as WebGLRenderer;
const camera = () => {
  const c = new PerspectiveCamera(40, 9 / 16, 0.1, 500);
  c.position.set(0, 2, 10);
  c.updateMatrixWorld(true);
  c.focus = 10;
  return c;
};

describe('lens blur', () => {
  it('matches the thin-lens formula: a 50 mm f/2 focused at 2 m', () => {
    // 50 mm on a 24 mm high sensor; the circle at infinity is f² / (N (s - f)).
    const fov = 2 * Math.atan(24 / 100) * (180 / Math.PI);
    expect(lensBlurRadius(fov, 2, 2) * 2 * 24).toBeCloseTo(2500 / (2 * 1950), 4);
  });

  it('follows the focus of the camera unless it is given one', () => {
    const effect = new LensBlurEffect();
    effect.mainCamera = camera();
    effect.setParams({});
    effect.update(noRenderer);
    expect(effect.uniforms.get('blurFocus')!.value).toBe(10);
    effect.setParams({ focusDistance: 4 });
    effect.update(noRenderer);
    expect(effect.uniforms.get('blurFocus')!.value).toBe(4);
  });
});

describe('camera effects', () => {
  it('read the camera again on every update', () => {
    const effect = new HeightFogEffect();
    const c = camera();
    effect.mainCamera = c;
    effect.update(noRenderer);
    expect(effect.uniforms.get('fxCameraPosition')!.value.toArray()).toEqual([0, 2, 10]);
    c.position.set(3, 2, 1);
    c.near = 0.5;
    c.updateMatrixWorld(true);
    effect.update(noRenderer);
    expect(effect.uniforms.get('fxCameraPosition')!.value.toArray()).toEqual([3, 2, 1]);
    expect(effect.uniforms.get('fxNearFar')!.value.toArray()).toEqual([0.5, 500]);
  });

  it('switch light shafts off when the sun is behind the camera', () => {
    const effect = new LightShaftsEffect();
    effect.mainCamera = camera();
    effect.setParams({ sunDirection: [0, 0, 1] });
    effect.update(noRenderer);
    expect(effect.uniforms.get('shaftStrength')!.value).toBe(0);
    effect.setParams({ sunDirection: [0, 0, -1] });
    effect.update(noRenderer);
    expect(effect.uniforms.get('shaftStrength')!.value).toBe(1);
    expect(effect.uniforms.get('shaftSun')!.value.x).toBeCloseTo(0.5, 6);
    expect(effect.uniforms.get('shaftSun')!.value.y).toBeCloseTo(0.5, 6);
  });

  it('rebuild the shader only when a number of steps changes', () => {
    const effect = new CloudLayerEffect();
    let rebuilds = 0;
    effect.addEventListener('change', () => rebuilds++);
    const noise = null as never;
    effect.setParams({ noise, time: 0 });
    effect.setParams({ noise, time: 1, coverage: 0.9 });
    expect(rebuilds).toBe(0);
    effect.setParams({ noise, time: 1, steps: 64 });
    expect(rebuilds).toBe(1);
  });

  it('draw silhouettes only when the crease angle is 0', () => {
    const effect = new InkOutlineEffect();
    effect.setParams({ creaseAngle: 0 });
    expect(effect.defines.has('INK_CREASES')).toBe(false);
    effect.setParams({});
    expect(effect.defines.has('INK_CREASES')).toBe(true);
  });
});

describe('film grain', () => {
  it('depends on the frame number and has no clock', () => {
    const effect = new FilmGrainEffect();
    effect.setParams({ frame: 12 });
    expect(effect.uniforms.get('grainFrame')!.value).toBe(12);
    expect(effect.getFragmentShader()).not.toMatch(/\btime\b/);
  });
});

describe('cloud noise', () => {
  it('is the same for the same seed and uses the whole range', () => {
    const a = cloudNoiseData(16, 'x');
    expect(cloudNoiseData(16, 'x')).toEqual(a);
    expect(cloudNoiseData(16, 'y')).not.toEqual(a);
    for (const channel of [0, 1]) {
      const values = a.filter((_, i) => i % 2 === channel);
      expect(Math.min(...values)).toBe(0);
      expect(Math.max(...values)).toBe(255);
    }
  });

  it('tiles: the step over the border is no larger than the steps inside', () => {
    const size = 32;
    const data = cloudNoiseData(size, 'tile');
    const step = (x: number) => {
      let sum = 0;
      for (let z = 0; z < size; z++) for (let y = 0; y < size; y++) sum += Math.abs(data[2 * (x + size * (y + size * z))] - data[2 * (((x + 1) % size) + size * (y + size * z))]);
      return sum / size ** 2;
    };
    const inside = Array.from({ length: size - 1 }, (_, x) => step(x));
    expect(step(size - 1)).toBeLessThan(Math.max(...inside) * 1.1);
  });

  it('refuses a size its cells do not fit into', () => {
    expect(() => cloudNoiseData(40)).toThrow(/divisible by 16/);
  });
});

describe('water', () => {
  const waves: WaterWave[] = [
    { direction: [1, 0], length: 6, height: 0.3, steepness: 0.8 },
    { direction: [0.3, 1], length: 2.5, height: 0.1, steepness: 0.8 },
  ];

  it('gives the height of the surface straight above a point', () => {
    for (const [x, z, t] of [[0, 0, 0], [1.3, -2, 0.7], [-4, 5, 12.25]]) {
      const y = waterHeight(waves, x, z, t);
      // Find the resting point that is pushed to (x, z) with a fine search and compare.
      let best = [Infinity, 0];
      for (let i = -60; i <= 60; i++)
        for (let j = -60; j <= 60; j++) {
          const [px, py, pz] = waterPoint(waves, x + i / 60, z + j / 60, t);
          const off = Math.hypot(px - x, pz - z);
          if (off < best[0]) best = [off, py];
        }
      expect(y).toBeCloseTo(best[1], 1);
    }
  });

  it('never folds over, however steep the waves are', () => {
    const steep = waves.map((w) => ({ ...w, steepness: 1 }));
    for (let t = 0; t < 5; t += 0.31)
      for (let x = -6; x < 6; x += 0.05) expect(waterPoint(steep, x + 0.05, 0, t)[0]).toBeGreaterThanOrEqual(waterPoint(steep, x, 0, t)[0] - 1e-9);
  });

  it('refuses more waves than the shader has room for', () => {
    const water = addWater(new MeshStandardMaterial());
    expect(() => water.setParams({ time: 0, waves: Array(MAX_WAVES + 1).fill(waves[0]) })).toThrow(/at most/);
  });
});

describe('material patches', () => {
  const compile = (material: MeshStandardMaterial) => {
    const shader = {
      uniforms: {},
      vertexShader: '#include <common>\nvoid main() {\n#include <beginnormal_vertex>\n#include <begin_vertex>\n}',
      fragmentShader: '#include <common>\nvoid main() {\n#include <color_fragment>\n#include <normal_fragment_maps>\n#include <lights_fragment_end>\n}',
    };
    material.onBeforeCompile(shader as never, noRenderer);
    return shader;
  };

  it('combine on one material and declare shared helpers once', () => {
    const material = new MeshStandardMaterial();
    addWind(material, 1);
    addTranslucency(material);
    addNoiseSurface(material);
    const shader = compile(material);
    expect(Object.keys(shader.uniforms)).toEqual(expect.arrayContaining(['windTime', 'throughColor', 'patternColor']));
    expect(shader.fragmentShader.match(/float fxNoise\(/g)).toHaveLength(1);
    expect(material.customProgramCacheKey()).toBe('fx-wind+fx-translucency+fx-noise-surface');
  });

  it('refuse the same patch twice and materials without the step they need', () => {
    const material = new MeshStandardMaterial();
    addTranslucency(material);
    expect(() => addTranslucency(material)).toThrow(/already/);
    const basic = new MeshBasicMaterial();
    addTranslucency(basic);
    expect(() => basic.onBeforeCompile({ uniforms: {}, vertexShader: 'void main() {}', fragmentShader: 'void main() {}' } as never, noRenderer)).toThrow(/lights_fragment_end/);
  });
});

describe('cloth', () => {
  const options = { width: 1, height: 1, columns: 8, rows: 8, wind: [0, 0, 1.5] as const, settle: 0.5, spheres: [{ center: [0.5, -0.6, 0.2] as const, radius: 0.2 }] };

  it('gives the same state whichever frame is asked for first', () => {
    const forwards = createCloth(options);
    const list = [0, 0.5, 1].map((t) => Float32Array.from(forwards.positionsAt(t)));
    const backwards = createCloth(options);
    [1, 0.5, 0].forEach((t, i) => expect(backwards.positionsAt(t)).toEqual(list[2 - i]));
  });

  it('keeps its pins, its size and out of the ball', () => {
    const cloth = createCloth(options);
    const p = cloth.positionsAt(2);
    const at = (c: number, r: number) => Array.from(p.subarray(3 * (r * 9 + c), 3 * (r * 9 + c) + 3));
    for (let c = 0; c <= 8; c++) expect(at(c, 0)).toEqual([c / 8, 0, 0]);
    for (let r = 0; r < 8; r++)
      for (let c = 0; c <= 8; c++) {
        const [a, b] = [at(c, r), at(c, r + 1)];
        expect(Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])).toBeLessThan(0.125 * 1.15);
        expect(Math.hypot(b[0] - 0.5, b[1] + 0.6, b[2] - 0.2)).toBeGreaterThan(0.2 - 1e-4);
      }
  });
});

describe('effects laboratory', () => {
  it('has one composition per technique', () => {
    expect(compositions.map((c) => c.id)).toEqual(TECHNIQUES.map((t) => `Core-Effects-${t.id}`));
  });
});
