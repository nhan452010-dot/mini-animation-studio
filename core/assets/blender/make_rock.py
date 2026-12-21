"""Neutral procedural rock: displaced icosphere, used to validate LOD and instancing.

Deterministic: the displacement uses Blender's procedural noise with fixed parameters.
"""
import math
import os

import bpy

from common import apply_all_modifiers, base_manifest, export_glb, log, make_material, out_dir, render_preview, reset_scene, triangle_count, write_manifest

ASSET_ID = "neutral-rock"
PARAMS = {"subdivisions": 6, "radius": 0.5, "noiseScale": 0.55, "displaceStrength": 0.22, "detailStrength": 0.05, "squashZ": 0.7}


def build(root):
    reset_scene()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=PARAMS["subdivisions"], radius=PARAMS["radius"], location=(0, 0, 0))
    rock = bpy.context.active_object
    rock.name = ASSET_ID

    big = bpy.data.textures.new("rock-big", "CLOUDS")
    big.noise_scale = PARAMS["noiseScale"]
    big.noise_depth = 2
    m1 = rock.modifiers.new("big", "DISPLACE")
    m1.texture = big
    m1.strength = PARAMS["displaceStrength"]
    m1.mid_level = 0.5

    small = bpy.data.textures.new("rock-small", "VORONOI")
    small.noise_scale = 0.12
    m2 = rock.modifiers.new("detail", "DISPLACE")
    m2.texture = small
    m2.strength = PARAMS["detailStrength"]
    apply_all_modifiers(rock)

    rock.scale = (1.0, 0.85, PARAMS["squashZ"])
    bpy.ops.object.transform_apply(scale=True)
    # Rest on the ground: lowest vertex at z = 0.
    min_z = min(v.co.z for v in rock.data.vertices)
    for v in rock.data.vertices:
        v.co.z -= min_z
    bpy.ops.object.shade_smooth()
    rock.data.materials.append(make_material("rock-grey", (0.55, 0.56, 0.58, 1), 0.92))

    folder = out_dir(root, ASSET_ID)
    glb = os.path.join(folder, "rock.glb")
    size = export_glb(glb, [rock])
    tris = triangle_count(rock)
    dims = list(rock.dimensions)
    log(ASSET_ID, "tris", tris, "bytes", size)
    render_preview(os.path.join(folder, "preview.png"), target=(0, 0, dims[2] * 0.45), distance=2.2)

    m = base_manifest(ASSET_ID, "Neutral rock", "model", "Displaced icosphere rock for LOD, optimization and instancing tests.", "core/assets/blender/make_rock.py", PARAMS)
    m["files"] = [{"path": "rock.glb", "role": "main", "bytes": size}]
    # Blender Z-up -> glTF Y-up: (x, y, z) dimensions become (x, z, y).
    m["technical"] = {"format": "glb", "triangles": tris, "maxTriangles": 120000, "maxBytes": 8_000_000, "boundingBox": [round(dims[0], 4), round(dims[2], 4), round(dims[1], 4)], "units": "meters", "upAxis": "Y"}
    m["tags"] += ["rock", "lod-source"]
    write_manifest(folder, m)
    return folder
