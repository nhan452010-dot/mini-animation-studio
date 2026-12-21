/**
 * QA self-test fixture for the static asset check (core/qa/node/assets.ts). Never imported.
 * One reference exists in ../public, one is missing on purpose, one is dynamic.
 */
import { staticFile } from "remotion";

const variant = "a";
export const fixtureAssets = [
  staticFile("qa-fixture/present.txt"),
  staticFile("qa-fixture/missing-on-purpose.png"),
  staticFile(`qa-fixture/dynamic-${variant}.png`),
];
