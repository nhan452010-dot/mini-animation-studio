import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { AudioMixSchema, NEUTRAL_SOUND, type SoundIdentity } from "../audio/schema";
import { pictureDigests, sceneModules, sharedDigest } from "./node/fingerprint";
import { soundSources } from "./node/load";
import { projectSegments } from "./node/render";
import { projectSound, soundFile } from "./sound";

const INDEX = `import { A, B } from "./scenes/Two"; // , C } from "./scenes/Three"
import { C as Third } from "./scenes/Three";
import { Overlay } from "./scenes/Overlay";
import audio from "./audio.json";
import narration from "./narration.json";
import project from "./project.json";
export default defineVideoProject({ project, narration, audio, scenes: { a: A, "scene-b": B, c: Third }, overlay: Overlay });
`;
const line = (patch = {}) => ({ id: "one", file: "voice/one.mp3", duration: 2, timing: "recognition", words: [], source: { duration: 2, lufs: -20, truePeakDb: -3 }, ...patch });
const FILES = {
  "projects/demo/index.ts": INDEX,
  "projects/demo/scenes/Two.tsx": 'import "../../../core/lib"; export const A = 1, B = 2;',
  "projects/demo/scenes/Three.tsx": 'import { grass } from "../grass"; export const C = 3;',
  "projects/demo/grass.ts": "export const grass = 1;",
  "projects/demo/scenes/Overlay.tsx": "export const Overlay = 1;",
  "projects/demo/audio.json": '{"version":1}',
  "projects/demo/narration.json": JSON.stringify({ version: 1, voice: { name: "x" }, lines: [line()] }),
  "projects/demo/project.json": '{"projectId":"demo","status":"active"}',
  "core/lib.ts": "1",
  "package-lock.json": "{}",
  "public/projects/demo/voice/one.mp3": "sound",
  "public/projects/demo/photo/a.jpg": "picture",
  "public/projects/other/photo/b.jpg": "other",
};

const setup = (files: Record<string, string> = {}) => {
  const root = mkdtempSync(path.join(tmpdir(), "pictures-"));
  const write = (name: string, text: string) => {
    mkdirSync(path.dirname(path.join(root, name)), { recursive: true });
    writeFileSync(path.join(root, name), text);
  };
  for (const [name, text] of Object.entries({ ...FILES, ...files })) write(name, text);
  const entry = path.join(root, "projects/demo/index.ts");
  return { write, entry, digests: () => pictureDigests(root, "demo", entry, ["a", "scene-b", "c"]) };
};

describe("what a picture depends on", () => {
  it("knows the module of each scene, and gives up rather than guess", () => {
    const modules = (index: string, ids = ["a", "scene-b", "c"]) => {
      const m = sceneModules(setup({ "projects/demo/index.ts": index }).entry, ids);
      return m && Object.fromEntries(Object.entries(m).map(([k, f]) => [k, path.basename(f)]));
    };
    expect(modules(INDEX)).toEqual({ a: "Two.tsx", "scene-b": "Two.tsx", c: "Three.tsx" });
    expect(modules(INDEX, ["a", "missing"])).toBeUndefined();
    expect(modules(INDEX.replace("c: Third", "...more"))).toBeUndefined();
    expect(modules(INDEX.replace("c: Third", "c: wrap(Third)"))).toBeUndefined();
    // The overlay lies in a scene's module: it is seen in every scene.
    expect(modules(INDEX.replace("overlay: Overlay", "overlay: Third"))).toBeUndefined();
  });

  it("does not change with the sound", () => {
    const p = setup();
    const before = p.digests();
    p.write("projects/demo/audio.json", '{"version":1,"master":{"targetLufs":-16}}');
    p.write("public/projects/demo/voice/one.mp3", "another take");
    p.write("projects/demo/narration.json", JSON.stringify({ version: 1, voice: { name: "y" }, lines: [line({ file: "voice/two.mp3", trim: 1, source: undefined })] }));
    p.write("projects/demo/project.json", '{"projectId":"demo","status":"delivered"}');
    p.write("public/projects/other/photo/b.jpg", "changed");
    expect(p.digests()).toEqual(before);
  });

  it("changes for one scene when only that scene's code changed", () => {
    const p = setup();
    const before = p.digests();
    p.write("projects/demo/grass.ts", "export const grass = 2;");
    const after = p.digests();
    expect(after).toMatchObject({ common: before.common, scenes: { a: before.scenes.a, "scene-b": before.scenes["scene-b"] } });
    expect(after.scenes.c).not.toBe(before.scenes.c);
  });

  it.each([
    ["the timing of the voice", "projects/demo/narration.json", JSON.stringify({ version: 1, lines: [line({ duration: 3 })] })],
    ["the overlay", "projects/demo/scenes/Overlay.tsx", "export const Overlay = 2;"],
    ["a picture file", "public/projects/demo/photo/a.jpg", "changed"],
    ["footage", "public/footage/lake.mp4", "new"],
    ["a package", "package-lock.json", '{"three":2}'],
    ["index.ts", "projects/demo/index.ts", `${INDEX}\n`],
  ])("changes everywhere with %s", (_, file, text) => {
    const p = setup();
    const before = p.digests();
    p.write(file, text);
    expect(p.digests().common).not.toBe(before.common);
  });

  it("counts the sound when a scene draws it or reads its file", () => {
    const draws = setup({ "projects/demo/scenes/Two.tsx": 'import { useAudioData } from "@remotion/media-utils"; export const A = 1, B = 2;' });
    const before = draws.digests();
    draws.write("public/projects/demo/voice/one.mp3", "another take");
    expect(draws.digests().common).not.toBe(before.common);

    const reads = setup({ "projects/demo/scenes/Three.tsx": 'import audio from "../audio.json"; export const C = audio;' });
    const was = reads.digests();
    reads.write("projects/demo/audio.json", '{"version":1,"tracks":[]}');
    expect(reads.digests()).toMatchObject({ common: was.common, scenes: { a: was.scenes.a } });
    expect(reads.digests().scenes.c).not.toBe(was.scenes.c);
  });

  it("gives a segment the key of the scenes seen in it, both of them in a transition", () => {
    const scene = (id: string, from: number, durationInFrames: number) => ({ id, index: 0, from, durationInFrames, transitionFrames: 0, lines: [] });
    const segments = projectSegments({ durationInFrames: 200, scenes: [scene("a", 0, 100), scene("b", 90, 110)] }, { common: "x", scenes: { a: "1", b: "2" } });
    const keyAt = (f: number) => segments.find((s) => s.from <= f && s.to >= f)!.key;
    expect([keyAt(0), keyAt(89), keyAt(90), keyAt(99), keyAt(100), keyAt(199)]).toEqual(["x a:1", "x a:1", "x a:1 b:2", "x a:1 b:2", "x b:2", "x b:2"]);
  });
});

describe("the sound of a style in a project", () => {
  const identity: SoundIdentity = { ...NEUTRAL_SOUND, cues: { transition: "whoosh/soft.wav" } };
  const mix = (...files: string[]) => AudioMixSchema.parse({ version: 1, tracks: files.map((file, i) => ({ id: `t${i}`, kind: "sfx", file })) });

  it("replaces a cue by the file of the style that decided it", () => {
    const sound = projectSound({ lines: [] }, undefined, mix("@cue/transition", "music/theme.mp3", "@shared/rain/rain.wav"), { identity, from: "base" });
    expect(sound).toMatchObject({ identityFrom: "base", audible: true, problems: [], files: ["@style/base/whoosh/soft.wav", "music/theme.mp3", "@shared/rain/rain.wav"] });
    expect(sound.files.map((f) => soundFile(f))).toEqual([{ scope: "style", owner: "base", path: "whoosh/soft.wav" }, { scope: "project", path: "music/theme.mp3" }, { scope: "shared", path: "rain/rain.wav" }]);
  });

  it("says which cue or file it does not know", () => {
    const sound = projectSound({ lines: [] }, undefined, mix("@cue/bell", "@elsewhere/x.wav"), { identity, from: "base" });
    expect(sound.problems).toEqual([expect.stringContaining('no sound named "bell" (it has: transition)'), expect.stringContaining('"@elsewhere/x.wav" is not a sound file')]);
    expect(sound.files).toEqual([]);
  });

  it("makes a render outdated when any file or manifest it comes from changes, also an inherited one", () => {
    const p = setup({
      "styles/child/style.json": '{"extends":{"id":"base"}}',
      "styles/base/style.json": '{"sound":{"id":"base"},"extends":{"id":"root"}}',
      "styles/root/style.json": "{}",
      "styles/base/assets/whoosh/soft.wav": "1",
      "assets/shared/voices/one.wav": "1",
    });
    const root = path.resolve(p.entry, "../../..");
    const sources = soundSources(root, { primaryStyle: "child" }, { lines: [line({ file: "@shared/voices/one.wav" })] } as never, mix("@cue/transition"));
    expect(sources).toEqual(["styles/child/style.json", "styles/base/style.json", "assets/shared/voices", "styles/child/assets", "styles/base/assets"]);
    const digest = () => sharedDigest(root, p.entry, [], sources);
    const seen = [digest()];
    for (const file of ["styles/base/assets/whoosh/soft.wav", "assets/shared/voices/one.wav", "styles/base/style.json"]) {
      p.write(file, `changed ${file}`);
      seen.push(digest());
    }
    expect(new Set(seen).size).toBe(4);
    expect(soundSources(root, { primaryStyle: "child" }, undefined, mix())).toEqual([]);
  });

  it("is neutral while the style has not decided", () => {
    expect(projectSound({ lines: [] })).toMatchObject({ identity: NEUTRAL_SOUND, identityFrom: undefined, audible: false });
  });
});
