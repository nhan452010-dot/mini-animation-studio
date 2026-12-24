import semver from "semver";
import type { SoundIdentity } from "../audio/schema";
import { CORE_CAPABILITIES } from "../capabilities";
import { ENGINE_VERSION } from "../version";
import {
  RESOURCE_CATEGORIES,
  STYLE_PACK_SPEC_VERSION,
  StylePackManifestSchema,
  StyleSelectionSchema,
  type ResourceCategory,
  type ResourceEntry,
  type StylePackManifest,
  type StyleSelectionInput,
} from "./manifest-schema";
import {
  StyleRegistryError,
  type InstalledStylePack,
  type PackKey,
  type PackReport,
  type ResolvedResource,
  type ResolvedSelection,
  type StyleIssue,
  type StylePackDefinition,
  type StylePackResources,
} from "./types";

export interface StyleRegistryOptions {
  /** Core Engine version to check `engine` ranges against. Defaults to core/version.ts. */
  engineVersion?: string;
  /** Capabilities the engine provides. Defaults to core/capabilities.ts. */
  capabilities?: Iterable<string>;
}

export interface RegisterOptions {
  /**
   * Register from the manifest alone (Node tooling). Skips the declared-vs-implemented check,
   * because runtime resources are not loaded.
   */
  manifestOnly?: boolean;
}

export interface RegisterResult {
  ok: boolean;
  key?: PackKey;
  issues: StyleIssue[];
}

/** Statuses for which a declared resource must have a runtime implementation or a file. */
const MUST_EXIST: ReadonlySet<string> = new Set(["implemented", "validated", "production", "approved"]);

const keyOf = (m: Pick<StylePackManifest, "id" | "version">): PackKey => `${m.id}@${m.version}`;

/**
 * In-memory registry of installed Style Packs.
 *
 * It validates manifests, keeps several versions of the same style side by side, checks engine
 * and capability compatibility, resolves `extends` and `dependencies`, and resolves resources with
 * a fixed precedence: the pack itself, then its `extends` chain, then its dependencies in
 * declaration order. It never throws during registration; problems are reported as issues.
 */
export class StyleRegistry {
  readonly engineVersion: string;
  readonly capabilities: ReadonlySet<string>;
  private readonly packs = new Map<string, InstalledStylePack[]>();
  private readonly registrationIssues = new Map<PackKey, StyleIssue[]>();
  private readonly rejected: StyleIssue[] = [];

  constructor(options: StyleRegistryOptions = {}) {
    this.engineVersion = options.engineVersion ?? ENGINE_VERSION;
    this.capabilities = new Set(options.capabilities ?? CORE_CAPABILITIES);
  }

  static from(definitions: StylePackDefinition[], options?: StyleRegistryOptions & RegisterOptions) {
    const registry = new StyleRegistry(options);
    for (const d of definitions) registry.register(d, options);
    return registry;
  }

  // ---------------------------------------------------------------- registration

  register(definition: StylePackDefinition, options: RegisterOptions = {}): RegisterResult {
    const raw = definition.manifest as Record<string, unknown> | null | undefined;
    const label = typeof raw?.id === "string" ? String(raw.id) : "(unknown)";

    if (raw && typeof raw.specVersion === "number" && raw.specVersion !== STYLE_PACK_SPEC_VERSION) {
      const issue: StyleIssue = {
        level: "error",
        code: "SPEC_UNSUPPORTED",
        pack: label,
        message: `${label}: manifest specVersion ${raw.specVersion} is not supported by engine ${this.engineVersion} (supports ${STYLE_PACK_SPEC_VERSION}).`,
      };
      this.rejected.push(issue);
      return { ok: false, issues: [issue] };
    }

    const parsed = StylePackManifestSchema.safeParse(raw);
    if (!parsed.success) {
      const issues: StyleIssue[] = parsed.error.issues.map((i) => ({
        level: "error",
        code: "MANIFEST_INVALID",
        pack: label,
        path: i.path.map(String).join("."),
        message: `${label}: ${i.path.map(String).join(".") || "(root)"}: ${i.message}`,
      }));
      this.rejected.push(...issues);
      return { ok: false, issues };
    }

    const manifest = parsed.data;
    const key = keyOf(manifest);
    const versions = this.packs.get(manifest.id) ?? [];
    if (versions.some((p) => p.manifest.version === manifest.version)) {
      const issue: StyleIssue = {
        level: "error",
        code: "DUPLICATE_VERSION",
        pack: key,
        message: `${key} is registered twice; the second registration was ignored.`,
      };
      this.rejected.push(issue);
      return { ok: false, key, issues: [issue] };
    }

    const resources = definition.resources ?? {};
    const hasRuntime = !options.manifestOnly;
    const issues = hasRuntime ? checkImplementation(manifest, resources) : [];
    if (manifest.status === "deprecated") {
      issues.push({
        level: "warning",
        code: "PACK_DEPRECATED",
        pack: key,
        message: `${key} is deprecated.`,
      });
    }

    const installed: InstalledStylePack = {
      key,
      manifest,
      tokens: definition.tokens,
      resources,
      root: definition.root,
      hasRuntime,
    };
    versions.push(installed);
    versions.sort((a, b) => semver.rcompare(a.manifest.version, b.manifest.version));
    this.packs.set(manifest.id, versions);
    this.registrationIssues.set(key, issues);
    return { ok: !issues.some((i) => i.level === "error"), key, issues };
  }

  /** Issues for definitions that could not be registered at all (invalid manifest, duplicates). */
  get rejectedIssues(): readonly StyleIssue[] {
    return this.rejected;
  }

  // ---------------------------------------------------------------- lookup

  /** All installed packs, newest version first within each id, ids sorted alphabetically. */
  list(): InstalledStylePack[] {
    return [...this.packs.keys()].sort().flatMap((id) => this.packs.get(id) ?? []);
  }

  versions(id: string): string[] {
    return (this.packs.get(id) ?? []).map((p) => p.manifest.version);
  }

  has(id: string, range = "*"): boolean {
    return this.find(id, range) !== undefined;
  }

  /** Highest installed version of `id` that satisfies `range` (prereleases included). */
  find(id: string, range = "*"): InstalledStylePack | undefined {
    const versions = this.packs.get(id);
    if (!versions) return undefined;
    return versions.find((p) => semver.satisfies(p.manifest.version, range, { includePrerelease: true }));
  }

  /** Like find(), but throws a StyleRegistryError that names what is installed. */
  resolve(id: string, range = "*"): InstalledStylePack {
    const pack = this.find(id, range);
    if (pack) return pack;
    const installed = this.versions(id);
    if (installed.length === 0) {
      throw new StyleRegistryError("STYLE_NOT_INSTALLED", `Style "${id}" is not installed.`);
    }
    throw new StyleRegistryError(
      "VERSION_NOT_SATISFIED",
      `Style "${id}" has no version matching "${range}" (installed: ${installed.join(", ")}).`,
    );
  }

  // ---------------------------------------------------------------- compatibility

  /**
   * Full check of one pack: registration issues, engine range, required capabilities, and the
   * `extends` / `dependencies` graph (missing packs and cycles). Dependencies are checked too.
   */
  check(id: string, range = "*"): PackReport {
    const root = this.resolve(id, range);
    const issues: StyleIssue[] = [];
    const loadOrder: PackKey[] = [];
    const visiting = new Set<PackKey>();
    const done = new Set<PackKey>();

    const visit = (pack: InstalledStylePack, trail: PackKey[]) => {
      if (done.has(pack.key)) return;
      if (visiting.has(pack.key)) {
        issues.push({
          level: "error",
          code: "DEPENDENCY_CYCLE",
          pack: pack.key,
          message: `Dependency cycle: ${[...trail, pack.key].join(" -> ")}.`,
        });
        return;
      }
      visiting.add(pack.key);
      issues.push(...(this.registrationIssues.get(pack.key) ?? []));
      issues.push(...this.checkEnvironment(pack.manifest));

      for (const edge of edgesOf(pack.manifest)) {
        const target = this.find(edge.id, edge.range);
        if (!target) {
          const installed = this.versions(edge.id);
          issues.push({
            level: "error",
            code: edge.kind === "extends" ? "EXTENDS_MISSING" : "DEPENDENCY_MISSING",
            pack: pack.key,
            path: edge.kind === "extends" ? "extends" : `dependencies.${edge.id}`,
            message:
              `${pack.key} ${edge.kind === "extends" ? "extends" : "depends on"} ${edge.id}@${edge.range}, ` +
              (installed.length ? `but only ${installed.join(", ")} is installed.` : "which is not installed."),
          });
          continue;
        }
        visit(target, [...trail, pack.key]);
      }
      visiting.delete(pack.key);
      done.add(pack.key);
      loadOrder.push(pack.key);
    };

    visit(root, []);
    const unique = dedupeIssues(issues);
    return { pack: root.key, ok: !unique.some((i) => i.level === "error"), issues: unique, loadOrder };
  }

  /** check() for every installed pack, plus packs that were rejected at registration. */
  checkAll(): { ok: boolean; reports: PackReport[]; rejected: StyleIssue[] } {
    const reports = this.list().map((p) => this.check(p.manifest.id, p.manifest.version));
    const ok = this.rejected.length === 0 && reports.every((r) => r.ok);
    return { ok, reports, rejected: [...this.rejected] };
  }

  private checkEnvironment(manifest: StylePackManifest): StyleIssue[] {
    const issues: StyleIssue[] = [];
    const key = keyOf(manifest);
    if (!semver.satisfies(this.engineVersion, manifest.engine, { includePrerelease: true })) {
      issues.push({
        level: "error",
        code: "ENGINE_INCOMPATIBLE",
        pack: key,
        path: "engine",
        message: `${key} needs engine ${manifest.engine}; this engine is ${this.engineVersion}.`,
      });
    }
    for (const cap of manifest.requires.capabilities) {
      if (!this.capabilities.has(cap)) {
        issues.push({
          level: "error",
          code: "CAPABILITY_MISSING",
          pack: key,
          path: "requires.capabilities",
          message: `${key} requires capability "${cap}", which the engine does not provide.`,
        });
      }
    }
    return issues;
  }

  // ---------------------------------------------------------------- resources

  /** Packs searched for resources of `pack`, in precedence order (pack, extends chain, dependencies). */
  searchOrder(pack: InstalledStylePack): InstalledStylePack[] {
    const order: InstalledStylePack[] = [];
    const seen = new Set<PackKey>();
    const walk = (p: InstalledStylePack) => {
      if (seen.has(p.key)) return;
      seen.add(p.key);
      order.push(p);
      const ext = p.manifest.extends;
      if (ext) {
        const parent = this.find(ext.id, ext.version);
        if (parent) walk(parent);
      }
    };
    walk(pack);
    // Dependencies after the whole extends chain, so overrides always win over shared libraries.
    const chain = [...order];
    for (const p of chain) {
      for (const [depId, range] of Object.entries(p.manifest.dependencies)) {
        const dep = this.find(depId, range);
        if (dep) walk(dep);
      }
    }
    return order;
  }

  resolveResource<T = unknown>(
    pack: InstalledStylePack | string,
    category: ResourceCategory,
    id: string,
  ): ResolvedResource<T> {
    const start = typeof pack === "string" ? this.resolve(pack) : pack;
    const searched: PackKey[] = [];
    for (const candidate of this.searchOrder(start)) {
      searched.push(candidate.key);
      const impl = candidate.resources[category];
      if (!impl || !Object.prototype.hasOwnProperty.call(impl, id)) continue;
      const entry = candidate.manifest.provides[category].find((e) => e.id === id);
      const warnings: StyleIssue[] = [];
      if (entry?.status === "deprecated") {
        warnings.push({
          level: "warning",
          code: "RESOURCE_DEPRECATED",
          pack: candidate.key,
          message:
            `${category}/${id} from ${candidate.key} is deprecated` +
            (entry.replacedBy ? `; use ${category}/${entry.replacedBy}.` : "."),
        });
      }
      return {
        value: impl[id] as T,
        category,
        id,
        from: candidate.key,
        searched,
        status: entry?.status ?? "undeclared",
        warnings,
      };
    }
    throw new StyleRegistryError(
      "RESOURCE_NOT_FOUND",
      `${category}/${id} is not provided by ${start.key} or anything it extends or depends on (searched ${searched.join(", ")}).`,
    );
  }

  /** Every resource of a category visible from `pack`, with the pack that wins for each id. */
  listResources(pack: InstalledStylePack | string, category: ResourceCategory) {
    const start = typeof pack === "string" ? this.resolve(pack) : pack;
    const out = new Map<string, { id: string; from: PackKey; entry?: ResourceEntry; implemented: boolean }>();
    for (const candidate of this.searchOrder(start)) {
      const impl = candidate.resources[category] ?? {};
      const ids = new Set([
        ...candidate.manifest.provides[category].map((e) => e.id),
        ...Object.keys(impl),
      ]);
      for (const id of ids) {
        if (out.has(id)) continue;
        out.set(id, {
          id,
          from: candidate.key,
          entry: candidate.manifest.provides[category].find((e) => e.id === id),
          implemented: Object.prototype.hasOwnProperty.call(impl, id),
        });
      }
    }
    return [...out.values()].sort((a, b) => a.id.localeCompare(b.id));
  }

  /** `pack`, its parent, its grandparent… */
  private lineage(pack: InstalledStylePack | string): InstalledStylePack[] {
    const chain: InstalledStylePack[] = [];
    let current: InstalledStylePack | undefined = typeof pack === "string" ? this.resolve(pack) : pack;
    while (current && !chain.includes(current)) {
      chain.push(current);
      const ext: StylePackManifest["extends"] = current.manifest.extends;
      current = ext ? this.find(ext.id, ext.version) : undefined;
    }
    return chain;
  }

  /**
   * Sound identity of `pack`: its own, or that of the nearest pack it extends. undefined when nobody decided
   * one; the studio then uses NEUTRAL_SOUND. `from` owns the files that `cues` names.
   */
  resolveSound(pack: InstalledStylePack | string): { identity: SoundIdentity; from: string } | undefined {
    const owner = this.lineage(pack).find((p) => p.manifest.sound);
    return owner && { identity: owner.manifest.sound!, from: owner.manifest.id };
  }

  /** Design tokens of `pack` deep-merged over the tokens of its `extends` chain. */
  resolveTokens<T = unknown>(pack: InstalledStylePack | string): T {
    return this.lineage(pack).reverse().reduce<unknown>((acc, p) => deepMerge(acc, p.tokens), undefined) as T;
  }

  // ---------------------------------------------------------------- project / scene selection

  /**
   * Resolves a video project's style selection: primary style (version-locked when exact),
   * secondary styles, mutual mixability, and a full check() of every selected pack.
   * Throws only when the selection is malformed or a style cannot be found at all.
   */
  resolveSelection(input: StyleSelectionInput): ResolvedSelection {
    const parsed = StyleSelectionSchema.safeParse(input);
    if (!parsed.success) {
      throw new StyleRegistryError(
        "SELECTION_INVALID",
        `Invalid style selection: ${parsed.error.issues.map((i) => `${i.path.join(".")}: ${i.message}`).join("; ")}`,
      );
    }
    const sel = parsed.data;
    const issues: StyleIssue[] = [];
    const primary = this.resolve(sel.primaryStyle, sel.styleVersion);
    const locked = semver.valid(sel.styleVersion) !== null;
    if (!locked) {
      issues.push({
        level: "warning",
        code: "VERSION_NOT_LOCKED",
        pack: primary.key,
        message: `styleVersion "${sel.styleVersion}" is a range; resolved to ${primary.manifest.version}. Pin an exact version for reproducible renders.`,
      });
    }

    const secondary: InstalledStylePack[] = [];
    for (const s of sel.secondaryStyles) {
      if (s.id === primary.manifest.id) {
        issues.push({
          level: "error",
          code: "SELECTION_INVALID",
          pack: primary.key,
          message: `"${s.id}" is both the primary and a secondary style.`,
        });
        continue;
      }
      secondary.push(this.resolve(s.id, s.version));
    }

    const all = [primary, ...secondary];
    for (let i = 0; i < all.length; i++) {
      for (let j = i + 1; j < all.length; j++) {
        const a = all[i]!;
        const b = all[j]!;
        if (!allowsMix(a.manifest, b.manifest.id) || !allowsMix(b.manifest, a.manifest.id)) {
          issues.push({
            level: "error",
            code: "STYLE_NOT_MIXABLE",
            pack: a.key,
            message: `${a.key} and ${b.key} are not declared mixable (both packs must list each other, or "*", in mixableWith).`,
          });
        }
      }
    }
    for (const p of all) issues.push(...this.check(p.manifest.id, p.manifest.version).issues);
    return { primary, secondary, locked, issues: dedupeIssues(issues) };
  }

  /** Style for one scene: the primary style unless the scene names a declared secondary style. */
  resolveSceneStyle(selection: ResolvedSelection, sceneStyleId?: string): InstalledStylePack {
    if (!sceneStyleId || sceneStyleId === selection.primary.manifest.id) return selection.primary;
    const match = selection.secondary.find((p) => p.manifest.id === sceneStyleId);
    if (match) return match;
    throw new StyleRegistryError(
      "SCENE_STYLE_NOT_DECLARED",
      `Scene style "${sceneStyleId}" is not the project's primary style or one of its secondaryStyles.`,
    );
  }
}

// ------------------------------------------------------------------ helpers

function edgesOf(m: StylePackManifest) {
  const edges: { kind: "extends" | "dependency"; id: string; range: string }[] = [];
  if (m.extends) edges.push({ kind: "extends", id: m.extends.id, range: m.extends.version });
  for (const [id, range] of Object.entries(m.dependencies)) edges.push({ kind: "dependency", id, range });
  return edges;
}

function allowsMix(m: StylePackManifest, otherId: string) {
  return m.mixableWith.includes("*") || m.mixableWith.includes(otherId);
}

function checkImplementation(manifest: StylePackManifest, resources: StylePackResources): StyleIssue[] {
  const issues: StyleIssue[] = [];
  const key = keyOf(manifest);
  for (const category of RESOURCE_CATEGORIES) {
    const declared = manifest.provides[category];
    const impl = resources[category] ?? {};
    declared.forEach((entry, index) => {
      if (Object.prototype.hasOwnProperty.call(impl, entry.id) || entry.file) return;
      if (entry.status === "research" || entry.status === "deprecated") return;
      issues.push({
        level: MUST_EXIST.has(entry.status) ? "error" : "warning",
        code: "RESOURCE_NOT_IMPLEMENTED",
        pack: key,
        path: `provides.${category}[${index}]`,
        message: `${key}: ${category}/${entry.id} is declared "${entry.status}" but has no runtime implementation or file.`,
      });
    });
    for (const id of Object.keys(impl)) {
      if (!declared.some((e) => e.id === id)) {
        issues.push({
          level: "warning",
          code: "RESOURCE_UNDECLARED",
          pack: key,
          path: `provides.${category}`,
          message: `${key}: ${category}/${id} is implemented but not declared in style.json.`,
        });
      }
    }
  }
  return issues;
}

function dedupeIssues(issues: StyleIssue[]): StyleIssue[] {
  const seen = new Set<string>();
  return issues.filter((i) => {
    const k = `${i.level}|${i.code}|${i.pack}|${i.path}|${i.message}`;
    if (seen.has(k)) return false;
    seen.add(k);
    return true;
  });
}

const isPlainObject = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v) && Object.getPrototypeOf(v) === Object.prototype;

/** Deep merge for plain JSON-like objects. Arrays and non-objects in `override` replace `base`. */
export function deepMerge(base: unknown, override: unknown): unknown {
  if (override === undefined) return base;
  if (!isPlainObject(base) || !isPlainObject(override)) return override;
  const out: Record<string, unknown> = { ...base };
  for (const [k, v] of Object.entries(override)) out[k] = deepMerge(base[k], v);
  return out;
}
