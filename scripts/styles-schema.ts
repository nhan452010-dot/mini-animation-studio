/** Writes the JSON Schema of style.json for editor validation: npm run styles:schema */
import { writeFileSync } from "node:fs";
import { z } from "zod";
import { StylePackManifestSchema } from "../core/style-registry/manifest-schema";

const schema = z.toJSONSchema(StylePackManifestSchema, { io: "input", unrepresentable: "any" });
const out = "core/style-registry/style-pack.schema.json";
writeFileSync(
  out,
  JSON.stringify({ title: "Style Pack manifest (style.json), spec v1", ...schema }, null, 2) + "\n",
);
console.log(`Wrote ${out}`);
