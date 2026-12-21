# Shared 3D assets

Run these commands at the repository root after installing dependencies. Repeat
the sync after changing branches or updating tracked assets.

```sh
npm run assets:sync
npm run render -- Core-Asset-Demo --quality standard --frames 0-29 --out out/demo.mp4
```

The demo uses the committed model. Blender is only needed to rebuild it.
Set `STUDIO_BROWSER_EXECUTABLE` to your Chromium executable if using a local browser.

## Adding a model

1. Create `assets/shared/<id>/` using lowercase letters, digits and single hyphens.
   Commit the source and a [metadata file](../assets/shared/orbit-study/metadata.json)
   with the same id. Verify rights and credit the creator. The
   [version 1 schema](../core/assets/metadata.ts) expects metres, Y up and a
   self-contained GLB. Use a local Python, Blend or GLB source file.
2. Export the uncompressed model to `out/assets/<id>.glb`. Run only trusted
   Blender scripts. To rebuild the sample, run the following commands.

   ```sh
   blender -b --factory-startup --python-exit-code 1 -P assets/shared/orbit-study/generate.py
   npm run assets:compress -- orbit-study
   ```

3. Inspect the result after quantization and commit `model.glb` alongside its
   source. The compressor uses glTF Transform and Meshopt, decodes the result
   to verify a mesh exists and refreshes the public link.
4. Mount `<SharedModel id="orbit-study" />` inside `StudioCanvas`. The loader
   uses Three's bundled Meshopt decoder. Each mount clones the hierarchy and
   shares cached geometry and materials. Clone materials before changing them.
   For a custom loader use `assetUrl(id)` from `core/assets/SharedModel.tsx`.

The ignored directory `public/assets/shared/` is generated. Both trees must be
on the same filesystem. Editing a hard link in place changes the tracked file
too. Sync replaces links on rebuild. It does not prune deleted assets.

## Sample measurements

Blender 4.3.2 headless export on Linux produced 256,252 bytes. Meshopt reduced
that to 65,568 bytes (74.4% smaller). One local Node sync took 29.75 ms to read
and decode the model, excluding decoder initialization. This timing excludes
network and GPU upload. A 720×720 standard render using Chromium and swangle
took 14.1 s for 30 frames (2.12 fps), excluding bundling. Automated QA was
running concurrently. These figures describe this fixture on a shared 4-vCPU
machine. Re-measure on the target scene before setting a production budget.
