import { describe, expect, it } from 'vitest';
import { demoShots, SCENE_OBSTACLES, REVEAL_WALL } from './shots';
import { validateCameraShot, checkClearance } from '../validation';
import { sampleShot } from '../shot';

describe('camera demo shots', () => {
  it.each(demoShots.map((d) => [d.id, d] as const))('%s passes technical motion validation', (_id, d) => {
    const r = validateCameraShot(d.shot, 30);
    expect(r.issues, JSON.stringify(r.issues.slice(0, 3))).toEqual([]);
  });
  it.each(demoShots.map((d) => [d.id, d] as const))('%s never clips through scene geometry', (id, d) => {
    const obstacles = id === 'Reveal' ? [...SCENE_OBSTACLES, { ...REVEAL_WALL, label: 'wall' }] : SCENE_OBSTACLES;
    // Macro intentionally works close to the detail object on top of the subject.
    const issues = checkClearance(sampleShot(d.shot, 30), obstacles, id === 'Macro' ? 0.1 : 0.5);
    expect(issues, JSON.stringify(issues.slice(0, 3))).toEqual([]);
  });
  it('ids are unique and composition-safe', () => {
    const ids = demoShots.map((d) => d.id);
    expect(new Set(ids).size).toBe(ids.length);
    for (const id of ids) expect(id).toMatch(/^[A-Za-z0-9-]+$/);
  });
});
