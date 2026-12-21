import { ThreeCanvas, type ThreeCanvasProps } from "@remotion/three";
import React from "react";
import { useVideoConfig } from "remotion";

/**
 * Pixel ratio of the current render. Remotion implements the output `scale` option as the
 * page's devicePixelRatio, so 0.5 for a half-size preview and 1 for full size.
 */
export const outputPixelRatio = (): number =>
  typeof window === "undefined" ? 1 : window.devicePixelRatio || 1;

export type StudioCanvasProps = Omit<ThreeCanvasProps, "width" | "height"> & {
  /** Defaults to the composition width. */
  width?: number;
  /** Defaults to the composition height. */
  height?: number;
};

/**
 * ThreeCanvas sized to the composition, with a pixel ratio that follows the render scale.
 *
 * React Three Fiber's default `dpr` is [1, 2], which clamps a 0.5 preview scale back up to 1:
 * the WebGL scene is then drawn at full size and thrown away by the downscaled screenshot.
 * Passing the real ratio makes half-size previews draw a quarter of the pixels
 * (measured in docs/RENDERING.md). Pass `dpr` explicitly to override.
 */
export const StudioCanvas = React.forwardRef<HTMLCanvasElement, StudioCanvasProps>(
  ({ width, height, dpr, children, ...rest }, ref) => {
    const config = useVideoConfig();
    return (
      <ThreeCanvas
        ref={ref}
        width={width ?? config.width}
        height={height ?? config.height}
        dpr={dpr ?? outputPixelRatio()}
        {...rest}
      >
        {children}
      </ThreeCanvas>
    );
  },
);
StudioCanvas.displayName = "StudioCanvas";
