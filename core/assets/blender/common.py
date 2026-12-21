"""Shared helpers for deterministic, headless asset generation with Blender (bpy).

Run with a Python that has the official `bpy` wheel (Blender as a Python module), e.g.
    python3.13 -m venv .venv-bpy && .venv-bpy/bin/pip install bpy==5.3.1
    .venv-bpy/bin/python core/assets/blender/build_all.py --out assets/shared

Conventions: meters, +Y up in glTF (Blender +Z up is converted by the exporter),
no randomness without an explicit seed, Cycles CPU for previews (EEVEE needs a GPU/EGL).
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

BLENDER_VERSION = bpy.app.version_string


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 30
    return scene


def make_material(name, color=(0.62, 0.64, 0.67, 1.0), roughness=0.8, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


def select_only(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply_all_modifiers(obj):
    select_only(obj)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)


def triangle_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def export_glb(path, selection=None, animations=False):
    """Exports the selection (or the whole scene) as an uncompressed GLB.

    Compression is a separate, measurable step done with gltf-transform: the bpy wheel
    ships without the Draco / meshopt exporter bridges.
    """
    if selection is not None:
        bpy.ops.object.select_all(action="DESELECT")
        for o in selection:
            o.select_set(True)
    kwargs = dict(
        filepath=path,
        export_format="GLB",
        use_selection=selection is not None,
        export_apply=True,
        export_yup=True,
        export_animations=animations,
        export_cameras=False,
        export_lights=False,
    )
    if animations:
        kwargs.update(export_animation_mode="ACTIONS", export_force_sampling=True, export_frame_step=1)
    bpy.ops.export_scene.gltf(**kwargs)
    return os.path.getsize(path)


def render_preview(path, target=(0, 0, 0.5), distance=3.0, size=512, samples=32, elevation_deg=18, azimuth_deg=35):
    """Neutral grey studio preview rendered with Cycles CPU (fixed seed => reproducible)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.seed = 0
    scene.cycles.use_denoising = False
    scene.render.resolution_x = size
    scene.render.resolution_y = size
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("preview-world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.16, 0.17, 0.19, 1)
    scene.world = world

    cam_data = bpy.data.cameras.new("preview-cam")
    cam_data.lens = 50
    cam = bpy.data.objects.new("preview-cam", cam_data)
    scene.collection.objects.link(cam)
    el, az = math.radians(elevation_deg), math.radians(azimuth_deg)
    tx, ty, tz = target
    cam.location = (
        tx + distance * math.cos(el) * math.sin(az),
        ty - distance * math.cos(el) * math.cos(az),
        tz + distance * math.sin(el),
    )
    cam.rotation_euler = (Vector((tx, ty, tz)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    key = bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN"))
    key.data.energy = 3.0
    key.rotation_euler = (math.radians(50), 0, math.radians(30))
    scene.collection.objects.link(key)
    fill = bpy.data.objects.new("fill", bpy.data.lights.new("fill", "SUN"))
    fill.data.energy = 0.8
    fill.rotation_euler = (math.radians(70), 0, math.radians(-140))
    scene.collection.objects.link(fill)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "preview-floor"
    floor.data.materials.append(make_material("floor", (0.3, 0.31, 0.33, 1), 1.0))

    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in (cam, key, fill, floor):
        bpy.data.objects.remove(o, do_unlink=True)


def write_manifest(folder, manifest):
    with open(os.path.join(folder, "asset.json"), "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")


def base_manifest(asset_id, name, asset_type, description, script, parameters):
    return {
        "schema": 1,
        "id": asset_id,
        "name": name,
        "description": description,
        "type": asset_type,
        "version": "0.1.0",
        "scope": "shared",
        "status": "experimental",
        "source": {
            "kind": "procedural",
            "tool": script,
            "toolVersion": f"Blender {BLENDER_VERSION} (bpy)",
            "parameters": parameters,
            "author": "Mini Animation Studio asset pipeline",
        },
        "rights": {
            "license": "proprietary-studio",
            "commercialUse": True,
            "attributionRequired": False,
            "restrictions": "Generated in-house from code; contains no third-party content.",
        },
        "compatibleStyles": ["*"],
        "dependencies": [],
        "files": [],
        "preview": "preview.png",
        "tags": ["neutral", "test-fixture"],
    }


def out_dir(root, asset_id):
    folder = os.path.join(root, asset_id)
    os.makedirs(folder, exist_ok=True)
    return folder


def log(*args):
    print("[assets]", *args, file=sys.stderr)
