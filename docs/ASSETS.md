# Shared 3D assets

Run this command at the repository root after installing dependencies.

```sh
npm run render -- Core-Asset-Demo --quality standard --frames 0-29 --out out/demo.mp4
```

Every bundle (`npm run render`, `qa`, `benchmark`…) and every Remotion CLI command, including
`npm run studio`, first publishes the models to `public/assets/shared/`, so a fresh clone
works and a model updated by git is picked up. `npm run assets:sync` does the same by hand
and also decodes each model. Use it to refresh a Studio session that is already open.

The demo uses the committed model. Blender is only needed to rebuild it.
Set `STUDIO_BROWSER_EXECUTABLE` to your Chromium executable if using a local browser.

## Adding a model

1. Create `assets/shared/<id>/` using lowercase letters, digits and single hyphens.
   Commit the source and a [metadata file](../assets/shared/orbit-study/metadata.json)
   with the same id. Verify rights and credit the creator. The
   [version 1 schema](../core/assets/metadata.ts) expects metres, Y up and a
   self-contained GLB. Use a local Python, Blend or GLB source file.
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
   For a custom loader use `assetUrl(id)` from `core/assets/SharedModel.tsx`.

The ignored directory `public/assets/shared/` is generated with hard links, or with
copies where the filesystem has no hard links. Editing a hard link in place changes the
tracked file too. Sync replaces links on rebuild. It does not prune deleted assets.
One invalid asset folder stops every render with an error that names it.

## Sample measurements

Blender 4.3.2 headless export on Linux produced 256,252 bytes. Meshopt reduced
that to 65,568 bytes (74.4% smaller). Rebuilding with Blender 4.3.0 and 5.3.1 gives the
same colours, metalness and roughness (about 64,200 bytes). One local Node sync took 29.75 ms to read
and decode the model, excluding decoder initialization. This timing excludes
network and GPU upload. A 720×720 standard render using Chromium and swangle
took 14.1 s for 30 frames (2.12 fps), excluding bundling. Automated QA was
running concurrently; without other work the same clip took 2.7 s (11.08 fps). These figures describe this fixture on a shared 4-vCPU
machine. Re-measure on the target scene before setting a production budget.
