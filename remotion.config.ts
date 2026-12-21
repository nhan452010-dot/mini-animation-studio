import { Config } from "@remotion/cli/config";

// Headless Chromium on Linux without GPU: render WebGL through ANGLE + SwiftShader.
Config.setChromiumOpenGlRenderer("swangle");
Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(92);
Config.setConcurrency(1);
