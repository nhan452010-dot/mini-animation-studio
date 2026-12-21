/**
 * Node-only: locates the render browser, the WebGL backend and FFmpeg/FFprobe.
 * Used by remotion.config.ts (CLI renders) and by the programmatic render tools, so both paths
 * render with the same settings. Every value can be overridden with an environment variable.
 */
import { spawnSync } from "node:child_process";
import { existsSync, readdirSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

export type GlBackend = "swangle" | "angle" | "egl" | "swiftshader" | "vulkan" | "angle-egl";
const GL_BACKENDS: GlBackend[] = ["swangle", "angle", "egl", "swiftshader", "vulkan", "angle-egl"];

/**
 * WebGL backend for headless Chromium. Default "swangle" (ANGLE on SwiftShader, CPU) works on any
 * Linux box without a GPU; set STUDIO_GL=angle-egl (or angle/egl) on a machine with a GPU.
 */
export function resolveGlBackend(env: NodeJS.ProcessEnv = process.env): GlBackend {
  const v = env.STUDIO_GL?.trim();
  if (!v) return "swangle";
  if (!(GL_BACKENDS as string[]).includes(v)) {
    throw new Error(`STUDIO_GL="${v}" is not one of ${GL_BACKENDS.join(", ")}.`);
  }
  return v as GlBackend;
}

/** Pre-installed headless shells to try before letting Remotion download its own. */
const BROWSER_SEARCH_DIRS = ["/opt/pw-browsers"];

/**
 * Browser executable for rendering, or null to let Remotion download Chrome Headless Shell.
 * Order: STUDIO_BROWSER_EXECUTABLE, then the newest chrome-headless-shell under /opt/pw-browsers.
 */
export function resolveBrowserExecutable(env: NodeJS.ProcessEnv = process.env): string | null {
  const fromEnv = env.STUDIO_BROWSER_EXECUTABLE?.trim();
  if (fromEnv) {
    if (!existsSync(fromEnv)) throw new Error(`STUDIO_BROWSER_EXECUTABLE points to a missing file: ${fromEnv}`);
    return fromEnv;
  }
  for (const dir of BROWSER_SEARCH_DIRS) {
    if (!existsSync(dir)) continue;
    const candidates = readdirSync(dir)
      .filter((n) => /^chromium_headless_shell-\d+$/.test(n))
      .sort((a, b) => Number(b.split("-")[1]) - Number(a.split("-")[1]))
      .map((n) => path.join(dir, n, "chrome-headless-shell-linux64", "chrome-headless-shell"))
      .filter((p) => existsSync(p));
    if (candidates[0]) return candidates[0];
  }
  return null;
}

export interface BinaryLocation {
  path: string;
  source: "env" | "path" | "remotion";
  /** Extra environment needed to run it (shared libraries next to Remotion's bundled binaries). */
  env: NodeJS.ProcessEnv;
}

const which = (name: string): string | null => {
  const cmd = process.platform === "win32" ? "where" : "which";
  const res = spawnSync(cmd, [name], { encoding: "utf8" });
  if (res.status !== 0) return null;
  return res.stdout.split(/\r?\n/).find(Boolean) ?? null;
};

/** Directory of Remotion's bundled ffmpeg/ffprobe for this platform, if installed. */
function remotionBinariesDir(): string | null {
  // Resolve from the project root; works from both ESM scripts and the CJS-bundled remotion.config.ts.
  const require = createRequire(path.join(process.cwd(), "package.json"));
  const pkgs =
    process.platform === "linux"
      ? ["@remotion/compositor-linux-x64-gnu", "@remotion/compositor-linux-arm64-gnu", "@remotion/compositor-linux-x64-musl"]
      : process.platform === "darwin"
        ? ["@remotion/compositor-darwin-arm64", "@remotion/compositor-darwin-x64"]
        : ["@remotion/compositor-win32-x64-msvc"];
  for (const p of pkgs) {
    try {
      return path.dirname(require.resolve(`${p}/package.json`));
    } catch {
      // not installed for this platform
    }
  }
  return null;
}

/** Finds ffmpeg or ffprobe: STUDIO_FFMPEG / STUDIO_FFPROBE, then PATH, then Remotion's bundled copy. */
export function resolveBinary(name: "ffmpeg" | "ffprobe", env: NodeJS.ProcessEnv = process.env): BinaryLocation {
  const override = env[name === "ffmpeg" ? "STUDIO_FFMPEG" : "STUDIO_FFPROBE"]?.trim();
  if (override) return { path: override, source: "env", env: {} };
  const onPath = which(name);
  if (onPath) return { path: onPath, source: "path", env: {} };
  const dir = remotionBinariesDir();
  const exe = dir ? path.join(dir, process.platform === "win32" ? `${name}.exe` : name) : null;
  if (exe && existsSync(exe)) {
    const libVar = process.platform === "darwin" ? "DYLD_LIBRARY_PATH" : process.platform === "win32" ? "PATH" : "LD_LIBRARY_PATH";
    const sep = process.platform === "win32" ? ";" : ":";
    return { path: exe, source: "remotion", env: { [libVar]: [dir, process.env[libVar]].filter(Boolean).join(sep) } };
  }
  throw new Error(`${name} not found. Install FFmpeg, or set ${name === "ffmpeg" ? "STUDIO_FFMPEG" : "STUDIO_FFPROBE"}.`);
}

/** Runs a resolved binary synchronously and returns stdout; throws with stderr on failure. */
export function runBinary(bin: BinaryLocation, args: string[], options: { maxBuffer?: number } = {}): Buffer {
  const res = spawnSync(bin.path, args, {
    env: { ...process.env, ...bin.env },
    maxBuffer: options.maxBuffer ?? 512 * 1024 * 1024,
  });
  if (res.error) throw res.error;
  if (res.status !== 0) {
    throw new Error(`${path.basename(bin.path)} ${args.join(" ")} failed (${res.status}): ${res.stderr.toString().slice(-2000)}`);
  }
  return res.stdout;
}
