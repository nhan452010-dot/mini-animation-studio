import { z } from "zod";

export const assetId = z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/);
export const assetMetadata = z.strictObject({
  version: z.literal(1),
  id: assetId,
  name: z.string().trim().min(1),
  creator: z.string().trim().min(1),
  license: z.string().trim().min(1),
  source: z.string().regex(/^[a-zA-Z0-9_-]+\.(blend|py|glb)$/),
  file: z.literal("model.glb"),
  units: z.literal("m"),
  up: z.literal("Y"),
  tags: z.array(assetId),
});
export type AssetMetadata = z.infer<typeof assetMetadata>;
