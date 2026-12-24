import { staticFile } from "remotion";
import { assetPath, publicAssetDir } from "./metadata";

/** URL of a published file of a shared asset. */
export const assetUrl = (id: string, file = "model.glb") => staticFile(`${publicAssetDir("shared", undefined, id)}/${assetPath.parse(file)}`);

/** URL of a published file of a Style Pack's own asset. */
export const styleAssetUrl = (styleId: string, id: string, file: string) => staticFile(`${publicAssetDir("style", styleId, id)}/${assetPath.parse(file)}`);

/** Splits "<asset id>/<file>", the form project data files use. */
const splitPath = (path: string): [id: string, file: string] => {
  const [id, ...file] = assetPath.parse(path).split("/");
  if (!file.length) throw new Error(`Asset path "${path}" must look like "<asset id>/<file>".`);
  return [id!, file.join("/")];
};

/** URL of a published project file, e.g. projectAssetUrl("my-video", "narration/line-01.mp3"). */
export const projectAssetUrl = (projectId: string, path: string) => {
  const [id, file] = splitPath(path);
  return staticFile(`${publicAssetDir("project", projectId, id)}/${file}`);
};
/** The same for a shared asset and for an asset of a Style Pack. */
export const sharedAssetUrl = (path: string) => assetUrl(...splitPath(path));
export const stylePackAssetUrl = (styleId: string, path: string) => styleAssetUrl(styleId, ...splitPath(path));
