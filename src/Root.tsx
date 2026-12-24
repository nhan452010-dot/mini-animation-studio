import React from "react";
import { Composition, Folder } from "remotion";
import { assetCompositions } from "../core/assets/compositions";
import { qaCompositions } from "../core/qa/compositions";
import { assertCompositionIds, coreRenderCompositions, type CompositionDef } from "../core/render/compositions";
import { WebGLSmokeTest } from "./diagnostics/WebGLSmokeTest";
import { compositions as animationDemos } from "../core/animation/demo";
import { compositions as audioDemos } from "../core/audio/demo";
import { compositions as cameraDemos } from "../core/camera/demo";
import { compositions as effectsDemos } from "../core/effects/demo";
import { compositions as typographyDemos } from "../core/typography/demo";
import { compositions as celestialCompositions } from "../styles/celestial/compositions";
import { compositions as realisticCompositions } from "../styles/realistic/compositions";
import { installedProjects } from "../projects";

/**
 * Studio root. Compositions are grouped by layer:
 *   Core    — style-independent technical compositions (core/**)
 *   Styles  — Style Pack demos (styles/<id>/...)
 *   Projects — video projects (projects/<id>/...)
 * Each module exports a CompositionDef[] (or a fragment) and is registered here with one line.
 */
const core: CompositionDef[] = [...coreRenderCompositions, ...animationDemos, ...cameraDemos, ...effectsDemos, ...assetCompositions, ...qaCompositions, ...typographyDemos, ...audioDemos];
assertCompositionIds(core);
const styles: CompositionDef[] = [...celestialCompositions, ...realisticCompositions];
assertCompositionIds(styles);
const projects: CompositionDef[] = installedProjects.flatMap((p) => p.compositions);
assertCompositionIds(projects);

const register = (defs: CompositionDef[]) =>
  defs.map(({ id, component, durationInFrames, fps, width, height, defaultProps }) => (
    <Composition
      key={id}
      id={id}
      component={component}
      durationInFrames={durationInFrames}
      fps={fps}
      width={width}
      height={height}
      defaultProps={defaultProps}
    />
  ));

export const RemotionRoot: React.FC = () => (
  <>
    <Composition id="WebGLSmokeTest" component={WebGLSmokeTest} durationInFrames={60} fps={30} width={720} height={1280} />
    <Folder name="Core">{register(core)}</Folder>
    <Folder name="Styles">{register(styles)}</Folder>
    <Folder name="Projects">{register(projects)}</Folder>
  </>
);
