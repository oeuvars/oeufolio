"""Renders the window frame down the spine's right edge, for window.py, which runs it:

    blender -b --factory-startup -P studio/signal/window_render.py -- WORK

WORK holds spec.json, which window.py writes. The frame is a painted wooden window's right side, seen straight on: the
glazing bead against the glass, the sash stile, a reveal, and the casing standing proud of the wall, each a profile
swept down the window, in CSS px (one Blender unit to the px). It stands under the copy stand's light (studio/desk's
stage, as every rendered thing on the site is lit), on a shadow catcher past it, which is the page the frame stands
over, so the render is the frame and the shadow it leaves there, over nothing. Its paint's brush marks and wear are
noise wrapped round the length it repeats over, so the picture repeats down the spine without a seam.
"""

import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Quaternion

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "desk"))
import stage  # noqa: E402

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)

work = sys.argv[sys.argv.index("--") + 1]
spec = json.load(open(os.path.join(work, "spec.json")))
scene = bpy.context.scene
LENGTH = spec["length"]


def mesh(name, verts, faces):
    shape = bpy.data.meshes.new(name)
    shape.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    shape.update()
    obj = bpy.data.objects.new(name, shape)
    scene.collection.objects.link(obj)
    return obj


def swept(name, profile, smooth=True):
    """A profile, (x, z) points across the frame from the glass outward, swept down the window from y 0 to -LENGTH,
    with margin rows above and below so its ends never show."""
    ys = (spec["margin"], -LENGTH - spec["margin"])
    verts = [(x, y, z) for y in ys for x, z in profile]
    n = len(profile)
    # Wound so each face's normal points out of the frame, toward the camera.
    faces = [(n + i, n + i + 1, i + 1, i) for i in range(n - 1)]
    obj = mesh(name, verts, faces)
    for poly in obj.data.polygons:
        poly.use_smooth = smooth
    return obj


def arc(cx, cz, r, a0, a1, steps=8):
    return [(cx + r * math.cos(a), cz + r * math.sin(a)) for a in np.linspace(math.radians(a0), math.radians(a1), steps)]


# The profile, glass to wall: the bead's round, the stile's face with eased arrises, the reveal, the casing's bead and
# its flat, and its outer edge rounding down to the wall.
# Mostly flat faces, as painted joinery is, their arrises only eased.
bead = [(-1.0, 0.0), (0.0, 0.0)] + arc(1.0, 1.2, 1.0, 180, 90, 4) + [(2.2, 2.2)] + arc(2.2, 1.6, 0.6, 90, 0, 3) + [(2.8, 1.2)]
stile = [(3.0, 1.2)] + arc(3.5, 3.4, 0.5, 180, 90, 3) + [(9.5, 3.9)] + arc(9.5, 3.4, 0.5, 90, 0, 3) + [(10.0, 1.0)]
reveal = [(10.4, 1.0), (11.6, 1.0)]
casing = [(11.8, 1.0)] + arc(12.4, 5.2, 0.6, 180, 90, 3) + [(23.6, 5.8)] + arc(23.6, 5.0, 0.8, 90, 0, 4) + [(24.4, 0.6), (24.8, 0.0), (26.0, 0.0)]
frame = swept("frame", bead + stile + reveal + casing)


def periodic(nodes, links, scale_x, scale_y):
    """Object coordinates with y wrapped round a circle as long as the window repeats over, so noise fed with them
    repeats down it exactly; x and z as they are, scaled."""
    coord = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], split.inputs["Vector"])
    angle = nodes.new("ShaderNodeMath")
    angle.operation = "MULTIPLY"
    angle.inputs[1].default_value = 2 * math.pi / LENGTH
    links.new(split.outputs["Y"], angle.inputs[0])
    radius = LENGTH / (2 * math.pi) * scale_y
    cos, sin = nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMath")
    cos.operation, sin.operation = "COSINE", "SINE"
    links.new(angle.outputs[0], cos.inputs[0])
    links.new(angle.outputs[0], sin.inputs[0])
    cr, sr, xs = nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMath"), nodes.new("ShaderNodeMath")
    for node, source, k in ((cr, cos, radius), (sr, sin, radius), (xs, split, scale_x)):
        node.operation = "MULTIPLY"
        node.inputs[1].default_value = k
        links.new(source.outputs[0] if source is not split else split.outputs["X"], node.inputs[0])
    joined = nodes.new("ShaderNodeCombineXYZ")
    links.new(xs.outputs[0], joined.inputs["X"])
    links.new(cr.outputs[0], joined.inputs["Y"])
    links.new(sr.outputs[0], joined.inputs["Z"])
    return joined.outputs["Vector"]


def paint():
    """Old satin paint on wood, a warm white: faint brush marks down the length, and a little dirt in patches. A
    gloss would mirror the room's one bright box down every round face under the straight-on camera, like chrome."""
    material = bpy.data.materials.new("paint")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.7
    # Brush marks: noise stretched down the length.
    strokes = nodes.new("ShaderNodeTexNoise")
    strokes.inputs["Scale"].default_value = 1.0
    strokes.inputs["Detail"].default_value = 6
    links.new(periodic(nodes, links, 1.6, 0.05), strokes.inputs["Vector"])
    # Blotches of wear and dirt, larger and round.
    wear = nodes.new("ShaderNodeTexNoise")
    wear.inputs["Scale"].default_value = 0.06
    wear.inputs["Detail"].default_value = 4
    links.new(periodic(nodes, links, 1.0, 1.0), wear.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (*spec["paint"], 1)
    ramp.color_ramp.elements[1].position = 0.95
    ramp.color_ramp.elements[1].color = (*spec["dirty"], 1)
    links.new(wear.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.08
    bump.inputs["Distance"].default_value = 0.4
    links.new(strokes.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.62
    rough.inputs["To Max"].default_value = 0.85
    links.new(wear.outputs["Fac"], rough.inputs["Value"])
    links.new(rough.outputs["Result"], shader.inputs["Roughness"])
    return material


frame.data.materials.append(paint())

# The page past the frame, which only catches its shadow.
wall = mesh("wall", [(12.0, 4000, 0), (4000, 4000, 0), (4000, -4000, 0), (12.0, -4000, 0)], [(0, 1, 2, 3)])
wall.is_shadow_catcher = True

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type == "METAL"
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = spec["samples"]
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "16"
scene.render.resolution_percentage = 100

# The copy stand's room, as every rendered thing on the site has it.
world = bpy.data.worlds.new("room")
scene.world = world
world.use_nodes = True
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
nodes["Background"].inputs["Strength"].default_value = spec["light"]

x0, x1 = spec["frame"]
camera_data = bpy.data.cameras.new("front")
camera_data.type = "ORTHO"
camera_data.clip_end = 1000
camera_data.ortho_scale = max(x1 - x0, LENGTH)
camera = bpy.data.objects.new("front", camera_data)
camera.location = ((x0 + x1) / 2, -LENGTH / 2, 300)
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.resolution_x = round((x1 - x0) * spec["density"])
scene.render.resolution_y = round(LENGTH * spec["density"])
scene.render.filepath = os.path.join(work, "window.png")
bpy.ops.render.render(write_still=True)
