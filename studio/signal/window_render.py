"""Renders the window the spine is, for window.py, which runs it:

    blender -b --factory-startup -P studio/signal/window_render.py -- WORK

WORK holds spec.json, which window.py writes. A tall painted window seen from the room: the
casing round it, the opening lined back to a sash, its glass in a moulded bead, and at its foot the stool standing out
over an apron, all in CSS px (one Blender unit to the px) for a spine `width` wide and `length` tall. The
camera stands square to the window at `distance`, a little perspective, so the head's soffit and the stool's top show
as they do in a photograph of a window. The room's light is the copy stand's (studio/desk's stage), and daylight
comes in through the glass from outside and falls on the stool and the reveals.

The window lies over the page past it: what is under it is left transparent but for the shadow it casts there, and its
glass only a faint haze, so the page lays the view under it and the page past the spine shows at its edge. The
paint's marks and its wood's grain repeat every `period` px down, so the window's middle can be repeated without a seam.
"""

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Quaternion

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "desk"))
import stage  # noqa: E402

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
for material in list(bpy.data.materials):
    bpy.data.materials.remove(material)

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


def grain_coords(nodes, links, along):
    """Coordinates for a board's grain, run `along` its length: a board standing down the window wraps its y round
    the period, as the paint's patches do, so its grain repeats with them; a board across it runs it along x."""
    if along == "y":
        return periodic(nodes, links, 1.0, 1.0)
    coord = nodes.new("ShaderNodeTexCoord")
    split = nodes.new("ShaderNodeSeparateXYZ")
    links.new(coord.outputs["Object"], split.inputs["Vector"])
    joined = nodes.new("ShaderNodeCombineXYZ")
    links.new(split.outputs["Y"], joined.inputs["X"])
    links.new(split.outputs["X"], joined.inputs["Y"])
    links.new(split.outputs["Z"], joined.inputs["Z"])
    return joined.outputs["Vector"]


def painted(name, colour, dirty, along, beaded=False):
    """Old paint, eggshell, on pine: its colour with a little dirt in patches, the brush's strokes dragged along the board
    in its sheen and its surface, and the wood's grain only just showing up through its coats. A beaded moulding's run
    of beads, `beaded`, is cut into its surface every BEAD_PITCH px along it."""
    material = bpy.data.materials.new(name)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = nodes["Principled BSDF"]
    coords = grain_coords(nodes, links, along)
    patches = nodes.new("ShaderNodeTexNoise")
    patches.inputs["Scale"].default_value = 0.05
    patches.inputs["Detail"].default_value = 4
    links.new(periodic(nodes, links, 1.0, 1.0), patches.inputs["Vector"])
    grain = nodes.new("ShaderNodeTexWave")
    grain.wave_type = "BANDS"
    grain.bands_direction = "X"
    grain.inputs["Scale"].default_value = 0.11
    grain.inputs["Distortion"].default_value = 4.0
    grain.inputs["Detail"].default_value = 2
    links.new(coords, grain.inputs["Vector"])
    stretch = nodes.new("ShaderNodeMapping")
    stretch.inputs["Scale"].default_value = (2.4, 0.04, 0.04)
    links.new(coords, stretch.inputs["Vector"])
    brush = nodes.new("ShaderNodeTexNoise")
    brush.inputs["Scale"].default_value = 1.0
    brush.inputs["Detail"].default_value = 8
    brush.inputs["Roughness"].default_value = 0.6
    links.new(stretch.outputs["Vector"], brush.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[0].color = (*colour, 1)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (*dirty, 1)
    links.new(patches.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    sheen = nodes.new("ShaderNodeMapRange")
    sheen.inputs["To Min"].default_value = 0.55
    sheen.inputs["To Max"].default_value = 0.78
    links.new(brush.outputs["Fac"], sheen.inputs["Value"])
    links.new(sheen.outputs["Result"], shader.inputs["Roughness"])
    shader.inputs["Specular IOR Level"].default_value = 0.35
    ridges = nodes.new("ShaderNodeBump")
    ridges.inputs["Strength"].default_value = 0.12
    ridges.inputs["Distance"].default_value = 0.2
    links.new(grain.outputs["Fac"], ridges.inputs["Height"])
    strokes = nodes.new("ShaderNodeBump")
    strokes.inputs["Strength"].default_value = 0.3
    strokes.inputs["Distance"].default_value = 0.15
    links.new(brush.outputs["Fac"], strokes.inputs["Height"])
    links.new(ridges.outputs["Normal"], strokes.inputs["Normal"])
    last = strokes
    if beaded:
        # |sin| along the run: a bead every BEAD_PITCH px, pinched to a reel between. The pitch divides the period.
        coord = nodes.new("ShaderNodeTexCoord")
        split = nodes.new("ShaderNodeSeparateXYZ")
        links.new(coord.outputs["Object"], split.inputs["Vector"])
        phase = nodes.new("ShaderNodeMath")
        phase.operation = "MULTIPLY"
        links.new(split.outputs["Y" if along == "y" else "X"], phase.inputs[0])
        phase.inputs[1].default_value = math.pi / d["bead_pitch"]
        wave = nodes.new("ShaderNodeMath")
        wave.operation = "SINE"
        links.new(phase.outputs[0], wave.inputs[0])
        size = nodes.new("ShaderNodeMath")
        size.operation = "ABSOLUTE"
        links.new(wave.outputs[0], size.inputs[0])
        shape = nodes.new("ShaderNodeMath")
        shape.operation = "POWER"
        links.new(size.outputs[0], shape.inputs[0])
        shape.inputs[1].default_value = 0.5
        beads = nodes.new("ShaderNodeBump")
        beads.inputs["Strength"].default_value = 1.0
        beads.inputs["Distance"].default_value = 0.5
        links.new(shape.outputs[0], beads.inputs["Height"])
        links.new(strokes.outputs["Normal"], beads.inputs["Normal"])
        last = beads
    links.new(last.outputs["Normal"], shader.inputs["Normal"])
    return material


def arc(cx, cz, r, start, end, steps):
    """Points round a circle about (cx, cz), from `start` to `end` degrees."""
    return [(cx + r * math.cos(math.radians(start + (end - start) * i / steps)), cz + r * math.sin(math.radians(start + (end - start) * i / steps))) for i in range(steps + 1)]


def moulding(name, profile, beads, run, edge, inward, start, end, material, beaded):
    """A length of moulding: `profile`, (across, up) points from its outer edge over its face to its inner edge and down,
    run straight along `run` ("x" or "y") from `start` to `end`, its outer edge at `edge` across the run and its profile
    going `inward` (+1 or -1) from there. Its back is closed and its ends capped, so they show where they stand free.
    The profile's segments numbered in `beads` are its bead, cut in beads."""
    outline = [(profile[0][0], 0.0), *profile, (profile[-1][0], 0.0)]
    mesh = bpy.data.meshes.new(name)
    built = bmesh.new()

    def place(along, across, up):
        across = edge + inward * across
        return (across, along, up) if run == "y" else (along, across, up)

    rings = [[built.verts.new(place(at, a, u)) for a, u in outline] for at in (start, end)]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        face = built.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
        face.material_index = 1 if (i - 1) in beads else 0
        face.smooth = True
    for ring in rings:
        built.faces.new(ring).smooth = False
    bmesh.ops.recalc_face_normals(built, faces=built.faces[:])
    built.to_mesh(mesh)
    built.free()
    mesh.set_sharp_from_angle(angle=math.radians(40))
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(material)
    mesh.materials.append(beaded)
    return obj


def glass_material():
    """Window glass by day: no reflection to speak of, but the pane and the air past it lay a pale haze, the same all
    down it, over the view, so its darks lift a little and it sits back behind the sash."""
    material = bpy.data.materials.new("glass")
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.remove(nodes["Principled BSDF"])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    haze = nodes.new("ShaderNodeEmission")
    haze.inputs["Color"].default_value = (*spec["haze"], 1)
    mix = nodes.new("ShaderNodeMixShader")
    mix.inputs["Fac"].default_value = spec["haze_amount"]
    links.new(clear.outputs["BSDF"], mix.inputs[1])
    links.new(haze.outputs["Emission"], mix.inputs[2])
    links.new(mix.outputs["Shader"], nodes["Material Output"].inputs["Surface"])
    return material


upright = painted("joinery-upright", spec["paint"], spec["dirty"], "y")
across = painted("joinery-across", spec["paint"], spec["dirty"], "x")
upright_beads = painted("beads-upright", spec["paint"], spec["dirty"], "y", True)
across_beads = painted("beads-across", spec["paint"], spec["dirty"], "x", True)
caught = bpy.data.materials.new("caught")

cw, depth, liner, stile, top_rail, bottom_rail = (d[k] for k in ("casing", "depth", "liner", "stile", "top_rail", "bottom_rail"))
apron, stool, horn, stool_out, bead = d["apron"], d["stool"], d["horn"], d["stool_out"], d["bead"]
ml, mr, mt, mf = (d["margin"][k] for k in ("left", "right", "top", "foot"))
x0, x1 = ml + cw, W - mr - cw  # where the opening begins, from the left and right
top = mt + cw  # and from the top
foot = L - mf - apron - stool  # the stool's top, down from the window's top
sash_z = -depth + 4


def caster(name, *bounds):
    """What the window lies on, there only for the shadow the window casts on it: the page under it shows there."""
    obj = box(name, *bounds, caught, 0)
    obj.is_shadow_catcher = True
    return obj


# The page under the window, round its opening, `lift` px below the casing's back, as each sheet of the stack lies
# over the next: caught shadow only.
lift, spill = spec["lift"], spec["spill"]
caster("under-left", -40, x0, 40, -L - 40, -lift - 1, -lift)
caster("under-right", x1, W + spill + 40, 40, -L - 40, -lift - 1, -lift)
caster("under-top", -40, W + spill + 40, 40, -top, -lift - 1, -lift)
caster("under-foot", -40, W + spill + 40, -foot, -L - 40, -lift - 1, -lift)
# The opening's lining, back from the casing to the sash: its two sides and its head.
box("reveal-left", x0 - 1, x0 + liner, -top + 1, -foot, -depth, 0.5, upright)
box("reveal-right", x1 - liner, x1 + 1, -top + 1, -foot, -depth, 0.5, upright)
box("reveal-head", x0 - 1, x1 + 1, -top + 1, -top - liner, -depth, 0.5, across)
# The casing, moulded as the pin's is: down each side a bead along its outer edge, cut in beads, a quirk, its flat face,
# and a band stepped up along the opening, its edge rounded over. Over the sides its head, butted, as farmhouse trim
# is: a deeper board with a bead along its foot, and over that a cap with a rounded nose and a cove under it.
# Drawn for a casing 13 px wide, and scaled to the casing's width, its depth with it.
side = [*arc(1.2, 2.3, 1.2, 180, 0, 10), (2.6, 2.1), (2.9, 2.75), (9.1, 2.8), *arc(9.6, 2.8, 0.5, 180, 90, 4),
        (11.4, 3.3), *arc(11.4, 2.4, 0.9, 90, 0, 5), (12.6, 2.0), (13.0, 1.6)]
head = [(0.0, 4.9), *arc(0.6, 4.9, 0.6, 180, 90, 4), (13.4, 5.5), (13.7, 5.1), *arc(14.9, 4.6, 1.1, 150, -10, 10),
        (16.0, 4.0)]
cap = [(0.0, 6.0), *arc(1.0, 6.0, 1.0, 180, 90, 6), (1.8, 7.0), *arc(3.0, 7.0, 1.2, 180, 270, 6), (3.0, 5.6)]
k = cw / 13
side, head, cap = ([(a * k, u * k) for a, u in profile] for profile in (side, head, cap))
moulding("casing-left", side, range(0, 10), "y", ml, 1, -foot - 1, -mt - cw + 1, upright, upright_beads)
moulding("casing-right", side, range(0, 10), "y", W - mr, -1, -foot - 1, -mt - cw + 1, upright, upright_beads)
moulding("casing-head", head, range(8, 18), "x", -mt + 1, -1, ml - 2 * k, W - mr + 2 * k, across, across_beads)
moulding("casing-head-cap", cap, (), "x", -mt + 2 * k, -1, ml - 3 * k, W - mr + 3 * k, across, across_beads)
# The sash, set back in the opening: its stiles and rails, and round its glass a rounded bead, the glazing's moulding,
# standing off the sash, so the sash meets the view in a profile and not a cut. Its glass, seen from a room by day,
# shows the view and next to no reflection, so it is only a haze: the page lays the view under it. It runs into the
# sash's rebate, past the bead, so no gap opens at its edge.
glass_x0, glass_x1 = x0 + liner + stile, x1 - liner - stile
glass_y0, glass_y1 = -top - liner - top_rail, -foot + bottom_rail
box("stile-left", x0 + liner, glass_x0, -top - liner, -foot, sash_z - 3, sash_z, upright)
box("stile-right", glass_x1, x1 - liner, -top - liner, -foot, sash_z - 3, sash_z, upright)
box("rail-top", glass_x0 - 0.5, glass_x1 + 0.5, -top - liner, glass_y0, sash_z - 3, sash_z - 0.4, across)
box("rail-bottom", glass_x0 - 0.5, glass_x1 + 0.5, glass_y1, -foot, sash_z - 3, sash_z - 0.4, across)
box("bead-left", glass_x0 - bead, glass_x0, glass_y0, glass_y1, sash_z - 1, sash_z + bead, upright, bead * 0.7)
box("bead-right", glass_x1, glass_x1 + bead, glass_y0, glass_y1, sash_z - 1, sash_z + bead, upright, bead * 0.7)
box("bead-top", glass_x0 - bead, glass_x1 + bead, glass_y0 + bead, glass_y0, sash_z - 1.4, sash_z + bead - 0.4, across, bead * 0.7)
box("bead-foot", glass_x0 - bead, glass_x1 + bead, glass_y1, glass_y1 - bead, sash_z - 1.4, sash_z + bead - 0.4, across, bead * 0.7)
# The stool, the board the window stands on, out past the casing with horns either side, and the apron under it.
pane = box("glass", glass_x0 - 1, glass_x1 + 1, glass_y0 + 1, glass_y1 - 1, sash_z - 1.6, sash_z - 1.5, glass_material(), 0)
pane.visible_shadow = False
pane.visible_diffuse = False
pane.visible_glossy = False
box("stool", ml - horn, W - mr + horn, -foot, -foot - stool, -depth, stool_out, across, 2.6).modifiers["ease"].segments = 8
box("apron", ml, W - mr, -foot - stool, -L + mf, 0, 3.5, across, 0.8)

# Daylight outside, in through the glass: a wide soft panel behind the window, unseen.
bpy.ops.object.light_add(type="AREA", location=(W / 2, -L * 0.35, -400))
day = bpy.context.active_object
day.data.shape = "RECTANGLE"
day.data.size, day.data.size_y = W * 6, L * 1.4
day.data.energy = spec["daylight"]
# Light off a blue sky, cooler than the room's.
day.data.color = (0.88, 0.93, 1.0)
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
# A camera's roll-off, not a screen's clip, so the paint's lights and shades fall away as a photograph's do.
scene.view_settings.view_transform = "AgX"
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

# Square to the window, its picture plane the casing's back, L down.
distance = spec["distance"]
camera_data = bpy.data.cameras.new("room")
camera_data.sensor_fit = "HORIZONTAL"
# The picture runs `spill` px on past the window's right edge, for its shadow on the page there to fade out in; the
# camera stays square to the window, its frame shifted over.
camera_data.angle = 2 * math.atan((W + spill) / 2 / distance)
camera_data.shift_x = spill / 2 / (W + spill)
camera_data.clip_end = 5000
camera = bpy.data.objects.new("room", camera_data)
camera.location = (W / 2, -L / 2, distance)
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.resolution_x = round((W + spill) * spec["density"])
scene.render.resolution_y = round(L * spec["density"])
scene.render.filepath = os.path.join(work, "window.png")
bpy.ops.render.render(write_still=True)
