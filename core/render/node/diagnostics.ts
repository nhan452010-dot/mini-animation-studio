/**
 * Node-only: rendering environment diagnostics (npm run diagnose).
 * Each check returns pass / warn / fail with a short detail; the WebGL probe runs inside the real
 * render browser through the Core-Render-WebGLDiagnostics composition.
 */
import { renderStill, selectComposition } from "@remotion/renderer";
import { spawnSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, readdirSync, statfsSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import semver from "semver";
import { DIAGNOSTICS_LOG_PREFIX, type WebGLProbe } from "../components/WebGLDiagnostics";
import { resolveBinary, resolveBrowserExecutable, resolveGlBackend, runBinary } from "./environment";
import { machineSummary } from "./metrics";
import { bundleStudio } from "./render";

export type CheckStatus = "pass" | "warn" | "fail";
export interface DiagnosticCheck {
  id: string;
  status: CheckStatus;
  detail: string;
  data?: unknown;
}

export interface DiagnosticsReport {
  createdAt: string;
  ok: boolean;
  machine: ReturnType<typeof machineSummary>;
  checks: DiagnosticCheck[];
  webgl?: WebGLProbe;
}

const readJson = (p: string) => JSON.parse(readFileSync(p, "utf8"));

function checkNode(): DiagnosticCheck {
  const ok = semver.satisfies(process.version, ">=18.0.0");
  return { id: "node", status: ok ? "pass" : "fail", detail: `Node ${process.version}${ok ? "" : " (Remotion needs >= 18)"}` };
}

function checkMachine(): DiagnosticCheck[] {
  const m = machineSummary();
  const checks: DiagnosticCheck[] = [
    {
      id: "cpu",
      status: m.cpuCount >= 4 ? "pass" : "warn",
      detail: `${m.cpuCount} × ${m.cpuModel}`,
    },
    {
      id: "memory",
      status: m.totalMemGb >= 8 ? "pass" : "warn",
      detail: `${m.totalMemGb} GB total, ${Math.round(os.freemem() / 1e8) / 10} GB free`,
    },
  ];
  try {
    const fs = statfsSync(process.cwd());
    const freeGb = Math.round(((fs.bavail * fs.bsize) / 1e9) * 10) / 10;
    checks.push({
      id: "disk",
      status: freeGb >= 5 ? "pass" : freeGb >= 1 ? "warn" : "fail",
      detail: `${freeGb} GB free in ${process.cwd()} (filesystem view; a sandbox quota may be lower)`,
    });
  } catch (err) {
    checks.push({ id: "disk", status: "warn", detail: `Could not read free disk space: ${(err as Error).message}` });
  }
  return checks;
}

function checkBinary(name: "ffmpeg" | "ffprobe"): DiagnosticCheck {
  try {
    const bin = resolveBinary(name);
    const first = runBinary(bin, ["-version"]).toString().split("\n")[0] ?? "";
    return { id: name, status: "pass", detail: `${first.trim()} (${bin.source}: ${bin.path})` };
  } catch (err) {
    return { id: name, status: "fail", detail: (err as Error).message };
  }
}

function checkBrowser(): DiagnosticCheck {
  try {
    const exe = resolveBrowserExecutable();
    if (!exe) {
      return {
        id: "browser",
        status: "warn",
        detail: "No local headless browser found; Remotion will try to download Chrome Headless Shell (needs internet). Set STUDIO_BROWSER_EXECUTABLE to avoid this.",
      };
    }
    const res = spawnSync(exe, ["--version"], { encoding: "utf8" });
    return { id: "browser", status: res.status === 0 ? "pass" : "fail", detail: `${res.stdout.trim() || res.stderr.trim()} (${exe})` };
  } catch (err) {
    return { id: "browser", status: "fail", detail: (err as Error).message };
  }
}

/** All installed @remotion/* packages must share the exact `remotion` version. */
function checkPackages(): DiagnosticCheck[] {
  const checks: DiagnosticCheck[] = [];
  const nm = path.resolve("node_modules");
  try {
    const core = readJson(path.join(nm, "remotion/package.json")).version as string;
    const mismatched: string[] = [];
    const scoped = path.join(nm, "@remotion");
    for (const name of existsSync(scoped) ? readdirSync(scoped) : []) {
      const pj = path.join(scoped, name, "package.json");
      if (!existsSync(pj)) continue;
      const v = readJson(pj).version as string;
      if (v !== core) mismatched.push(`@remotion/${name}@${v}`);
    }
    checks.push({
      id: "remotion-versions",
      status: mismatched.length ? "fail" : "pass",
      detail: mismatched.length ? `remotion@${core} but ${mismatched.join(", ")}` : `remotion and all @remotion/* at ${core}`,
    });
  } catch (err) {
    checks.push({ id: "remotion-versions", status: "fail", detail: `Remotion not installed: ${(err as Error).message}` });
  }
  try {
    const three = readJson(path.join(nm, "three/package.json")).version as string;
    const pp = readJson(path.join(nm, "postprocessing/package.json"));
    const range = pp.peerDependencies?.three as string | undefined;
    const ok = !range || semver.satisfies(semver.coerce(three)!, range);
    checks.push({
      id: "three-postprocessing",
      status: ok ? "pass" : "fail",
      detail: `three ${three}; postprocessing ${pp.version} accepts three ${range ?? "(any)"}`,
    });
  } catch (err) {
    checks.push({ id: "three-postprocessing", status: "warn", detail: (err as Error).message });
  }
  return checks;
}

/** Bundles the studio and probes WebGL inside the render browser. */
async function checkWebGL(serveUrl?: string): Promise<{ checks: DiagnosticCheck[]; probe?: WebGLProbe }> {
  const checks: DiagnosticCheck[] = [];
  const gl = resolveGlBackend();
  try {
    const t0 = performance.now();
    const url = serveUrl ?? (await bundleStudio()).serveUrl;
    const bundleMs = Math.round(performance.now() - t0);
    if (!serveUrl) checks.push({ id: "bundle", status: "pass", detail: `Studio bundled in ${(bundleMs / 1000).toFixed(1)} s` });
    const browserExecutable = resolveBrowserExecutable();
    const composition = await selectComposition({
      serveUrl: url,
      id: "Core-Render-WebGLDiagnostics",
      browserExecutable,
      chromiumOptions: { gl },
      logLevel: "error",
    });
    let probe: WebGLProbe | undefined;
    const t1 = performance.now();
    await renderStill({
      serveUrl: url,
      composition,
      output: path.join(mkdtempSync(path.join(os.tmpdir(), "studio-diag-")), "webgl.png"),
      browserExecutable,
      chromiumOptions: { gl },
      logLevel: "error",
      onBrowserLog: (l) => {
        if (l.text.startsWith(DIAGNOSTICS_LOG_PREFIX)) probe = JSON.parse(l.text.slice(DIAGNOSTICS_LOG_PREFIX.length));
      },
    });
    const stillMs = Math.round(performance.now() - t1);
    if (!probe) {
      checks.push({ id: "webgl", status: "fail", detail: "Diagnostics composition rendered but reported nothing." });
      return { checks };
    }
    const software = /swiftshader|llvmpipe|software/i.test(probe.unmaskedRenderer ?? "");
    checks.push({
      id: "webgl",
      status: probe.webgl2 ? "pass" : probe.webgl1 ? "warn" : "fail",
      detail: `${probe.webgl2 ? "WebGL 2" : probe.webgl1 ? "WebGL 1 only" : "no WebGL"} via gl=${gl}: ${probe.unmaskedRenderer ?? probe.renderer}`,
    });
    checks.push({
      id: "gpu",
      status: software ? "warn" : "pass",
      detail: software ? "Software rasteriser (CPU). Expect slow 3D renders; benchmarks in docs/RENDERING.md." : "Hardware-accelerated WebGL.",
    });
    checks.push({
      id: "webgl-limits",
      status: (probe.maxTextureSize ?? 0) >= 4096 ? "pass" : "warn",
      detail: `MAX_TEXTURE_SIZE ${probe.maxTextureSize}, MAX_SAMPLES ${probe.maxSamples}, float color buffers ${probe.floatColorBuffer ? "yes" : "no"}, ${probe.extensions.length} extensions`,
    });
    checks.push({ id: "render-still", status: "pass", detail: `Diagnostics still rendered in ${(stillMs / 1000).toFixed(1)} s` });
    return { checks, probe };
  } catch (err) {
    checks.push({ id: "webgl", status: "fail", detail: `Render browser failed: ${(err as Error).message.split("\n")[0]}` });
    return { checks };
  }
}

export async function runDiagnostics(options: { skipWebGL?: boolean; serveUrl?: string } = {}): Promise<DiagnosticsReport> {
  const checks: DiagnosticCheck[] = [checkNode(), ...checkMachine(), checkBinary("ffmpeg"), checkBinary("ffprobe"), checkBrowser(), ...checkPackages()];
  let webgl: WebGLProbe | undefined;
  if (!options.skipWebGL) {
    const r = await checkWebGL(options.serveUrl);
    checks.push(...r.checks);
    webgl = r.probe;
  }
  return {
    createdAt: new Date().toISOString(),
    ok: !checks.some((c) => c.status === "fail"),
    machine: machineSummary(),
    checks,
    webgl,
  };
}

export function formatDiagnostics(report: DiagnosticsReport): string {
  const icon = { pass: "PASS", warn: "WARN", fail: "FAIL" } as const;
  return [
    `Rendering environment diagnostics — ${report.ok ? "OK" : "PROBLEMS FOUND"}`,
    ...report.checks.map((c) => `  ${icon[c.status]}  ${c.id.padEnd(22)} ${c.detail}`),
  ].join("\n");
}
