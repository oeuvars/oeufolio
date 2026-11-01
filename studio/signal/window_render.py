"""Renders the window the spine is, for window.py, which runs it:

    blender -b --factory-startup -P studio/signal/window_render.py -- WORK

WORK holds spec.json, which window.py writes. A tall painted window set in a plastered wall, seen from the room: the
casing round it standing proud of the wall, the opening lined back to a sash, its glass, and at its foot the stool
standing out over an apron, all in CSS px (one Blender unit to the px) for a spine `width` wide and `length` tall. The
camera stands square to the window at `distance`, a little perspective, so the head's soffit and the stool's top show
as they do in a photograph of a window. The room's light is the copy stand's (studio/desk's stage), and daylight
comes in through the glass from outside and falls on the stool and the reveals.

The glass is left out: the window is transparent there, and the page lays the view under it. The paint's marks repeat every `period` px down, so the window's middle can be repeated
without a seam.
"""

import json
import math
import os
import sys

import bpy
from mathutils import Quaternion

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "desk"))
import stage  # noqa: E402

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)

work = sys.argv[sys.argv.index("--") + 1]
spec = json.load(open(os.path.join(work, "spec.json")))
scene = bpy.context.scene
W, L, P = spec["width"], spec["length"], spec["period"]
d = spec["dims"]


def box(name, x0, x1, y0, y1, z0, z1, material, bevel=0.6):
    """A box between the given x, y (down the window, negative) and z (toward the room), its arrises eased."""
    bpy.ops.mesh.primitive_cube_add()
    obj = bpy.context.active_object
    obj.name = name
    obj.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    obj.scale = (abs(x1 - x0) / 2, abs(y1 - y0) / 2, abs(z1 - z0) / 2)
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        mod = obj.modifiers.new("ease", "BEVEL")
        mod.width = bevel
        mod.segments = 3
        mod.harden_normals = True
    bpy.ops.object.shade_smooth()
    obj.data.materials.append(material)
    return obj


def periodic(nodes, links, scale_x, scale_y):
    """Object coordinates with y wrapped round a circle P long, so noise fed with them repeats down every P px."""
    coord = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], split.inputs["Vector"])

    def math_node(op, a, b=None):
        node = nodes.new("ShaderNodeMath")
        node.operation = op
        links.new(a, node.inputs[0])
        if b is not None:
            node.inputs[1].default_value = b
        return node.outputs[0]

    angle = math_node("MULTIPLY", split.outputs["Y"], 2 * math.pi / P)
    radius = P / (2 * math.pi) * scale_y
    joined = nodes.new("ShaderNodeCombineXYZ")
    links.new(math_node("MULTIPLY", split.outputs["X"], scale_x), joined.inputs["X"])
    links.new(math_node("MULTIPLY", math_node("COSINE", angle), radius), joined.inputs["Y"])
    links.new(math_node("MULTIPLY", math_node("SINE", angle), radius), joined.inputs["Z"])
    return joined.outputs["Vector"]


def painted(name, colour, dirty, roughness, marks, grain_scale):
    """Paint: its colour with a little dirt in patches, brush marks (or the plaster's tooth) in its bump."""
    material = bpy.data.materials.new(name)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    patches = nodes.new("ShaderNodeTexNoise")
    patches.inputs["Scale"].default_value = 0.05
    patches.inputs["Detail"].default_value = 4
    links.new(periodic(nodes, links, 1.0, 1.0), patches.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = (*colour, 1)
    ramp.color_ramp.elements[1].position = 0.95
    ramp.color_ramp.elements[1].color = (*dirty, 1)
    links.new(patches.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value = roughness
    tooth = nodes.new("ShaderNodeTexNoise")
    tooth.inputs["Scale"].default_value = 1.0
    tooth.inputs["Detail"].default_value = 8
    links.new(periodic(nodes, links, grain_scale[0], grain_scale[1]), tooth.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = marks
    bump.inputs["Distance"].default_value = 0.3
    links.new(tooth.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


wood = painted("joinery", spec["paint"], spec["dirty"], 0.5, 0.06, (1.5, 0.04))
wall_paint = painted("wall", spec["wall"], spec["wall_dirty"], 0.85, 0.25, (0.6, 0.6))

m, cw, depth, liner, stile, top_rail, bottom_rail = (d[k] for k in ("margin", "casing", "depth", "liner", "stile", "top_rail", "bottom_rail"))
apron, stool, horn, stool_out = d["apron"], d["stool"], d["horn"], d["stool_out"]
inner = m + cw  # where the opening begins, from each side and from the top
foot = L - m - apron - stool  # the stool's top, down from the window's top
sash_z = -depth + 4

# The wall round the opening, plastered.
box("wall-left", -2, inner, 2, -L - 2, -1, 0, wall_paint, 0)
box("wall-right", W - inner, W + 2, 2, -L - 2, -1, 0, wall_paint, 0)
box("wall-top", -2, W + 2, 2, -inner, -1, 0, wall_paint, 0)
box("wall-foot", -2, W + 2, -foot, -L - 2, -1, 0, wall_paint, 0)
# The opening's lining, back from the wall to the sash: its two sides and its head.
box("reveal-left", inner - 1, inner + liner, -inner + 1, -foot, -depth, 0.5, wood)
box("reveal-right", W - inner - liner, W - inner + 1, -inner + 1, -foot, -depth, 0.5, wood)
box("reveal-head", inner - 1, W - inner + 1, -inner + 1, -inner - liner, -depth, 0.5, wood)
# The casing: its sides, and its head a little wider and thicker, butted over them, as farmhouse trim is.
box("casing-left", m, m + cw, -m - cw, -foot + 0.5, 0, 4.0, wood, 0.9)
box("casing-right", W - m - cw, W - m, -m - cw, -foot + 0.5, 0, 4.0, wood, 0.9)
box("casing-head", m - 2, W - m + 2, -m + 1, -m - cw - 2, 0, 5.5, wood, 1.0)
box("casing-head-cap", m - 3, W - m + 3, -m + 2, -m - 1, 0, 7.0, wood, 0.8)
# The sash, set back in the opening: its stiles and rails. Its glass, seen from a room by day, shows the view and next to
# no reflection, so it is left out: the page lays the view in its place.
glass_x0, glass_x1 = inner + liner + stile, W - inner - liner - stile
glass_y0, glass_y1 = -inner - liner - top_rail, -foot + bottom_rail
box("stile-left", inner + liner, glass_x0, -inner - liner, -foot, sash_z - 3, sash_z, wood)
box("stile-right", glass_x1, W - inner - liner, -inner - liner, -foot, sash_z - 3, sash_z, wood)
box("rail-top", glass_x0 - 0.5, glass_x1 + 0.5, -inner - liner, glass_y0, sash_z - 3, sash_z - 0.4, wood)
box("rail-bottom", glass_x0 - 0.5, glass_x1 + 0.5, glass_y1, -foot, sash_z - 3, sash_z - 0.4, wood)
# The stool, the board the window stands on, out past the casing with horns either side, and the apron under it.
box("stool", m - horn, W - m + horn, -foot, -foot - stool, -depth, stool_out, wood, 1.0)
box("apron", m, W - m, -foot - stool, -L + m, 0, 3.5, wood, 0.8)

# Daylight outside, in through the glass: a wide soft panel behind the window, unseen.
bpy.ops.object.light_add(type="AREA", location=(W / 2, -L * 0.35, -400))
day = bpy.context.active_object
day.data.shape = "RECTANGLE"
day.data.size, day.data.size_y = W * 6, L * 1.4
day.data.energy = spec["daylight"]
day.data.color = (1.0, 0.97, 0.92)
day.rotation_euler = (math.radians(-12), 0, 0)
day.visible_camera = False

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "METAL"
prefs.get_devices()
for device in prefs.devices:
    device.use = device.type == "METAL"
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = spec["samples"]
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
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

# Square to the window, its picture plane the wall's face, exactly W across and L down.
distance = spec["distance"]
camera_data = bpy.data.cameras.new("room")
camera_data.sensor_fit = "HORIZONTAL"
camera_data.angle = 2 * math.atan(W / 2 / distance)
camera_data.clip_end = 5000
camera = bpy.data.objects.new("room", camera_data)
camera.location = (W / 2, -L / 2, distance)
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.resolution_x = round(W * spec["density"])
scene.render.resolution_y = round(L * spec["density"])
scene.render.filepath = os.path.join(work, "window.png")
bpy.ops.render.render(write_still=True)
