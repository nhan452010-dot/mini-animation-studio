/**
 * Video projects (docs/PRODUCTION_WORKFLOW.md).
 *
 *   npm run project:new -- <id> --style <style-id> --duration 60 [--title "…"] [--format vertical-9x16]
 *   npm run project:check [-- <id>]            errors fail; unfinished work does not
 *   npm run project:status -- <id>             the sixteen steps and what to do next
 *   npm run project:render -- <id> [--quality preview|production] [--browsers 4] [--fresh]
 *                    [--share <folder>]           with other machines, through a folder they all see
 *                    [--share <folder> --helper]  on such a machine: renders its part and stops
 *   npm run project:approve -- <id> --gate storyboard|preview --by <owner> --quote "<their words>" [--link <url>]
 */
import path from "node:path";
import { parseArgs } from "node:util";
import type { FormatId } from "../core/render/formats";
import { createProject } from "../core/workflow/node/create";
import { listProjects, loadStudio, reportProject } from "../core/workflow/node/load";
import { helpRender, recordApproval, renderProject, type ProjectQuality } from "../core/workflow/node/render";
import { GATES, type Gate, type WorkflowIssue } from "../core/workflow/schemas";
import { nextStep, type StepState } from "../core/workflow/steps";

const root = process.cwd();
const { values, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    style: { type: "string" },
    duration: { type: "string" },
    title: { type: "string" },
    format: { type: "string" },
    fps: { type: "string" },
    language: { type: "string" },
    quality: { type: "string" },
    gate: { type: "string" },
    by: { type: "string" },
    quote: { type: "string" },
    link: { type: "string" },
    browsers: { type: "string" },
    share: { type: "string" },
    helper: { type: "boolean" },
    fresh: { type: "boolean" },
  },
});
const [command, id] = positionals;
const fail = (message: string): never => {
  console.error(message);
  process.exit(1);
};
const need = (value: string | undefined, what: string): string => value ?? fail(`Missing ${what}. See the top of scripts/project.ts.`);

const LEVEL: Record<WorkflowIssue["level"], string> = { error: "ERROR", warning: "warn ", todo: "todo " };
const MARK: Record<StepState, string> = { done: "[x]", "not-needed": "[-]", open: "[ ]", problem: "[!]", outdated: "[~]", waiting: "[?]" };

function check(ids: string[]) {
  const studio = loadStudio(root);
  let errors = 0;
  for (const p of ids) {
    const { data, issues, timeline, steps } = reportProject(studio, p);
    const done = steps.filter((s) => s.state === "done" || s.state === "not-needed").length;
    console.log(`${p}  [${data.project ? `${data.project.purpose}, ${data.project.status}` : "invalid"}]  ${done}/${steps.length} steps${timeline ? `, ${(timeline.durationInFrames / timeline.fps).toFixed(1)} s` : ""}`);
    for (const i of issues) console.log(`  ${LEVEL[i.level]} ${i.file}: ${i.message}`);
    errors += issues.filter((i) => i.level === "error").length;
  }
  console.log(ids.length ? `\n${errors ? `${errors} error(s).` : "No errors."}` : "No video projects yet.");
  process.exit(errors ? 1 : 0);
}

function status(p: string) {
  const { data, steps, issues } = reportProject(loadStudio(root), p);
  console.log(`${data.project?.title ?? p}  (projects/${p})\n`);
  steps.forEach((s, i) => console.log(`${MARK[s.state]} ${String(i + 1).padStart(2)}. ${s.title.padEnd(26)} ${s.state === "done" ? "" : `${s.state}: `}${s.note}`));
  const warnings = issues.filter((i) => i.level === "warning");
  if (warnings.length) console.log(`\nWarnings:\n${warnings.map((w) => `  ${w.file}: ${w.message}`).join("\n")}`);
  const next = nextStep(steps);
  console.log(`\n${next ? `Next: ${next.title}. ${next.note}` : "All steps are finished."}`);
}

const known = () => {
  const p = need(id, "project id");
  return listProjects(root).includes(p) ? p : fail(`No project "${p}". Existing: ${listProjects(root).join(", ") || "none"}.`);
};

try {
  switch (command) {
    case "new": {
      const dir = createProject(root, loadStudio(root).library.registry, {
        id: need(id, "project id"),
        style: need(values.style, "--style"),
        durationSeconds: Number(need(values.duration, "--duration (seconds)")),
        title: values.title,
        format: values.format as FormatId | undefined,
        fps: values.fps ? Number(values.fps) : undefined,
        language: values.language,
      });
      console.log(`Created ${path.relative(root, dir)}. Fill in brief.json first, then run: npm run project:status -- ${id}`);
      break;
    }
    case "check":
      check(id ? [known()] : listProjects(root));
      break;
    case "status":
      status(known());
      break;
    case "render": {
      const quality = values.quality ?? "preview";
      if (quality !== "preview" && quality !== "production") fail(`--quality is preview or production, not "${quality}". For other presets use npm run render.`);
      const options = { shared: values.share, browsers: values.browsers ? Number(values.browsers) : undefined, fresh: values.fresh };
      if (values.helper) {
        if (values.fresh) fail("--fresh belongs to the machine without --helper; start that one first.");
        const { segments } = await helpRender(loadStudio(root), known(), quality as ProjectQuality, { ...options, shared: need(values.share, "--share <folder>") });
        console.log(`${segments.rendered} segment(s) rendered here. The machine without --helper joins them.`);
        process.exit(0);
      }
      const result = await renderProject(loadStudio(root), known(), quality as ProjectQuality, options);
      for (const e of result.record.qa.errors) console.log(`  error: ${e}`);
      for (const w of result.record.qa.warnings) console.log(`  warning: ${w}`);
      console.log(result.summary);
      process.exit(result.record.qa.status === "fail" ? 1 : 0);
      break;
    }
    case "approve": {
      const gate = need(values.gate, "--gate") as Gate;
      if (!GATES.includes(gate)) fail(`--gate is one of ${GATES.join(", ")}.`);
      recordApproval(loadStudio(root), known(), { gate, by: need(values.by, "--by"), quote: need(values.quote, "--quote (the owner's own words)"), link: values.link, date: new Date().toISOString().slice(0, 10) });
      console.log(`Recorded: ${values.by} approved the ${gate} of ${id}.`);
      break;
    }
    default:
      fail("Commands: new, check, status, render, approve. See the top of scripts/project.ts.");
  }
} catch (error) {
  fail((error as Error).message);
}
