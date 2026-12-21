"""Build the original instrument fixture in Blender, in metres."""
from math import pi
from pathlib import Path
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)


def finish(name, color, metal):
    obj = bpy.context.object
    obj.name = name
    material = bpy.data.materials.new(name)
    # The glTF exporter reads the shader node. Viewport colours are not exported by Blender 5.
    if material.node_tree is None:  # Blender 5 always creates the node tree
        material.use_nodes = True
    shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = 0.32
    obj.data.materials.append(material)
    bpy.ops.object.shade_smooth()


for index, angle in enumerate((0, pi / 3, -pi / 3)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1 + index * 0.16, minor_radius=0.034,
        major_segments=96, minor_segments=12, rotation=(1.1, angle, angle / 2))
    finish(f"Ring {index}", (0.96, 0.46, 0.12), 0.45)

bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.56)
finish("Core", (0.03, 0.5, 0.65), 0.15)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.13, location=(1, 0, 0))
finish("Moon", (0.93, 0.77, 0.51), 0.1)
output = Path(__file__).resolve().parents[3] / "out/assets/orbit-study.glb"
output.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(output), export_format="GLB", export_yup=True)
