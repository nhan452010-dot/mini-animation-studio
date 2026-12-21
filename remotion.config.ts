import { Config } from "@remotion/cli/config";
import { syncAssets } from "./core/assets/node/library";
import { resolveBrowserExecutable, resolveGlBackend } from "./core/render/node/environment";

// Studio and CLI renders read shared models from the generated public/ folder.
syncAssets(process.cwd());

// Same browser and WebGL backend as the programmatic tools (core/render/node/environment.ts).
// Default: ANGLE + SwiftShader ("swangle"), which renders WebGL on CPU-only Linux machines.
// Override with STUDIO_GL / STUDIO_BROWSER_EXECUTABLE.
Config.setChromiumOpenGlRenderer(resolveGlBackend());
const browser = resolveBrowserExecutable();
if (browser) Config.setBrowserExecutable(browser);

Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);
// Half the CPU cores: measured optimum for WebGL scenes on 4 vCPU without GPU
// (docs/benchmarks/2026-12-21-4cpu-vm.md; 2 tabs 1.5x faster than 1, 4 tabs slower than 2).
Config.setConcurrency("50%");
