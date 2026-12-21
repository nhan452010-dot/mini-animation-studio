"""Neutral crate with a texture baked from a procedural material (Cycles bake).

Validates UV unwrapping, texture baking and texture compression variants.
"""
import os

import bpy

from common import base_manifest, export_glb, log, out_dir, render_preview, reset_scene, select_only, triangle_count, write_manifest

ASSET_ID = "neutral-crate"
PARAMS = {"size": 0.8, "bevel": 0.03, "textureSize": 1024, "bakeSamples": 16}


def procedural_material():
    mat = bpy.data.materials.new("crate-procedural")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 3.0
    brick.inputs["Color1"].default_value = (0.58, 0.59, 0.61, 1)
    brick.inputs["Color2"].default_value = (0.47, 0.48, 0.5, 1)
    brick.inputs["Mortar"].default_value = (0.22, 0.23, 0.25, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.35
    nt.links.new(coord.outputs["UV"], brick.inputs["Vector"])
    nt.links.new(coord.outputs["UV"], noise.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], mix.inputs["A"])
    nt.links.new(noise.outputs["Color"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    return mat


def build(root):
    scene = reset_scene()
    s = PARAMS["size"]
    bpy.ops.mesh.primitive_cube_add(size=s, location=(0, 0, s / 2))
    crate = bpy.context.active_object
    crate.name = ASSET_ID
    bev = crate.modifiers.new("bevel", "BEVEL")
    bev.width = PARAMS["bevel"]
    bev.segments = 3
    select_only(crate)
    bpy.ops.object.modifier_apply(modifier="bevel")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_auto_smooth()

    mat = procedural_material()
    crate.data.materials.append(mat)
    size = PARAMS["textureSize"]
    img = bpy.data.images.new("crate-basecolor", size, size)
    tex_node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    mat.node_tree.nodes.active = tex_node

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = PARAMS["bakeSamples"]
    scene.cycles.seed = 0
    select_only(crate)
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=8)

    folder = out_dir(root, ASSET_ID)
    tex_path = os.path.join(folder, "crate_basecolor.png")
    img.filepath_raw = tex_path
    img.file_format = "PNG"
    img.save()

    # Replace the procedural graph by the baked texture so the export is engine-independent.
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    for link in list(bsdf.inputs["Base Color"].links):
        nt.links.remove(link)
    nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])

    glb = os.path.join(folder, "crate.glb")
    gsize = export_glb(glb, [crate])
    tris = triangle_count(crate)
    log(ASSET_ID, "tris", tris, "bytes", gsize)
    render_preview(os.path.join(folder, "preview.png"), target=(0, 0, s * 0.45), distance=2.6)

    m = base_manifest(ASSET_ID, "Neutral crate", "model", "Bevelled crate with a 1024 px base-color texture baked from a procedural material.", "core/assets/blender/make_crate.py", PARAMS)
    m["files"] = [
        {"path": "crate.glb", "role": "main", "bytes": gsize},
        {"path": "crate_basecolor.png", "role": "texture", "bytes": os.path.getsize(tex_path)},
    ]
    m["technical"] = {"format": "glb", "triangles": tris, "maxTriangles": 5000, "maxBytes": 4_000_000, "maxTextureSize": 2048, "boundingBox": [s, s, s], "units": "meters", "upAxis": "Y"}
    m["tags"] += ["crate", "baked-texture"]
    write_manifest(folder, m)
    return folder
