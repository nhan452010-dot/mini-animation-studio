import { NodeIO } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { meshopt } from "@gltf-transform/functions";
import { MeshoptDecoder, MeshoptEncoder } from "meshoptimizer";
import { readdirSync, renameSync, statSync, writeFileSync } from "node:fs";
import { assetInfo, publishModel } from "./library";

const root = process.cwd();
const [op, only] = process.argv.slice(2);
if (op !== "sync" && op !== "compress") throw new Error("Expected sync or compress");
if (op === "compress" && !only) throw new Error("Pass the asset id to compress");
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  "meshopt.encoder": MeshoptEncoder, "meshopt.decoder": MeshoptDecoder,
});
const ids = only ? [only] : readdirSync("assets/shared", {withFileTypes:true}).filter(d => d.isDirectory()).map(d => d.name);
for (const id of ids) {
  const { file } = assetInfo(root, id);
  if (op === "compress") {
    const raw = `out/assets/${id}.glb`;
    const doc = await io.read(raw);
    await doc.transform(meshopt({ encoder: MeshoptEncoder }));
    const bytes = await io.writeBinary(doc);
    const decoded = await io.readBinary(bytes);
    if (!decoded.getRoot().listMeshes().length) throw new Error("Model has no meshes");
    writeFileSync(file + ".tmp", bytes);
    renameSync(file + ".tmp", file);
    console.log(id, statSync(raw).size, "raw bytes ->", bytes.length, "compressed bytes");
  }
  const start = performance.now();
  const doc = await io.read(file);
  if (!doc.getRoot().listMeshes().length) throw new Error("Model has no meshes");
  console.log(id, "read and decode (ms)", (performance.now() - start).toFixed(2));
  console.log(publishModel(root, id));
}
