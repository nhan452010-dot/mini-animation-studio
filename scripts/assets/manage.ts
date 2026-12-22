import { NodeIO, type Material } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { meshopt } from "@gltf-transform/functions";
import { MeshoptDecoder, MeshoptEncoder } from "meshoptimizer";
import { renameSync, statSync, writeFileSync } from "node:fs";
import { assetInfo, sharedAssetIds, syncAssets } from "../../core/assets/node/library";

/** Untouched Principled BSDF: base colour 0.8 grey, no texture, not metallic. */
const isBlenderDefault = (m: Material) =>
  !m.getBaseColorTexture() && m.getMetallicFactor() === 0 && m.getBaseColorFactor().slice(0, 3).every(c => Math.abs(c - 0.8) < 0.001);

const root = process.cwd();
const [op, only] = process.argv.slice(2);
if (op !== "sync" && op !== "compress") throw new Error("Expected sync or compress");
if (op === "compress" && !only) throw new Error("Pass the asset id to compress");
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder,
});
const ids = only ? [only] : sharedAssetIds(root);
for (const id of ids) {
  const { file } = assetInfo(root, id);
  if (op === "compress") {
    const raw = `out/assets/${id}.glb`;
    const doc = await io.read(raw);
    await doc.transform(meshopt({ encoder: MeshoptEncoder }));
    const bytes = await io.writeBinary(doc);
    const decoded = await io.readBinary(bytes);
    if (!decoded.getRoot().listMeshes().length) throw new Error("Model has no meshes");
    const materials = decoded.getRoot().listMaterials();
    for (const m of materials) {
      console.log(id, "material", m.getName(), m.getBaseColorFactor().map(c => +c.toFixed(3)).join(" "),
        "metallic", +m.getMetallicFactor().toFixed(3), "roughness", +m.getRoughnessFactor().toFixed(3));
    }
    if (materials.length && materials.every(isBlenderDefault)) {
      console.warn(`WARNING ${id}: every material is Blender's default grey. Set colours on the Principled BSDF node; Blender 5 does not export viewport colours.`);
    }
    writeFileSync(file + ".tmp", bytes);
    renameSync(file + ".tmp", file);
    console.log(id, statSync(raw).size, "raw bytes ->", bytes.length, "compressed bytes");
  }
  const start = performance.now();
  const doc = await io.read(file);
  if (!doc.getRoot().listMeshes().length) throw new Error("Model has no meshes");
  console.log(id, "read and decode (ms)", (performance.now() - start).toFixed(2));
}
console.log(syncAssets(root).join("\n"));
