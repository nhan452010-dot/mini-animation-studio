import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { NarrationSchema } from "../audio/schema";
import { StyleRegistry } from "../style-registry";
import { healthyFixtures } from "../style-registry/__fixtures__/packs";
import { SUBTITLE_RULES } from "../typography/subtitles/types";
import { defineVideoProject } from "./define";
import { createProject, registerProject } from "./node/create";
import { projectDigests } from "./node/fingerprint";
import { loadProject, reportProject, type Studio } from "./node/load";
import { keepRenders, recordApproval, renderBlockers } from "./node/render";
import { BriefSchema, ReviewsSchema, ScriptSchema, StoryboardSchema, VideoProjectSchema, type RenderRecord, type StoryboardInput } from "./schemas";
import { blockersFor, nextStep } from "./steps";
import { buildTimeline, phraseStart, placedNarration, projectSafeArea, timelineCues, timelineQaContext, type LineTiming } from "./timeline";

const LINES = [
  { id: "one", text: "Câu thứ nhất nói về ánh sáng.", kind: "story" },
  { id: "two", text: "Câu thứ hai dài hơn một chút, có dấu phẩy.", kind: "story" },
  { id: "three", text: "Câu cuối cùng.", kind: "story" },
];
const script = ScriptSchema.parse({ research: { status: "not-needed", notes: "Test" }, lines: LINES });
const scene = (id: string, lines: string[], more: object = {}) => ({ id, title: id, purpose: "p", visual: "v", lines, ...more });
const board = (...scenes: object[]) => StoryboardSchema.parse({ scenes } as StoryboardInput);
const PROJECT = { projectId: "demo", primaryStyle: "test-neutral-base", styleVersion: "1.1.0", durationSeconds: 8 };
const project = VideoProjectSchema.parse(PROJECT);
const measured = (id: string, duration: number, start?: number): LineTiming => ({ id, timing: "recognition", start, duration, words: [{ text: "xin", start: 0, end: duration / 2 }, { text: "chào.", start: duration / 2, end: duration }] });
const errors = (t: { issues: { level: string; message: string }[] }) => t.issues.filter((i) => i.level === "error").map((i) => i.message);

describe("project files", () => {
  it("accepts the configuration of the owner's brief and fills in the studio defaults", () => {
    const example = { projectId: "example-video", primaryStyle: "celestial", styleVersion: "1.0.0", secondaryStyles: [], language: "vi", durationSeconds: 60, width: 1440, height: 2560, fps: 30 };
    expect(VideoProjectSchema.parse(example)).toMatchObject({ ...example, purpose: "production", status: "active" });
    expect(project).toMatchObject({ width: 1440, height: 2560, fps: 30, language: "vi" });
    expect(projectSafeArea(project)).toEqual({ top: 256, right: 144, bottom: 256, left: 144 });
  });

  it("rejects settings that cannot be rendered or checked", () => {
    for (const bad of [{ width: 1441 }, { fps: 29 }, { projectId: "My Video" }, { typo: 1 }, { status: "delivered" }, { qa: { thresholds: { "frozen.typo": 1 } } }, { safeArea: { top: 0, bottom: 0, left: 720, right: 720 } }]) {
      expect(VideoProjectSchema.safeParse({ ...PROJECT, ...bad }).success, JSON.stringify(bad)).toBe(false);
    }
  });

  it("rejects contradictions inside a storyboard or script", () => {
    const ok = (...scenes: object[]) => StoryboardSchema.safeParse({ scenes }).success;
    expect(ok(scene("a", ["one"]))).toBe(true);
    expect(ok(scene("a", []))).toBe(false); // no length
    expect(ok(scene("a", ["one"]), scene("a", ["two"]))).toBe(false);
    expect(ok(scene("a", ["one"]), scene("b", ["one"]))).toBe(false);
    expect(ok(scene("a", ["one"], { transition: { type: "dissolve", seconds: 0.5 } }))).toBe(false); // nothing before it
    expect(ok(scene("a", ["one"]), scene("b", ["two"], { transition: { type: "dissolve" } }))).toBe(false); // no duration
    expect(ScriptSchema.safeParse({ research: { status: "done" }, lines: [{ ...LINES[0], sources: ["nowhere"] }] }).success).toBe(false);
  });

  it("requires review scores that add up to 100 and never exceed their maximum", () => {
    const review = (scores: object[]) => ReviewsSchema.safeParse({ reviews: [{ id: "r1", render: "x", by: "R", date: "2026-12-22", evidence: ["f10"], scores }] }).success;
    expect(review([{ category: "A", max: 60, score: 50, note: "n" }, { category: "B", max: 40, score: 40, note: "n" }])).toBe(true);
    expect(review([{ category: "A", max: 60, score: 50, note: "n" }])).toBe(false);
    expect(review([{ category: "A", max: 100, score: 101, note: "n" }])).toBe(false);
  });
});

describe("timeline", () => {
  it("makes a scene as long as its lines plus the pauses, on whole frames without gaps", () => {
    const t = buildTimeline({ project, script, storyboard: board(scene("a", ["one", "two"]), scene("b", ["three"])), narration: [measured("one", 2), measured("two", 3), measured("three", 1)] });
    expect(errors(t)).toEqual([]);
    expect(t.narration).toBe("measured");
    // 0.4 + 2 + 0.25 + 3 + 0.6 = 6.25 s → 188 frames; 0.4 + 1 + 0.6 = 2 s → 60 frames.
    expect(t.scenes.map((s) => [s.from, s.durationInFrames])).toEqual([[0, 188], [188, 60]]);
    expect(t.durationInFrames).toBe(248);
    expect(t.lines.map((l) => +l.start.toFixed(3))).toEqual([0.4, 2.65, 6.667]);
    expect(t.lines[1]!.words[1]).toMatchObject({ text: "chào.", start: 2.65 + 1.5 });
  });

  it("overlaps scenes during a transition and moves everything when a line gets longer", () => {
    const storyboard = board(scene("a", ["one"]), scene("b", ["two"], { transition: { type: "dissolve", seconds: 0.5 } }), scene("c", ["three"]));
    const at = (d: number) => buildTimeline({ project, script, storyboard, narration: [measured("one", d), measured("two", 3), measured("three", 1)] });
    expect(at(2).scenes[1]).toMatchObject({ from: 90 - 15, transitionFrames: 15 });
    expect(at(3).scenes.map((s) => s.from)).toEqual([0, at(2).scenes[1]!.from + 30, at(2).scenes[2]!.from + 30]);
  });

  it("follows the given starts of one continuous recording", () => {
    const storyboard = board(scene("a", ["one"]), scene("b", ["two"]), scene("c", ["three"]));
    const t = buildTimeline({ project: { ...project, durationSeconds: 10 }, script, storyboard, narration: [measured("one", 2, 0.5), measured("two", 3, 2.7), measured("three", 1, 8)] });
    expect(errors(t)).toEqual([]);
    expect(t.lines.map((l) => l.start)).toEqual([0.5, 2.7, 8]);
    // Short silence: the cut is in its middle. Long silence: the cut is the next scene's lead-in before the line.
    expect(t.scenes.map((s) => s.from)).toEqual([0, 78, 228]);
  });

  it("estimates lines without a recording and says so", () => {
    const storyboard = board(scene("a", ["one", "two", "three"]));
    expect(buildTimeline({ project, script, storyboard }).narration).toBe("estimated");
    expect(buildTimeline({ project, script, storyboard, narration: [measured("two", 2)] }).narration).toBe("mixed");
    const silent = board(scene("a", [], { timing: { seconds: 8 } }));
    expect(buildTimeline({ project, script: { lines: [] }, storyboard: silent })).toMatchObject({ narration: "none", durationInFrames: 240, issues: [] });
  });

  it("reports what does not fit", () => {
    const n = [measured("one", 2), measured("two", 3), measured("three", 1)];
    const build = (...scenes: object[]) => errors(buildTimeline({ project, script, storyboard: board(...scenes), narration: n })).join("\n");
    expect(build(scene("a", ["one", "two"]))).toContain('"three" is not in any scene');
    expect(build(scene("a", ["one", "two", "three", "four"]))).toContain('"four", which is not in the script');
    expect(build(scene("a", ["one", "two", "three"], { timing: { seconds: 4 } }))).toContain("fixed at 4 s");
    expect(build(scene("a", ["one"], { timing: { tail: 0 } }), scene("b", ["two", "three"], { transition: { type: "scene", seconds: 1 }, timing: { leadIn: 0 } }))).toContain("overlap by 1 s");
    const short = board(scene("a", ["one", "two", "three"]), scene("b", [], { timing: { seconds: 1 }, transition: { type: "dissolve", seconds: 2 } }));
    expect(errors(buildTimeline({ project, script, storyboard: short, narration: n })).join("\n")).toContain('"b" (1 s) is not longer than its transition (2 s)');
    expect(errors(buildTimeline({ project: { ...project, durationSeconds: 30 }, script, storyboard: board(scene("a", ["one", "two", "three"])), narration: n }))[0]).toContain("target is 30 s");
  });

  it("treats the pauses around the lines as silence only for a voice without music", () => {
    const storyboard = board(scene("a", ["one", "two"]), scene("b", ["three"], { timing: { leadIn: 3 } }));
    const t = buildTimeline({ project, script, storyboard, narration: [measured("one", 2), measured("two", 3), measured("three", 1)] });
    const silence = (sound?: { lufs: number; voiceOnly: boolean }) => timelineQaContext(project, storyboard, t, { sound }).intentional!.silence!;
    expect(silence()).toEqual([]);
    expect(silence({ lufs: -14, voiceOnly: false })).toEqual([]);
    // Before "one", between "one" and "two", after "three"; the 3.6 s before "three" are too long to be a pause.
    expect(silence({ lufs: -14, voiceOnly: true }).map((r) => r.map((s) => +s.toFixed(2)))).toEqual([[0, 1.4], [1.4, 4.15], [9.77, 10.87]]);
  });

  it("hands the narration to core/audio with every line in place", () => {
    const storyboard = board(scene("a", ["one", "two", "three"]));
    const narration = NarrationSchema.parse({ version: 1, language: "vi", lines: [{ id: "two", file: "narration/two.mp3", duration: 3, timing: "recognition" }] });
    const t = buildTimeline({ project, script, storyboard, narration: narration.lines });
    const placed = placedNarration(t, narration);
    expect(NarrationSchema.safeParse(placed).success).toBe(true);
    expect(placed.lines.map((l) => [l.id, l.file, l.timing, l.start])).toEqual(t.lines.map((l) => [l.id, l.id === "two" ? "narration/two.mp3" : undefined, l.id === "two" ? "recognition" : "estimated", l.start]));
    // No word times in the file: spread over the measured length.
    expect(placed.lines[1]!.words).toHaveLength(10);
    expect(placed.lines[1]!.words.at(-1)!.end).toBeLessThanOrEqual(3 + 1e-6);
  });

  it("finds when a phrase is spoken", () => {
    const line = buildTimeline({ project, script, storyboard: board(scene("a", ["one", "two", "three"])) }).lines[1]!;
    expect(phraseStart(line, "Câu")).toBe(line.start);
    expect(phraseStart(line, "một chút, có")).toBe(line.words.find((w) => w.text === "một")!.start);
    expect(phraseStart(line, "DẤU PHẨY")).toBe(line.words.at(-2)!.start);
    expect(() => phraseStart(line, "dấu chấm")).toThrow('does not contain "dấu chấm"');
  });

  it("builds subtitles that stay inside their line", () => {
    const t = buildTimeline({ project, script, storyboard: board(scene("a", ["one", "two"]), scene("b", ["three"])) });
    const cues = timelineCues(t, SUBTITLE_RULES.vertical);
    expect(cues.map((c) => c.text).join(" ")).toBe(LINES.map((l) => l.text).join(" "));
    cues.forEach((c, i) => {
      expect(t.lines.some((l) => c.start >= l.start - 1e-6 && c.words!.at(-1)!.end <= l.end + 1e-6)).toBe(true);
      if (cues[i + 1]) expect(c.end).toBeLessThanOrEqual(cues[i + 1]!.start);
    });
  });

  it("tells technical QA about cuts and intended stillness", () => {
    const storyboard = board(
      scene("a", [], { timing: { seconds: 2 }, intentional: { static: true } }),
      scene("b", [], { timing: { seconds: 2 }, intentional: { static: [[0.5, 1]], silence: [[0, 1]] } }),
      scene("c", [], { timing: { seconds: 2 }, transition: { type: "dissolve", seconds: 0.5 } }),
    );
    const t = buildTimeline({ project: { fps: 30, durationSeconds: 5.5 }, script: { lines: [] }, storyboard });
    const ctx = timelineQaContext(project, storyboard, t, { scale: 0.5 });
    expect(ctx.expected).toMatchObject({ width: 720, height: 1280, fps: 30, frames: 165 });
    expect(ctx.intentional).toMatchObject({ static: [[0, 59], [75, 89]], cuts: [60], silence: [[2, 3]] });
  });
});

describe("defineVideoProject", () => {
  const registry = StyleRegistry.from(healthyFixtures);
  const Nothing = () => null;
  const storyboard = { scenes: [scene("a", ["one", "two"]), scene("b", ["three"])] };
  const define = (patch: object = {}) => defineVideoProject({ project: PROJECT, script: { research: { status: "done" }, lines: LINES }, storyboard, registry, scenes: { a: Nothing, b: Nothing }, ...patch });

  it("returns one composition for the video and one per scene", () => {
    const { compositions } = define();
    expect(compositions.map((c) => c.id)).toEqual(["Project-demo-Main", "Project-demo-Scene-a", "Project-demo-Scene-b"]);
    expect(compositions[0]!.durationInFrames).toBe(compositions[1]!.durationInFrames + compositions[2]!.durationInFrames);
  });

  it("stops on missing scenes, unknown styles and broken data, naming the file", () => {
    expect(() => define({ scenes: { a: Nothing } })).toThrow("No component for scene(s) b");
    expect(() => define({ scenes: { a: Nothing, b: Nothing, c: Nothing } })).toThrow("not in the storyboard: c");
    expect(() => define({ project: { ...PROJECT, primaryStyle: "nowhere" } })).toThrow("not installed");
    expect(() => define({ storyboard: { scenes: [] } })).toThrow("projects/demo/storyboard.json");
  });
});

describe("a project on disk", () => {
  const BRIEF = { request: "r", topic: "t", audience: "a", objective: "o", keyMessages: ["k"], tone: "t", narration: "none" };
  const NEED = { id: "text", need: "Titles", category: "engine", searched: ["text"], decision: "reuse", ref: "core:typography.layout", reason: "Fits" };
  const registry = StyleRegistry.from(healthyFixtures);
  const cards = [{ ref: "core:typography.layout", layer: "core" as const, category: "typography", name: "layout", description: "Text", location: "", status: "validated" as const, styles: ["*"], tags: [] }, { ref: "asset:shared/crate", layer: "asset" as const, category: "model", name: "crate", description: "Crate", location: "", status: "validated" as const, styles: ["*"], tags: [] }];

  /** A production project that is ready for its preview. */
  const setup = (files: Record<string, unknown> = {}) => {
    const root = mkdtempSync(path.join(tmpdir(), "workflow-test-"));
    const dir = path.join(root, "projects/demo");
    mkdirSync(dir, { recursive: true });
    const write = (name: string, value: unknown) => writeFileSync(path.join(dir, name), typeof value === "string" ? value : JSON.stringify(value));
    const all = {
      "project.json": PROJECT, "brief.json": BRIEF, "script.json": { research: { status: "done" }, lines: LINES },
      "storyboard.json": { scenes: [scene("a", ["one", "two"]), scene("b", ["three"])] }, "resources.json": { needs: [NEED] }, "index.ts": "", ...files,
    };
    for (const [name, value] of Object.entries(all)) if (value !== undefined) write(name, value);
    writeFileSync(path.join(root, "projects/index.ts"), 'import demo from "./demo";\n');
    const library = { cards, registry, issues: [] };
    const studio: Studio = { root, library, fixtures: library };
    const state = () => Object.fromEntries(reportProject(studio, "demo").steps.map((s) => [s.id, s.state]));
    const record = (quality: "preview" | "production", patch: Partial<RenderRecord> = {}): RenderRecord => ({
      id: `r-${quality}`, quality, composition: "Project-demo-Main", createdAt: "2026-12-22T00:00:00.000Z", inputs: projectDigests(dir).inputs, shared: loadProject(root, "demo").digests.shared, git: null, engine: "0.0.0", styles: [], narration: "estimated",
      file: { path: "out/x.mp4", sha256: "0".repeat(64), bytes: 1, width: 720, height: 1280, fps: 30, frames: 1, audio: false }, renderSeconds: 1,
      qa: { status: "pass", report: "qa/preview/qa-report.md", errors: [], warnings: [] }, ...patch,
    });
    return { root, dir, write, studio, state, record };
  };
  const REVIEW = { id: "r1", render: "r-preview", by: "Reviewer", date: "2026-12-22", evidence: ["f1"], scores: [{ category: "All", max: 100, score: 90, note: "n" }] };
  const approve = (studio: Studio, gate: "storyboard" | "preview") => recordApproval(studio, "demo", { gate, by: "Owner", quote: "Duyệt", date: "2026-12-22" });

  it("walks from brief to delivery, with the owner deciding twice", () => {
    const { write, studio, state, record } = setup();
    expect(state()).toMatchObject({ brief: "done", storyboard: "waiting", audio: "not-needed", scenes: "done", preview: "open" });
    approve(studio, "storyboard");
    expect(state().storyboard).toBe("done");
    expect(renderBlockers(reportProject(studio, "demo"), "preview")).toEqual([]);

    write("renders.json", { renders: [record("preview")] });
    expect(state()).toMatchObject({ preview: "done", "technical-qa": "done", "artistic-qa": "open" });
    expect(() => approve(studio, "preview")).toThrow("nothing to approve");
    const approvals = JSON.parse(readFileSync(path.join(studio.root, "projects/demo/reviews.json"), "utf8")).approvals;
    write("reviews.json", { approvals, reviews: [REVIEW] });
    expect(state()).toMatchObject({ "artistic-qa": "done", revision: "waiting" });
    expect(renderBlockers(reportProject(studio, "demo"), "production")[0]).toContain("needs the owner's approval");
    approve(studio, "preview");
    expect(renderBlockers(reportProject(studio, "demo"), "production")).toEqual([]);

    write("renders.json", { renders: [record("preview"), record("production")] });
    expect(nextStep(reportProject(studio, "demo").steps)?.id).toBe("delivery");
    write("project.json", { ...PROJECT, status: "delivered", delivery: { date: "2026-12-22", location: "Library" } });
    const report = reportProject(studio, "demo");
    expect(report.issues.filter((i) => i.level === "error")).toEqual([]);
    expect(nextStep(report.steps)).toBeUndefined();
  });

  it("notices when something changed after a render or an approval", () => {
    const { write, studio, state, record } = setup();
    approve(studio, "storyboard");
    write("renders.json", { renders: [record("preview")] });
    write("scenes.txt", "a new picture");
    expect(state()).toMatchObject({ storyboard: "done", preview: "outdated", "technical-qa": "outdated" });
    write("brief.json", { ...BRIEF, tone: "different" });
    expect(state().storyboard).toBe("waiting");
    expect(reportProject(studio, "demo").issues.some((i) => i.message.includes("ask again"))).toBe(true);
  });

  it("has the same fingerprint for Windows and Unix line endings", () => {
    const { write, dir } = setup({ "index.ts": "a\nb\n" });
    const before = projectDigests(dir);
    write("index.ts", "a\r\nb\r\n");
    expect(projectDigests(dir)).toEqual(before);
    write("index.ts", "a\nc\n");
    expect(projectDigests(dir)).not.toEqual(before);
  });

  it("notices a change in the engine, the style or a shared asset, but only where the video uses it", () => {
    const need = { ...NEED, id: "crate", category: "model", ref: "asset:shared/crate" };
    const p = setup({ "index.ts": 'import { a } from "../../core/a";\nexport { b } from "./b";', "b.ts": 'import x from "remotion";', "resources.json": { needs: [NEED, need] } });
    const file = (name: string, text: string) => {
      mkdirSync(path.dirname(path.join(p.root, name)), { recursive: true });
      writeFileSync(path.join(p.root, name), text);
    };
    file("core/a.ts", 'export * from "./deep/index";');
    file("core/deep/index.tsx", "export const a = 1;");
    file("core/other.ts", "1");
    file("assets/shared/crate/model.glb", "1");
    file("package.json", '{ "dependencies": { "three": "1.0.0" }, "scripts": {} }');
    const shared = () => loadProject(p.root, "demo").digests.shared;
    const before = shared();
    file("core/other.ts", "2");
    file("package.json", '{ "dependencies": { "three": "1.0.0" }, "scripts": { "x": "y" } }');
    expect(shared()).toBe(before);

    approve(p.studio, "storyboard");
    p.write("renders.json", { renders: [p.record("preview")] });
    p.write("reviews.json", { approvals: JSON.parse(readFileSync(path.join(p.dir, "reviews.json"), "utf8")).approvals, reviews: [REVIEW] });
    approve(p.studio, "preview");
    expect(p.state()).toMatchObject({ preview: "done", "artistic-qa": "done", revision: "done" });

    for (const [name, text] of [["core/deep/index.tsx", "export const a = 2;"], ["assets/shared/crate/model.glb", "2"], ["package.json", '{ "dependencies": { "three": "2.0.0" } }']] as const) {
      const old = readFileSync(path.join(p.root, name), "utf8");
      file(name, text);
      expect(p.state(), name).toMatchObject({ storyboard: "done", preview: "outdated", "technical-qa": "outdated", "artistic-qa": "outdated", revision: "done" });
      expect(reportProject(p.studio, "demo").issues.some((i) => i.level === "warning" && i.message.includes("Compare a new preview"))).toBe(true);
      file(name, old);
    }
    // A delivered video keeps its record while the engine moves on.
    file("core/deep/index.tsx", "export const a = 3;");
    p.write("project.json", { ...PROJECT, status: "delivered", delivery: { date: "2026-12-22", location: "Library" } });
    expect(p.state()).toMatchObject({ preview: "done", "artistic-qa": "done" });
  });

  it("does not change the fingerprint for progress notes, reviews and reports", () => {
    const { write, dir } = setup();
    const before = projectDigests(dir);
    write("reviews.json", {});
    write("project.json", { ...PROJECT, title: "New title", status: "paused" });
    mkdirSync(path.join(dir, "qa"));
    write("qa/report.md", "x");
    write(".DS_Store", "x");
    expect(projectDigests(dir)).toEqual(before);
    write("project.json", { ...PROJECT, fps: 25 });
    expect(projectDigests(dir).inputs).not.toBe(before.inputs);
  });

  it("sends a video back for a low score, a critical failure or an open issue", () => {
    const { write, state, record } = setup();
    write("renders.json", { renders: [record("preview")] });
    const withReview = (patch: object) => {
      write("reviews.json", { reviews: [{ ...REVIEW, ...patch }] });
      return state();
    };
    expect(withReview({ scores: [{ category: "All", max: 100, score: 84, note: "n" }] })["artistic-qa"]).toBe("problem");
    expect(withReview({ criticalFailures: ["Unreadable text"] })["artistic-qa"]).toBe("problem");
    expect(withReview({ issues: [{ id: "i1", note: "Too fast", status: "open" }] })).toMatchObject({ "artistic-qa": "done", revision: "open" });
  });

  it("separates unfinished work from mistakes", () => {
    const unfinished = setup({ "brief.json": { ...BRIEF, topic: "TODO" }, "resources.json": { needs: [{ id: "x", need: "X", category: "engine" }] }, "index.ts": undefined });
    const levels = (s: Studio) => reportProject(s, "demo").issues.map((i) => i.level);
    expect(levels(unfinished.studio)).not.toContain("error");
    expect(unfinished.state()).toMatchObject({ brief: "open", missing: "open", scenes: "open" });

    const wrong = setup({ "script.json": { research: { status: "done" }, lines: LINES.map((l) => ({ ...l, kind: "fact" })) }, "storyboard.json": "{" });
    expect(wrong.state()).toMatchObject({ research: "problem", storyboard: "problem" });
    expect(renderBlockers(reportProject(wrong.studio, "demo"), "preview")).not.toEqual([]);
  });

  it("does not believe a project that only says it is delivered", () => {
    const { studio } = setup({ "project.json": { ...PROJECT, status: "delivered", delivery: { date: "2026-12-22", location: "x" } } });
    expect(reportProject(studio, "demo").issues.some((i) => i.level === "error" && i.message.includes("marked delivered"))).toBe(true);
  });

  it("asks for the recording and the music that the brief wants", () => {
    const line = (id: string) => ({ id, file: `voice/${id}.mp3`, duration: 2.2, timing: "recognition", words: [{ text: "x", start: 0, end: 1 }], source: { duration: 2.2, lufs: -20, truePeakDb: -3 } });
    const narration = (ids: string[], more = {}) => ({ version: 1, language: "vi", voice: { provider: "p", name: "n", usage: "Test" }, lines: ids.map(line), ...more });
    const p = setup({ "brief.json": { ...BRIEF, narration: "voice", music: "yes" }, "index.ts": "./narration.json" });
    const audio = () => reportProject(p.studio, "demo").steps.find((s) => s.id === "audio")!;
    const messages = () => reportProject(p.studio, "demo").issues.map((i) => `${i.level} ${i.message}`).join("\n");
    expect(audio()).toMatchObject({ state: "open", note: "not recorded: one, two, three" });

    p.write("narration.json", narration(["one", "two", "three"]));
    expect(messages()).toContain("error assets/voice/one.mp3 does not exist");
    mkdirSync(path.join(p.dir, "assets/voice"), { recursive: true });
    for (const f of ["one.mp3", "two.mp3", "three.mp3", "metadata.json"]) p.write(`assets/voice/${f}`, "x");
    expect(audio()).toMatchObject({ state: "open", note: "add the music to audio.json" });

    p.write("audio.json", { version: 1, tracks: [{ id: "theme", kind: "music", file: "voice/one.mp3", source: { duration: 60, lufs: -20, truePeakDb: -3 } }] });
    expect(messages()).toContain("does not pass audio.json to defineVideoProject()");
    p.write("index.ts", "./narration.json ./audio.json");
    expect(audio()).toMatchObject({ state: "done", note: "3 lines recorded, music" });

    p.write("narration.json", narration(["one", "two", "three"], { voice: undefined }));
    expect(audio()).toMatchObject({ state: "open" });
    expect(messages()).toContain("under which terms");
  });

  it("keeps the newest render of each quality and those a review cites", () => {
    const { record } = setup();
    const at = (id: string, day: string) => record("preview", { id, createdAt: `2026-12-${day}T00:00:00.000Z` });
    const kept = keepRenders({ renders: [at("a", "01"), at("b", "02"), at("c", "03")] }, ReviewsSchema.parse({ reviews: [{ ...REVIEW, render: "a" }] }));
    expect(kept.renders.map((r) => r.id)).toEqual(["a", "c"]);
  });
});

describe("template", () => {
  it("creates a project that has work to do and no errors, with the style version locked", () => {
    const root = mkdtempSync(path.join(tmpdir(), "workflow-new-"));
    mkdirSync(path.join(root, "projects/_template/scenes"), { recursive: true });
    for (const f of ["brief.json", "script.json", "storyboard.json", "resources.json", "narration.json", "audio.json", "index.ts", "scenes/Opening.tsx", "README.md"]) {
      writeFileSync(path.join(root, "projects/_template", f), readFileSync(path.join("projects/_template", f)));
    }
    writeFileSync(path.join(root, "projects/index.ts"), readFileSync("projects/index.ts"));
    const registry = StyleRegistry.from(healthyFixtures);
    createProject(root, registry, { id: "first-video", style: "test-neutral-base", durationSeconds: 60, title: "Video đầu tiên" });
    expect(loadProject(root, "first-video").project).toMatchObject({ projectId: "first-video", styleVersion: "1.1.0", title: "Video đầu tiên" });
    const library = { cards: [], registry, issues: [] };
    const report = reportProject({ root, library, fixtures: library }, "first-video");
    expect(report.issues.filter((i) => i.level === "error")).toEqual([]);
    expect(nextStep(report.steps)?.id).toBe("brief");
    expect(blockersFor(report.steps, "production").length).toBeGreaterThan(8);
    expect(readFileSync(path.join(root, "projects/first-video/index.ts"), "utf8")).toContain("Project-first-video-Main");
    expect(() => createProject(root, registry, { id: "first-video", style: "test-neutral-base", durationSeconds: 60 })).toThrow("already exists");
    expect(BriefSchema.safeParse({}).success).toBe(false);
  });

  it("adds a project to the list of installed projects", () => {
    const empty = 'import type { InstalledVideoProject } from "../core/workflow";\n\nexport const installedProjects: InstalledVideoProject[] = [];\n';
    const two = registerProject(registerProject(empty, "my-video"), "3-body-problem");
    expect(two).toContain('import myVideo from "./my-video";\nimport project3BodyProblem from "./3-body-problem";\n');
    expect(two).toContain("= [myVideo, project3BodyProblem];");
    expect(() => registerProject("export {};", "x")).toThrow("by hand");
  });
});
