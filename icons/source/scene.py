"""One render of the folders, for Blender:   blender -b --factory-startup -P scene.py -- NAME file.png

    small-16 ... small-48   the empty folder in each colour, drawn for that size: 4 across, 16 render pixels to one icon pixel, 4 icon pixels clear around each
    large-1, large-2        ten finished icons each, 5 across, 1024 pixels wide in cells of 1280

A folder is two panels. The front one steps up where the tab behind steps down, a pale ledge runs through between them,
and a light behind the ledge washes up the back panel. The marks are cut through the front, and the same light stands behind them."""
import bpy, math, os, sys
from mathutils import Vector
import numpy as np
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # no __pycache__ among the sources
import shapes as S
from colours import COLOURS, DYE, ICONS

# Every size has its own proportions, so that all edges sit on whole pixels: pixels to one unit; rows above the middle for
# the top of the tab, the shoulder, the ledge right and left, and the foot; how many rows the ledge is thick;
# how round the corners are; how far the step moves left to make room for the mark.
# The large one is laid out at 256, where 128, 96 and 64 fall on whole pixels too.
FIT = {256: (120, 104, 80, 40, 16, -104, 8, 1, 0),
       48: (23, 20, 15, 8, 4, -19, 2, 1, 0), 40: (19, 16, 12, 6, 3, -16, 1, 1, 0), 32: (15, 14, 11, 7, 4, -13, 1, 1.05, -.04),
       24: (11, 10, 8, 5, 3, -10, 1, 1.05, -.05), 20: (10, 9, 7, 4, 2, -9, 1, 1.05, -.05), 16: (8, 7, 5, 3, 2, -8, 1, 1.1, -.05)}
TILT = math.radians(18); COS, SIN = math.cos(TILT), math.sin(TILT)  # the camera looks down on the folder by this much
BACK, LEDGE = .16, .03  # how far behind the middle the back panel and the ledge stand
MARK = -.296            # the height of a mark's middle: leaves 8 percent of the width clear below it
TURN = .31              # outlines are filled at an odd angle, because Blender's fill trips over exactly level edges

# ---------- colour and material ----------
def linear(h): return tuple(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)))
def rgba(c): return (*(linear(c) if isinstance(c, str) else c), 1)

def muted(pale, glow, back, keep=.64):
    """The pale colour walked towards the light, and on towards the panel, until it keeps only this much of its brightness."""
    mix = lambda a, b, k: "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - k) + int(b[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))
    brightness = lambda h: sum(c * w for c, w in zip(linear(h), (.2126, .7152, .0722)))
    path = [mix(pale, glow, i / 40) for i in range(41)] + [mix(glow, back, i / 40) for i in range(41)]
    return next(c for c in path if brightness(c) <= keep * brightness(pale))

def node(tree, kind, inputs={}, **settings):
    """Adds a shader node. An input is a value, or the output of another node."""
    n = tree.nodes.new("ShaderNode" + kind)
    for k, v in settings.items(): setattr(n, k, v)
    for k, v in inputs.items(): tree.links.new(v, n.inputs[k]) if isinstance(v, bpy.types.NodeSocket) else setattr(n.inputs[k], "default_value", v)
    return n

def material(color, rough, spec, glow=0.):
    m = bpy.data.materials.new("mat"); m.use_nodes = True; p = m.node_tree.nodes["Principled BSDF"]
    for k, v in {"Base Color": rgba(color), "Roughness": rough, "Specular IOR Level": spec, "IOR": 1.45,
                 "Emission Color": rgba(color), "Emission Strength": glow}.items(): p.inputs[k].default_value = v
    return m, m.node_tree, p

def position(t): return node(t, "SeparateXYZ", {0: node(t, "NewGeometry").outputs["Position"]}).outputs

def blend(t, factor, base, light, stops):
    """A soft run of colour along factor. stops = (where, how much of the light)."""
    n = node(t, "ValToRGB", {0: factor}); r = n.color_ramp; r.interpolation = 'B_SPLINE'
    for i, (at, k) in enumerate(stops):
        e = r.elements[i] if i < 2 else r.elements.new(at); e.position = at; e.color = np.array(rgba(light)) * k + np.array(rgba(base)) * (1 - k)
    return n.outputs[0]

def panel(color, low, high, z, grain):
    """Coloured all through, satin, a touch deeper towards the foot. Returns the material and the node that carries its colour."""
    m, t, p = material(color, .55, .42); shade = node(t, "MapRange", {0: position(t)["Z"], 1: z - .8, 2: z + .45, 3: low, 4: high}).outputs[0]
    if grain:
        at = node(t, "TexCoord").outputs["Object"]; fleck = node(t, "TexNoise", {"Vector": at, "Scale": 60, "Detail": 3}).outputs[0]
        shade = node(t, "Math", {0: shade, 1: node(t, "MapRange", {0: fleck, 1: .3, 2: .7, 3: .97, 4: 1.03}).outputs[0]}, operation='MULTIPLY').outputs[0]
        tooth = node(t, "TexNoise", {"Vector": at, "Scale": 170, "Detail": 6}).outputs[0]
        t.links.new(node(t, "Bump", {"Strength": .07, "Distance": .003, "Height": tooth}).outputs[0], p.inputs["Normal"])
    c = node(t, "HueSaturation", {"Color": rgba(color), "Value": shade}); t.links.new(c.outputs[0], p.inputs["Base Color"]); return m, c

def wash(m, c, color, light, x, z, left, right, move):
    """The back panel takes the colour of the light close to the ledge and keeps its own further up."""
    t = m.node_tree; at = position(t)
    ledge = node(t, "MapRange", {0: at["X"], 1: x + move - .13, 2: x + move + .11, 3: z + left, 4: z + right}, interpolation_type='SMOOTHSTEP').outputs[0]
    above = node(t, "Math", {0: at["Z"], 1: ledge}, operation='SUBTRACT').outputs[0]
    up = node(t, "MapRange", {0: above, 1: 0, 2: .52}).outputs[0]
    t.links.new(blend(t, up, color, light, [(0, 1), (.16, .80), (.36, .36), (.58, .10), (.9, 0)]), c.inputs["Color"])

def lamp(pale, glow, z):
    """What shows through a cut: palest at its foot, turning to the folder's light towards the top."""
    m, t, p = material(pale, .65, .2, .56); up = node(t, "MapRange", {0: position(t)["Z"], 1: z + MARK - .37, 2: z + MARK + .37}).outputs[0]
    c = blend(t, up, pale, glow, [(0, 0), (.35, .04), (.7, .22), (1, .45)]); t.links.new(c, p.inputs["Base Color"])
    t.links.new(c, p.inputs["Emission Color"]); return m

def spill(m, name, glow, x, z):
    """A breath of that light on the front panel, just below and beside each cut."""
    N, half = 700, 1.4; g = np.linspace(-half, half, N); X, Y = np.meshgrid(g, g); D = S.mark_sdf(name, X, Y)
    v = np.exp(-np.maximum(D, 0) / .055) * np.clip(.35 + (D - S.mark_sdf(name, X, Y + .05)) / .05 * .65, 0, 1)
    im = bpy.data.images.new("spill", N, N, float_buffer=True, is_data=True)
    im.pixels.foreach_set(np.repeat(v[..., None], 4, 2).astype(np.float32).ravel()); im.pack()
    t = m.node_tree; p = t.nodes["Principled BSDF"]; at = position(t)
    u, w = (node(t, "MapRange", {0: at[k], 1: c - half, 2: c + half}, clamp=False).outputs[0] for k, c in (("X", x), ("Z", z + MARK)))
    tex = node(t, "TexImage", {0: node(t, "CombineXYZ", {0: u, 1: w}).outputs[0]}, image=im, extension='CLIP').outputs[0]
    t.links.new(node(t, "Math", {0: tex, 1: .08}, operation='MULTIPLY').outputs[0], p.inputs["Emission Strength"])
    p.inputs["Emission Color"].default_value = rgba(glow)

# ---------- things ----------
def add(name, data): o = bpy.data.objects.new(name, data); bpy.context.collection.objects.link(o); return o

def plate(loops, y, m, name, deep=0., bevel=0., fill=True):
    """The first outline as a plate, the others as holes in it. deep = how far it goes back from y; without fill only its rim is made."""
    c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '2D'; c.fill_mode = 'BOTH' if fill else 'NONE'
    c.extrude = max(0, deep / 2 - bevel); c.bevel_depth = bevel; c.bevel_resolution = 8; c.offset = -bevel; cs, sn = math.cos(TURN), math.sin(TURN)
    for i, l in enumerate(loops):
        l = S.even(l, .006); l = l[::-1] if (S.area2(l) > 0) != (i == 0) else l; l = l @ np.array([[cs, sn], [-sn, cs]]); n = len(l)
        s = c.splines.new('POLY'); s.points.add(n - 1)
        s.points.foreach_set("co", np.column_stack([l, np.zeros(n), np.ones(n)]).astype(np.float32).ravel()); s.use_cyclic_u = True
    o = add(name, c); o.rotation_euler = (math.radians(90), TURN, 0); o.location.y = y + deep / 2; c.materials.append(m); return o

def thread(path, y):
    """A hidden thread of light along the ledge."""
    c = bpy.data.curves.new("thread", 'CURVE'); c.dimensions = '3D'; c.bevel_depth = .012; s = c.splines.new('POLY'); s.points.add(len(path) - 1)
    for q, (x, z) in zip(s.points, path): q.co = (x, y, z, 1)
    m = bpy.data.materials.new("thread"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); c.materials.append(m)
    t.links.new(node(t, "Emission", {0: rgba("#fff0dc"), 1: 7}).outputs[0], node(t, "OutputMaterial").inputs[0]); o = add("thread", c)
    o.visible_camera = False; return o

def folder(name, x, z, size):
    k = ICONS.get(name, name); _, back, glow, pale = COLOURS[k]; front_dye, back_dye, light_dye = DYE[k]; large = size == 256
    unit, tab, shoulder, right, left, foot, thick, soft, move = FIT[size]
    height = lambda rows, y: (rows / unit - y * SIN) / COS  # the height that shows up this many rows above the middle, for something at depth y
    core_y = LEDGE - thick / unit / SIN; face_y = core_y - (.055 if large else .03); bevel = .012 if large else .008; q = .17 * soft
    tab, shoulder = height(tab, BACK + .108), height(shoulder, BACK + .108); right, left = height(right, LEDGE), height(left, LEDGE)
    foot = height(foot, face_y)
    behind = S.even(S.rounded_poly([(-1, foot), (1, foot), (1, shoulder), (.06 + move, shoulder), (-.14 + move, tab), (-1, tab)], [q, q, q, .14, .14, q]))
    before = S.even(S.rounded_poly([(-1, foot), (1, foot), (1, right), (.10 + move, right), (-.12 + move, left), (-1, left)],
                                   [q, q, .15 * soft, .14, .14, .15 * soft]))
    marks = S.mark(name, (0, MARK)) if large and name in S.MARKS else []

    # small folders stay lighter at the foot, or it sinks into a dark window
    face, _ = panel(front_dye, .88 if large else .93, 1.06, z, large); rear, colour = panel(back_dye, 1, 1, z, large)
    hidden = (BACK - LEDGE) * SIN / COS  # how much of the back panel's foot the ledge covers
    wash(rear, colour, back_dye, light_dye, x, z, left - hidden, right - hidden, move)
    # at 16 and 20 the ledge steps back, so that the mark is the brightest thing in a list
    edge = pale if size > 20 else muted(pale, glow, back); core, _, _ = material(edge, .65, .25, .16 if large else .22)

    parts = [plate([behind], BACK, rear, "back", .108, .014 if large else .010), plate([before], core_y, core, "ledge", LEDGE - core_y, .006 if large else .004),
             plate([S.inset(before, bevel * .92)] + marks, face_y, face, "face"), plate([before], face_y, face, "rim", core_y - face_y + .002, bevel, False)]
    if marks:
        lit = lamp(pale, glow, z); spill(face, name, glow, x, z); sheet = np.array([(-.72, -.44), (.72, -.44), (.72, .40), (-.72, .40)]) + (0, MARK)
        parts.append(plate([sheet], core_y - .002, lit, "lamp", .001))
        parts += [plate([l], face_y, lit, "wall", core_y - face_y, 0, False) for l in marks]
    top = before[(before[:, 1] > left - .12) & (np.abs(before[:, 0]) < .97)]; parts.append(thread(top[np.argsort(top[:, 0])] - [0, .035], .055))
    for o in parts: o.location.x += x; o.location.z += z

def sun(direction, strength, color, softness):
    """direction = the way the light travels, softness = the sun's size in degrees."""
    l = bpy.data.lights.new("sun", 'SUN'); l.energy = strength; l.color = linear(color); l.angle = math.radians(softness)
    add("sun", l).rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()

def scene(what):
    """Builds the picture and returns its size in pixels."""
    kind, n = what.split("-"); n = int(n)
    if kind == "small": names, size, across, cell, pixels = list(COLOURS), n, 4, (n + 8) / FIT[n][0], ((n + 8) * 64, (n + 8) * 64)
    else: names, size, across, cell, pixels = list(ICONS)[(n - 1) * 10:][:10], 256, 5, 256 / 120 * 1.25, (6400, 2560)
    rows = pixels[1] * across // pixels[0]
    for i, name in enumerate(names): folder(name, (i % across - (across - 1) / 2) * cell, ((rows - 1) / 2 - i // across) * cell / COS, size)
    sun((2, 5, -4.2), 3.3, "#fffaf3", 9); sun((-4, 4, -1.5), .55, "#dfe8ff", 40); sun((0, -1, -3.7), 4.2, "#ffffff", 40)
    w = bpy.data.worlds.new("sky"); bpy.context.scene.world = w; w.use_nodes = True; sky = w.node_tree.nodes["Background"].inputs
    sky[0].default_value = rgba("#aab2bc"); sky[1].default_value = .5
    c = bpy.data.cameras.new("camera"); c.type = 'ORTHO'; c.ortho_scale = across * cell; o = add("camera", c); o.location = (0, -40 * COS, 40 * SIN)
    o.rotation_euler = (-o.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.camera = o; return pixels

def graphics_card():
    """Turns on the fastest kind of card Cycles can use here. False: there is none, the processor has to do it."""
    p = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try: p.compute_device_type = kind
        except TypeError: continue  # this Blender was built without it
        p.get_devices()
        for d in p.devices: d.use = d.type == kind
        if any(d.use for d in p.devices): return True
    return False

what, out = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True); width, height = scene(what); s = bpy.context.scene; s.render.engine = 'CYCLES'; card = graphics_card()
s.view_settings.view_transform = "Khronos PBR Neutral"  # keeps the folder colours true
c = s.cycles; c.device = 'GPU' if card else 'CPU'; c.samples = 192 if what.startswith("large") else 64; c.adaptive_threshold = .01; c.seed = 7
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = card
c.max_bounces = 8; c.caustics_reflective = False; c.sample_clamp_indirect = 8
r = s.render; r.film_transparent = True; r.resolution_x, r.resolution_y = width, height; r.resolution_percentage = 100
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.filepath = out
bpy.ops.render.render(write_still=True)
