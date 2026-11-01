"""Renders the folded sheet the spine is, for sheet.py, which runs it:

    blender -b --factory-startup -P studio/signal/sheet_render.py -- WORK

WORK holds spec.json, which sheet.py writes, and lift.f32, the sheet's lift off the linen at each corner of a grid over
it, its columns at spec's xs, in CSS px (one Blender unit to the px), x across, y down (negative) and z up off the linen. Each square of the grid
is flat and shaded flat, so the folds are crisp creases. The
linen under it is there only for the shadow the sheet casts on it: the page shows its own linen there. Seen straight
down, without perspective, so the sheet's edge stands where the page lays the print's; lit by the copy stand's room
(studio/desk's stage) and a low, small sun, all the same at any height of the sheet, so its middle repeats.
"""

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "desk"))
import stage  # noqa: E402

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
for material in list(bpy.data.materials):
    bpy.data.materials.remove(material)

work = sys.argv[sys.argv.index("--") + 1]
spec = json.load(open(os.path.join(work, "spec.json")))
scene = bpy.context.scene
W, L, P, spill = spec["width"], spec["length"], spec["period"], spec["spill"]


def periodic(nodes, links, scale):
    """Object coordinates with y wrapped round a circle P long, so noise fed with them repeats down every P px."""
    coord = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], split.inputs["Vector"])

    def math_node(op, a, b):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        links.new(a, node.inputs[0])
        node.inputs[1].default_value = b
        return node.outputs[0]

    angle = math_node("MULTIPLY", split.outputs["Y"], 2 * math.pi / P)
    radius = P / (2 * math.pi) * scale
    joined = nodes.new("ShaderNodeCombineXYZ")
    links.new(math_node("MULTIPLY", split.outputs["X"], scale), joined.inputs["X"])
    cosine, sine = (nodes.new("ShaderNodeMath") for _ in range(2))
    cosine.operation, sine.operation = "COSINE", "SINE"
    links.new(angle, cosine.inputs[0])
    links.new(angle, sine.inputs[0])
    links.new(math_node("MULTIPLY", cosine.outputs[0], radius), joined.inputs["Y"])
    links.new(math_node("MULTIPLY", sine.outputs[0], radius), joined.inputs["Z"])
    return joined.outputs["Vector"]


# The paper: matte, with its fibres' tooth faintly in its surface.
paper = bpy.data.materials.new("paper")
nodes, links = paper.node_tree.nodes, paper.node_tree.links
shader = nodes["Principled BSDF"]
shader.inputs["Base Color"].default_value = (*spec["paper"], 1)
shader.inputs["Roughness"].default_value = 0.9
shader.inputs["Specular IOR Level"].default_value = 0.2
tooth = nodes.new("ShaderNodeTexNoise")
tooth.inputs["Scale"].default_value = 1.0
tooth.inputs["Detail"].default_value = 8
links.new(periodic(nodes, links, 0.9), tooth.inputs["Vector"])
bump = nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.08
bump.inputs["Distance"].default_value = 0.2
links.new(tooth.outputs["Fac"], bump.inputs["Height"])
links.new(bump.outputs["Normal"], shader.inputs["Normal"])

xs, (y0, y1, ny) = np.array(spec["xs"], dtype=np.float32), spec["ys"]
nx = len(xs)
lift = np.fromfile(os.path.join(work, "lift.f32"), dtype=np.float32).reshape(ny, nx)
x, y = np.meshgrid(xs, np.linspace(y0, y1, ny, dtype=np.float32))
corners = np.stack([x, -y, lift], axis=-1).reshape(-1, 3)
at = np.arange(nx * ny).reshape(ny, nx)
# Each square's corners round it anticlockwise seen from above, so it faces up off the linen.
squares = np.stack([at[:-1, :-1], at[1:, :-1], at[1:, 1:], at[:-1, 1:]], axis=-1).reshape(-1, 4)
mesh = bpy.data.meshes.new("sheet")
mesh.vertices.add(len(corners))
mesh.vertices.foreach_set("co", corners.ravel())
mesh.loops.add(squares.size)
mesh.loops.foreach_set("vertex_index", squares.ravel().astype(np.int32))
mesh.polygons.add(len(squares))
mesh.polygons.foreach_set("loop_start", np.arange(0, squares.size, 4, dtype=np.int32))
mesh.update(calc_edges=True)
mesh.validate()
mesh.materials.append(paper)
sheet = bpy.data.objects.new("sheet", mesh)
scene.collection.objects.link(sheet)
# Paper has a little thickness: it casts its shadow and shows no back.
thick = sheet.modifiers.new("thickness", "SOLIDIFY")
thick.thickness = 0.15
thick.offset = -1

# The linen under it, for its shadow only.
bpy.ops.mesh.primitive_plane_add(size=1, location=((W + spill) / 2, -L / 2, -0.05))
linen = bpy.context.active_object
linen.scale = (W + spill + 80, L + 80, 1)
linen.is_shadow_catcher = True

# The sun, low, from up and to the left of the screen, and small, so the shadows it casts are crisp.
bpy.ops.object.light_add(type="SUN")
sun = bpy.context.active_object
sun.data.energy = spec["sun"]
sun.data.angle = math.radians(spec["sun_angle"])
sun.rotation_euler = Vector(spec["sun_from"]).normalized().to_track_quat("Z", "Y").to_euler()

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type == "METAL"
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = spec["samples"]
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.render.film_transparent = True
# The paper's white is the print's white: kept as it is lit, not rolled off.
scene.view_settings.view_transform = "Standard"
scene.view_settings.exposure = spec["exposure"]
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "16"
scene.render.resolution_percentage = 100

# The copy stand's room, as every rendered thing on the site has it.
world = bpy.data.worlds.new("room")
scene.world = world
nodes, links = world.node_tree.nodes, world.node_tree.links
coord = nodes.new("ShaderNodeTexCoord")
turn = nodes.new("ShaderNodeMapping")
aim = stage.BOX_ON_STAND.rotation_difference(stage.BOX_IN_ROOM) @ Quaternion(stage.BOX_ON_STAND, stage.ROOM_ROLL)
turn.inputs["Rotation"].default_value = aim.to_euler()
room = nodes.new("ShaderNodeTexEnvironment")
room.image = bpy.data.images.load(os.path.join(stage.ASSETS, stage.ROOM))
links.new(coord.outputs["Generated"], turn.inputs["Vector"])
links.new(turn.outputs["Vector"], room.inputs["Vector"])
links.new(room.outputs["Color"], nodes["Background"].inputs["Color"])
nodes["Background"].inputs["Strength"].default_value = spec["room"]

# Straight down, without perspective, the spine and the spill past it across and L down.
camera_data = bpy.data.cameras.new("down")
camera_data.type = "ORTHO"
camera_data.sensor_fit = "HORIZONTAL"
camera_data.ortho_scale = W + spill
camera_data.clip_end = 1000
camera = bpy.data.objects.new("down", camera_data)
camera.location = ((W + spill) / 2, -L / 2, 200)
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.resolution_x = round((W + spill) * spec["density"])
scene.render.resolution_y = round(L * spec["density"])
scene.render.filepath = os.path.join(work, "sheet.png")
bpy.ops.render.render(write_still=True)
