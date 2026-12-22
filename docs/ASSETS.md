# Assets

An asset is a folder with a `metadata.json` (format 2) and its files: a model, texture, sound, font, image,
video or data. Rules for finding and promoting assets are in [RESOURCE_LIBRARY.md](RESOURCE_LIBRARY.md).

| Scope | Folder | Who may use it | Address in a composition |
|---|---|---|---|
| `shared` | `assets/shared/<id>/` | Any style and project | `assetUrl("<id>")` |
| `style` | `styles/<pack>/assets/<id>/` | Projects that select the pack | `styleAssetUrl("<pack>", "<id>/<file>")` |
| `project` | `projects/<project>/assets/<id>/` | That project only | `projectAssetUrl("<project>", "<id>/<file>")` |

The helpers are in `core/assets/urls.ts`. Scope says where an asset may be used; `status` says how far it is
trusted (`experimental` → `candidate` → `approved`, or `deprecated`). They are independent.

Every bundle (`npm run render`, `qa`, `project:render`…) and every Remotion CLI command, including
`npm run studio`, first copies the assets into the generated folders under `public/`, so a fresh clone works
and an asset updated by git is picked up. Files of deleted assets are removed there. Files with the role
`source` or `preview` stay in the repository. `npm run assets:sync` does the same by hand; use it to refresh a
Studio session that is already open. One invalid asset folder stops every render with an error that names it.

## Metadata

The [schema](../core/assets/metadata.ts) explains every field; the
[orbit study](../assets/shared/orbit-study/metadata.json) is an example. Points that are easy to miss:

- `source.kind` says how the asset came to be. AI-generated and third-party assets must say where they come
  from (`source.origin`).
- `rights.license` and `rights.commercialUse` are required. Do not guess: an asset with unclear rights stays
  out of the repository.
- `status: "approved"` needs a `review`, the right to commercial use and, for anything visible, a preview
  image. An agent never approves an asset with an artistic look on its own.
- Models use metres, Y up, and exactly one file with the role `main`.
- `npm run library:check` validates all assets, their dependencies and files nobody declared.

Not covered yet: texture compression (KTX2), automatic levels of detail, rigged characters with clips.

## Adding a model

1. Create `assets/shared/<id>/` using lowercase letters, digits and single hyphens. Commit the source and the
   `metadata.json` with the same id. Verify rights and credit the creator.
2. Export the uncompressed model to `out/assets/<id>.glb`. Set colours on the Principled
   BSDF node: Blender 5 exports grey for viewport colours (`diffuse_color`), without an
   error. Run only trusted Blender scripts. To rebuild the sample, run the following commands.

   ```sh
   blender -b --factory-startup --python-exit-code 1 -P assets/shared/orbit-study/generate.py
   npm run assets:compress -- orbit-study
   ```

3. Inspect the result after quantization and commit `model.glb` alongside its
   source. The compressor uses glTF Transform and Meshopt, decodes the result
   to verify a mesh exists, lists the materials (with a warning when all of them are
   Blender's default grey) and refreshes the public link.
4. Mount `<SharedModel id="orbit-study" />` inside `StudioCanvas`. The loader
   uses Three's bundled Meshopt decoder. Each mount clones the hierarchy and
   shares cached geometry and materials. Clone materials before changing them.

To see the sample (Blender is only needed to rebuild it):

```sh
npm run render -- Core-Asset-Demo --quality standard --frames 0-29 --out out/demo.mp4
```

The generated folders use hard links, or copies where the filesystem has no hard links. Editing a hard link in
place changes the tracked file too.

## Sample measurements

Blender 4.3.2 headless export on Linux produced 256,252 bytes. Meshopt reduced
that to 65,568 bytes (74.4% smaller). Rebuilding with Blender 4.3.0 and 5.3.1 gives the
same colours, metalness and roughness (about 64,200 bytes). One local Node sync took 29.75 ms to read
and decode the model, excluding decoder initialization. This timing excludes
network and GPU upload. A 720×720 standard render using Chromium and swangle
took 14.1 s for 30 frames (2.12 fps), excluding bundling. Automated QA was
running concurrently; without other work the same clip took 2.7 s (11.08 fps). These figures describe this fixture on a shared 4-vCPU
machine. Re-measure on the target scene before setting a production budget.
