/**
 * Node-only: samples memory and CPU of the render process tree while a render runs.
 * Linux reads /proc; on other platforms only the Node process itself is measured.
 */
import { existsSync, readFileSync, readdirSync } from "node:fs";
import os from "node:os";

export interface ResourceSummary {
  samples: number;
  /** Peak resident memory in MB, summed per process class at the same sample. */
  peakRssMb: { node: number; browser: number; encoder: number; total: number };
  /** Mean whole-machine CPU utilisation during the run, 0-100 (Linux only). */
  meanCpuPercent: number | null;
  /** Peak number of browser processes seen at once. */
  peakBrowserProcesses: number;
  platformSupported: boolean;
}

const PAGE = 4096;

function readCpuTotals(): { idle: number; total: number } | null {
  try {
    const line = readFileSync("/proc/stat", "utf8").split("\n")[0]!;
    const parts = line.trim().split(/\s+/).slice(1).map(Number);
    const idle = parts[3]! + (parts[4] ?? 0);
    return { idle, total: parts.reduce((a, b) => a + b, 0) };
  } catch {
    return null;
  }
}

function classify(cmdline: string): "browser" | "encoder" | null {
  if (/chrome|chromium|headless_shell|headless-shell/.test(cmdline)) return "browser";
  if (/ffmpeg|ffprobe|compositor/.test(cmdline)) return "encoder";
  return null;
}

/** Starts sampling every `intervalMs`; call stop() to get the summary. */
export function startResourceSampler(intervalMs = 500): { stop: () => ResourceSummary } {
  const linux = process.platform === "linux" && existsSync("/proc");
  const peak = { node: 0, browser: 0, encoder: 0, total: 0 };
  let peakBrowserProcesses = 0;
  let samples = 0;
  const cpuStart = linux ? readCpuTotals() : null;

  const sample = () => {
    samples++;
    const now = { node: process.memoryUsage().rss / 1e6, browser: 0, encoder: 0 };
    let browserProcs = 0;
    if (linux) {
      for (const pid of readdirSync("/proc")) {
        if (!/^\d+$/.test(pid) || Number(pid) === process.pid) continue;
        try {
          const cmd = readFileSync(`/proc/${pid}/cmdline`, "utf8").replace(/\0/g, " ");
          const cls = classify(cmd);
          if (!cls) continue;
          const rssPages = Number(readFileSync(`/proc/${pid}/statm`, "utf8").split(" ")[1]);
          now[cls] += (rssPages * PAGE) / 1e6;
          if (cls === "browser") browserProcs++;
        } catch {
          // process exited between listing and reading
        }
      }
    }
    peak.node = Math.max(peak.node, now.node);
    peak.browser = Math.max(peak.browser, now.browser);
    peak.encoder = Math.max(peak.encoder, now.encoder);
    peak.total = Math.max(peak.total, now.node + now.browser + now.encoder);
    peakBrowserProcesses = Math.max(peakBrowserProcesses, browserProcs);
  };
  sample();
  const timer = setInterval(sample, intervalMs);
  timer.unref();

  return {
    stop: () => {
      clearInterval(timer);
      sample();
      const cpuEnd = linux ? readCpuTotals() : null;
      let meanCpuPercent: number | null = null;
      if (cpuStart && cpuEnd && cpuEnd.total > cpuStart.total) {
        const busy = cpuEnd.total - cpuStart.total - (cpuEnd.idle - cpuStart.idle);
        meanCpuPercent = Math.round((busy / (cpuEnd.total - cpuStart.total)) * 1000) / 10;
      }
      const round = (n: number) => Math.round(n);
      return {
        samples,
        peakRssMb: { node: round(peak.node), browser: round(peak.browser), encoder: round(peak.encoder), total: round(peak.total) },
        meanCpuPercent,
        peakBrowserProcesses,
        platformSupported: linux,
      };
    },
  };
}

export function machineSummary() {
  const cpus = os.cpus();
  return {
    platform: `${process.platform}-${process.arch}`,
    node: process.version,
    cpuModel: cpus[0]?.model ?? "unknown",
    cpuCount: cpus.length,
    totalMemGb: Math.round((os.totalmem() / 1e9) * 10) / 10,
  };
}
