import { expect, test } from "vitest";
import { makeLeaf } from "./Leaf";

test("secondary veins meet the midrib in the macro study", () => {
  const { veins } = makeLeaf(2.6, 1.2, 9, 0.18, 0.08, 3);
  const [midrib, ...branches] = veins;
  expect(branches).toHaveLength(18);
  for (const { pts } of branches) {
    expect(Math.abs(pts[0].x)).toBeLessThan(midrib.radius * midrib.taper);
    expect(Math.abs(pts[1].x)).toBeGreaterThan(0);
  }
});
