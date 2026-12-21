/**
 * Node-only: static check that every asset referenced with staticFile("…") exists in public/.
 * Dynamic references (template strings with ${…}, variables) cannot be resolved statically and are
 * reported as info so they can be checked by a render instead.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import type { QaIssue } from "../types";

const SOURCE_EXT = /\.(tsx?|jsx?|mdx?)$/;
const STATIC_FILE_RE = /staticFile\(\s*(["'`])([^"'`]*)\1\s*\)/g;
const DYNAMIC_RE = /staticFile\(\s*(?!["'`][^"'`$]*["'`]\s*\))[^)]*\)/g;

function listSources(dir: string, out: string[] = []): string[] {
  if (!existsSync(dir)) return out;
  for (const name of readdirSync(dir)) {
    // Fixtures may reference missing files on purpose (QA self-test); scan them only when passed as a root.
    if (name === "node_modules" || name === "__fixtures__" || name.startsWith(".")) continue;
    const p = path.join(dir, name);
    if (statSync(p).isDirectory()) listSources(p, out);
    else if (SOURCE_EXT.test(name)) out.push(p);
  }
  return out;
}

const REGEX_PRECEDERS = new Set("(,=:[!&|?{};+-*%<>~^".split(""));

/**
 * Marks which characters of a JS/TS source are code (1) as opposed to comments, string, template
 * and regex literal contents (0). A small lexer, not a parser: regex literals are recognised by the
 * preceding character, which covers normal code. Used so that comments, messages and docs that
 * mention staticFile() are not mistaken for references.
 */
export function codeMask(source: string): Uint8Array {
  const mask = new Uint8Array(source.length);
  // Template literal nesting: a "template" frame is inside `…`, an "expr" frame inside ${…}.
  const stack: { kind: "template" | "expr"; depth: number }[] = [];
  let last = "";
  let i = 0;
  const n = source.length;
  while (i < n) {
    const c = source[i]!;
    const top = stack[stack.length - 1];
    if (top?.kind === "template") {
      if (c === "\\") i += 2;
      else if (c === "`") {
        stack.pop();
        last = "a";
        i++;
      } else if (c === "$" && source[i + 1] === "{") {
        stack.push({ kind: "expr", depth: 0 });
        last = "{";
        i += 2;
      } else i++;
      continue;
    }
    if (c === "/" && source[i + 1] === "/") {
      while (i < n && source[i] !== "\n") i++;
      continue;
    }
    if (c === "/" && source[i + 1] === "*") {
      const end = source.indexOf("*/", i + 2);
      i = end === -1 ? n : end + 2;
      continue;
    }
    if (c === '"' || c === "'") {
      i++;
      while (i < n && source[i] !== c && source[i] !== "\n") i += source[i] === "\\" ? 2 : 1;
      i++;
      last = "a";
      continue;
    }
    if (c === "`") {
      stack.push({ kind: "template", depth: 0 });
      i++;
      continue;
    }
    if (c === "/" && (last === "" || REGEX_PRECEDERS.has(last))) {
      let inClass = false;
      i++;
      while (i < n && source[i] !== "\n") {
        const r = source[i]!;
        if (r === "\\") i += 2;
        else {
          if (r === "[") inClass = true;
          else if (r === "]") inClass = false;
          else if (r === "/" && !inClass) break;
          i++;
        }
      }
      i++;
      last = "a";
      continue;
    }
    if (top?.kind === "expr") {
      if (c === "{") top.depth++;
      else if (c === "}") {
        if (top.depth === 0) {
          stack.pop();
          i++;
          continue;
        }
        top.depth--;
      }
    }
    mask[i] = 1;
    if (!/\s/.test(c)) last = c;
    i++;
  }
  return mask;
}

export interface AssetReference {
  file: string;
  line: number;
  asset: string;
  exists: boolean;
}

export function scanStaticAssets(roots: string[], publicDir = "public"): { references: AssetReference[]; issues: QaIssue[] } {
  const references: AssetReference[] = [];
  const issues: QaIssue[] = [];
  for (const file of roots.flatMap((r) => listSources(r))) {
    const text = readFileSync(file, "utf8");
    const mask = codeMask(text);
    const isCode = (m: RegExpMatchArray) => mask[m.index ?? 0] === 1;
    const lineOf = (index: number) => text.slice(0, index).split("\n").length;
    for (const m of text.matchAll(STATIC_FILE_RE)) {
      if (!isCode(m)) continue;
      const asset = m[2]!;
      if (m[1] === "`" && asset.includes("${")) continue;
      const exists = existsSync(path.join(publicDir, asset.replace(/^\//, "")));
      const ref = { file: path.relative(process.cwd(), file), line: lineOf(m.index ?? 0), asset, exists };
      references.push(ref);
      if (!exists) {
        issues.push({ check: "assets", severity: "error", message: `Missing asset "${asset}" referenced in ${ref.file}:${ref.line} (not found in ${publicDir}/).` });
      }
    }
    for (const m of text.matchAll(DYNAMIC_RE)) {
      if (!isCode(m)) continue;
      issues.push({
        check: "assets",
        severity: "info",
        message: `Dynamic staticFile() reference in ${path.relative(process.cwd(), file)}:${lineOf(m.index ?? 0)} cannot be verified statically; a render will reveal a missing file.`,
      });
    }
  }
  return { references, issues };
}
