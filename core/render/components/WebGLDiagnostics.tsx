import React, { useEffect, useState } from "react";
import { AbsoluteFill, continueRender, delayRender } from "remotion";

/** Prefix of the browser console line that carries the probe result to Node (see core/render/node/diagnostics.ts). */
export const DIAGNOSTICS_LOG_PREFIX = "__STUDIO_WEBGL_DIAGNOSTICS__";

export interface WebGLProbe {
  webgl2: boolean;
  webgl1: boolean;
  vendor: string | null;
  renderer: string | null;
  unmaskedVendor: string | null;
  unmaskedRenderer: string | null;
  version: string | null;
  shadingLanguageVersion: string | null;
  maxTextureSize: number | null;
  maxRenderbufferSize: number | null;
  maxSamples: number | null;
  maxViewportDims: number[] | null;
  floatColorBuffer: boolean;
  extensions: string[];
  devicePixelRatio: number;
  hardwareConcurrency: number | null;
  userAgent: string;
  error?: string;
}

export function probeWebGL(): WebGLProbe {
  const canvas = document.createElement("canvas");
  const gl2 = canvas.getContext("webgl2") as WebGL2RenderingContext | null;
  const gl: WebGLRenderingContext | WebGL2RenderingContext | null =
    gl2 ?? (canvas.getContext("webgl") as WebGLRenderingContext | null);
  const base = {
    devicePixelRatio: window.devicePixelRatio,
    hardwareConcurrency: navigator.hardwareConcurrency ?? null,
    userAgent: navigator.userAgent,
  };
  if (!gl) {
    return {
      webgl2: false,
      webgl1: false,
      vendor: null,
      renderer: null,
      unmaskedVendor: null,
      unmaskedRenderer: null,
      version: null,
      shadingLanguageVersion: null,
      maxTextureSize: null,
      maxRenderbufferSize: null,
      maxSamples: null,
      maxViewportDims: null,
      floatColorBuffer: false,
      extensions: [],
      ...base,
      error: "No WebGL context could be created.",
    };
  }
  const dbg = gl.getExtension("WEBGL_debug_renderer_info");
  const extensions = gl.getSupportedExtensions() ?? [];
  const result: WebGLProbe = {
    webgl2: gl2 !== null,
    webgl1: true,
    vendor: gl.getParameter(gl.VENDOR),
    renderer: gl.getParameter(gl.RENDERER),
    unmaskedVendor: dbg ? gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL) : null,
    unmaskedRenderer: dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : null,
    version: gl.getParameter(gl.VERSION),
    shadingLanguageVersion: gl.getParameter(gl.SHADING_LANGUAGE_VERSION),
    maxTextureSize: gl.getParameter(gl.MAX_TEXTURE_SIZE),
    maxRenderbufferSize: gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),
    maxSamples: gl2 ? gl2.getParameter(gl2.MAX_SAMPLES) : null,
    maxViewportDims: Array.from(gl.getParameter(gl.MAX_VIEWPORT_DIMS) as Int32Array),
    floatColorBuffer: extensions.includes("EXT_color_buffer_float"),
    extensions,
    ...base,
  };
  gl.getExtension("WEBGL_lose_context")?.loseContext();
  return result;
}

/** One-frame composition that probes WebGL inside the real render browser and logs the result. */
export const WebGLDiagnostics: React.FC = () => {
  const [handle] = useState(() => delayRender("Probing WebGL"));
  const [probe, setProbe] = useState<WebGLProbe | null>(null);
  useEffect(() => {
    let result: WebGLProbe;
    try {
      result = probeWebGL();
    } catch (err) {
      result = { error: String(err) } as WebGLProbe;
    }
    console.log(DIAGNOSTICS_LOG_PREFIX + JSON.stringify(result));
    setProbe(result);
    continueRender(handle);
  }, [handle]);
  return (
    <AbsoluteFill style={{ background: "#18181b", color: "#e4e4e7", padding: 24, fontFamily: "DejaVu Sans Mono, monospace", fontSize: 16 }}>
      <div style={{ fontSize: 22, marginBottom: 12 }}>WebGL diagnostics</div>
      {probe ? (
        <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>
          {JSON.stringify({ ...probe, extensions: `${probe.extensions?.length ?? 0} extensions` }, null, 2)}
        </pre>
      ) : null}
    </AbsoluteFill>
  );
};
