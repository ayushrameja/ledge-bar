"""Red lacquer: the long shoulder of a lacquered body, seen from close by as it runs away into mist.

By day it is a whole, clean shape under one blade of window light. By night it lies in the dark, and a low warm lamp finds only its crest.
Everything is made of numbers here: the shape, the paint, the air, the reflections and the film grain. No picture files, nothing to prepare.
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

# ---------- the picture in numbers ----------
# red    colour of the paint
# hem    the rounded lower edge of the side: depth far away, depth close by, length and place of the change between them, roundness, angle at which it ends. None: the side runs on into the dark
# fog    mist between lens and paint: metres before it starts, thickness, how suddenly it thickens
# glow   how mist close to the paint takes on its red: how late green and blue arrive, extra light. None: plain mist
# haze   the air: colour at the bottom, at the top, of the bright patch, and that patch's centre and size as parts of the picture; air is how bright all of it is
# sky    what the lacquer mirrors: overhead, horizon in front, horizon behind, ground, brightness; hor is where the ground blends into the horizon
# rim    pale air mirrored by the far crest, so that it melts into the mist: colour, and between which directions it fades out. None: no such light
# floor  what the rounded lower edge mirrors, below the horizon and behind: its own red, so that the body simply ends there. None: plain ground
# box    lit sheets seen as reflections: place, target, size, power, colour, softness of the border
# fill   lamps that light the red itself and are never seen in the lacquer: place, target, size, power, colour
CAMERA = dict(loc=(2.55, -1.20, .10), target=(-.35, .05, .07), lens=50, fstop=9, focus=(1.2, 0, .15))
DAY = dict(
    red="#cb0a14", hem=(.02, .97, 1.8, 1.15, .02, 181), fog=(1.9, .32, 3.2), glow=(1.6, 1.7, .3),
    haze=("#a9b8c2", "#b0bfc9", "#f3f7f9", (.60, .70, .62, .55)), air=1.42,
    sky=("#0c0404", "#8b8484", "#3a1a17", "#050101", .9), hor=(-.03, .03), rim=("#e6ecf0", .16, .36), floor="#8c050a",      # dark surroundings with one crisp horizon keep the side deep and clean
    box=[((-3.5, .8, 2.1), (-3.5, 0, 0), (13, 1.9), 13., "#fbfdff", .45)],                                  # the blade of daylight: one long soft window
    fill=[((-.2, 1.2, 1.9), (.3, 0, .1), (4, .8), 120, "#fff6ee"),                                          # shoulder
          ((.9, -.75, 1.5), (.7, 0, .1), (1.6, .3), 27, "#fff2e8"),                                         # side
          ((-1.9, -1., .8), (-.6, 0, -.02), (1.2, .4), 34, "#fff2e8"),                                      # far end
          ((.9, -.2, -1.4), (.7, -.08, -.3), (1.6, .3), 4, "#fff2e8")],                                     # from below, so the rounded edge stays red and does not end in a dark outline
    bloom=.045, grain=.042)
NIGHT = dict(
    red="#8e1b18", hem=None, fog=(1.1, .41, 1.45), glow=None,
    haze=("#0a121a", "#0b1520", "#2a3d4e", (.40, .52, .60, .40)), air=1.,
    sky=("#070f1a", "#4590b2", "#0b1624", "#010203", 1.), hor=(-.24, .12), rim=None, floor=None,
    box=[((-3.0, -1., 1.4), (.4, 0, .1), (2.8, .4), 30., "#ff9148", .5),                                    # one low warm lamp from the far side
         ((-3.0, -.85, 1.55), (.4, 0, .1), (7, 3), .85, "#ff7a38", .5),                                     # the glow it makes in the air around it
         ((.10, -.45, -.16), (.315, .526, -.16), (1.7, .30), .42, "#6d8ea6", .5)],                          # wet ground close by, giving a little cool sky back to the side
    fill=[((.05, .32, .82), (.65, 0, .12), (.4, .4), 66, "#ff9148"),                                        # crest
          ((-1.6, -2.4, -.5), (.75, 0, -.12), (1.2, .5), 4, "#cfd8e0")],                                    # just enough on the side to keep it paint and not a hole
    bloom=.08, grain=.07)

# ---------- the body ----------
def shape(hem, nx=2600, ns=1500):
    """One smooth sheet along x. Each cross-section is drawn by its slope angle, added up step by step, so its curve never jumps and reflections stay clean."""
    x = np.linspace(-9, 5, nx)[None, :]; fine = .012; top, side = 2.6, 2.4; up, down = math.asinh(top / fine), math.asinh(side / fine); half = ns // 2
    s = np.concatenate([-fine * np.sinh(np.linspace(up, 0, half, endpoint=False)), fine * np.sinh(np.linspace(0, down, ns - half))])[:, None]      # way across the sheet: the crease is at 0, and most points are close to it
    step = lambda t: .5 * (1 + np.tanh(t)); hump = lambda at, wide: np.exp(-((s - at) / wide) ** 2)
    lift = step(x - .4); below = step(s / (.035 - .018 * lift))                                             # where the line rises towards us; shoulder above the crease or side below it, the crease softer far away
    shoulder = -2 + (14 + 32 * lift) * np.tanh((s + .36) / .27)                                             # leans towards us at the crease and rolls over its crest
    flank = 85 + 3 * lift + 13 * hump(.12, .12) - (7 + 3 * lift) * hump(.5, .22) + 14 * np.tanh(np.clip(s - .6, 0, None) ** 2 / .3)                # a slight hollow under the crease, then it swells and tucks under
    if hem: far, near, length, place, roundness, end = hem; turn = step((s - far - (near - far) * step((x - place) / length)) / roundness); flank = flank * (1 - turn) + end * turn
    slope = np.radians(shoulder * (1 - below) + flank * below)
    def add_up(v): total = np.concatenate([np.zeros((1, nx)), np.cumsum(.5 * (v[1:] + v[:-1]) * np.diff(s, axis=0), 0)]); return total - total[half]
    return np.broadcast_to(x, slope.shape), .006 * (x - 1) ** 2 - .16 * lift - add_up(np.cos(slope)), .205 * lift - .004 * (x - 1) ** 2 - add_up(np.sin(slope))      # the crease itself is bowed in plan and lifted in side view

# ---------- small helper for shader nodes ----------
class Nodes:
    """Writes node arithmetic as plain calls. A value may be a number, a colour or the output of another node."""
    def __init__(self, tree): self.tree = tree
    def add(self, kind, **settings):
        o = self.tree.nodes.new(kind)
        for k, v in settings.items(): setattr(o, k, v)
        return o
    def put(self, socket, v): self.tree.links.new(v, socket) if hasattr(v, "links") else setattr(socket, "default_value", v)
    def call(self, node, inputs, out=0):
        for i, v in inputs.items(): self.put(node.inputs[i], v)
        return node.outputs[out]
    def math(self, op, a, b=0.): return self.call(self.add("ShaderNodeMath", operation=op), {0: a, 1: b})
    def times(self, first, *rest):
        for v in rest: first = self.math('MULTIPLY', first, v)
        return first
    def fade(self, v, lo, hi, a=0., b=1.): return self.call(self.add("ShaderNodeMapRange", interpolation_type='SMOOTHERSTEP'), dict(enumerate((v, lo, hi, a, b))))      # a to b while v goes from lo to hi
    def mix(self, f, a, b): return self.call(self.add("ShaderNodeMix", data_type='RGBA'), {0: f, 6: a, 7: b}, 2)
    def patch(self, u, v, cu, cv, su, sv):
        """A soft round patch: 1 in its centre, dying away with distance."""
        a, b = self.math('DIVIDE', self.math('SUBTRACT', u, cu), su), self.math('DIVIDE', self.math('SUBTRACT', v, cv), sv); return self.math('EXPONENT', self.times(self.math('ADD', self.times(a, a), self.times(b, b)), -1.))
    def split(self, vector): return self.call(self.add("ShaderNodeSeparateXYZ"), {0: vector}).node.outputs
    def camera_only(self, seen, other, amount=1.):
        """'seen' where the camera looks straight at it, 'other' for light and reflections."""
        return self.call(self.add("ShaderNodeMixShader"), {0: self.times(self.add("ShaderNodeLightPath").outputs["Is Camera Ray"], amount), 1: other, 2: seen})

# ---------- air ----------
def air(g, S):
    """Colour of the air at every place of the picture. Backdrop and mist share it, so the far end can vanish without a seam."""
    window = g.add("ShaderNodeTexCoord").outputs["Window"]; u, v, _ = g.split(window); low, high, bright, where = S["haze"]
    colour = g.mix(g.patch(u, v, *where), g.mix(g.fade(v, -.1, 1.1), srgb(low), srgb(high)), srgb(bright))
    wide = g.add("ShaderNodeMapping"); wide.inputs["Scale"].default_value = (1.1, 1.9, 1); clouds = g.call(g.add("ShaderNodeTexNoise"), {"Vector": g.call(wide, {0: window}), "Scale": 1.7, "Detail": 2., "Roughness": .4})      # real air is never quite even
    light = g.times(g.math('ADD', .91, g.times(clouds, .18)), S["air"]); return g.call(g.add("ShaderNodeVectorMath", operation='SCALE'), {0: colour, "Scale": light})

def glowing(g, mist, colour, glow):
    """Mist near the paint is lit by it: red comes first, green and blue only where the mist is thick, so the body fades through coral into white and never through dusty pink."""
    green, blue, extra = glow; m = g.math('MAXIMUM', mist, 1e-5); tint = g.call(g.add("ShaderNodeCombineXYZ"), {0: g.math('ADD', 1., g.times(g.math('SUBTRACT', 1., mist), extra)), 1: g.math('POWER', m, green), 2: g.math('POWER', m, blue)})
    return g.call(g.add("ShaderNodeVectorMath", operation='MULTIPLY'), {0: colour, 1: tint})

def surroundings(S):
    """What the lacquer mirrors: ground, horizon and sky. The camera itself sees only air there."""
    overhead, front, behind, ground, strength = S["sky"]; w = bpy.data.worlds.new("surroundings"); bpy.context.scene.world = w; w.use_nodes = True; t = w.node_tree; g = Nodes(t); _, y, z = g.split(g.add("ShaderNodeTexCoord").outputs["Generated"])
    colour = g.mix(g.fade(z, *S["hor"]), srgb(ground), g.mix(g.fade(y, -.7, .5), srgb(front), srgb(behind))); colour = g.mix(g.fade(z, .05, .9), colour, srgb(overhead))
    if S["rim"]: pale, full, gone = S["rim"]; colour = g.mix(g.times(g.fade(y, full, gone, 1., 0.), g.fade(y, -.1, .1), g.fade(z, .04, .30, 1., 0.)), colour, srgb(pale))
    if S["floor"]: colour = g.mix(g.times(g.fade(y, -.4, 0.), g.fade(z, -.06, -.03, 1., 0.)), colour, srgb(S["floor"]))      # the far crest looks just above this, so its pale rim stays
    mirrored = g.call(t.nodes["Background"], {0: colour, 1: strength}); g.put(t.nodes["World Output"].inputs[0], g.camera_only(g.call(g.add("ShaderNodeBackground"), {0: air(g, S)}), mirrored))

# ---------- paint ----------
def lacquer(S):
    """Matt red under a thick clear coat, with the mist in front of it painted on by distance: free of noise, unlike real fog."""
    m = principled(S["red"], rough=.5, spec=0., coat=1., coat_rough=.028, name="lacquer"); p, t = shader(m); g = Nodes(t); p.inputs["Coat IOR"].default_value = 1.52
    peel = g.call(g.add("ShaderNodeTexNoise"), {"Vector": g.add("ShaderNodeTexCoord").outputs["Object"], "Scale": 190., "Detail": 1.}); g.put(p.inputs["Coat Normal"], g.call(g.add("ShaderNodeBump"), {"Strength": 1., "Distance": 1e-5, "Height": peel}))      # a trace of orange peel, as on every sprayed coat
    start, thick, sudden = S["fog"]; way = g.math('MAXIMUM', g.math('SUBTRACT', g.add("ShaderNodeLightPath").outputs["Ray Length"], start), 0.); mist = g.math('SUBTRACT', 1., g.math('EXPONENT', g.times(g.math('POWER', g.times(way, thick), sudden), -1.)))
    colour = air(g, S); colour = glowing(g, mist, colour, S["glow"]) if S["glow"] else colour; veil = g.call(g.add("ShaderNodeEmission"), {0: colour}); g.put(t.nodes["Material Output"].inputs[0], g.camera_only(veil, p.outputs[0], mist)); return m

# ---------- light ----------
def lit_sheet(loc, target, size, power, colour, border, lights_paint):
    """A glowing sheet to be mirrored. It dies away towards its borders, so its reflection has no hard end. The camera cannot see it."""
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc); o = bpy.context.object; o.scale = (*size, 1); aim(o, target); o.visible_camera = False; o.visible_diffuse = lights_paint
    m = bpy.data.materials.new("lit sheet"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); g = Nodes(t); u, v, _ = g.split(g.add("ShaderNodeTexCoord").outputs["Generated"])
    strength = g.times(power, *[f for a in (u, v) for f in (g.fade(a, 0., border), g.fade(a, 1 - border, 1., 1., 0.))]); glow = g.call(g.add("ShaderNodeEmission"), {0: srgb(colour), 1: strength})
    g.put(g.add("ShaderNodeOutputMaterial").inputs[0], g.call(g.add("ShaderNodeAddShader"), {0: glow, 1: g.add("ShaderNodeBsdfTransparent").outputs[0]})); o.data.materials.append(m)

# ---------- lens and film ----------
def film(bloom, grain):
    """A little light spilled around bright places, and fine grain that also keeps the soft gradients free of bands."""
    size = sys.argv[sys.argv.index("--size") + 1] if "--size" in sys.argv else "1280x720"; w, h = map(int, size.split("x")); scene = bpy.context.scene; scene.use_nodes = True; t = scene.node_tree; g = Nodes(t); picture = out = t.nodes["Render Layers"].outputs["Image"]
    blend = lambda kind, f, a, b: g.call(g.add("CompositorNodeMixRGB", blend_type=kind), {0: f, 1: a, 2: b})
    for part, amount in ((.012, .55), (.07, .45)): blur = g.add("CompositorNodeBlur", filter_type='FAST_GAUSS'); blur.inputs["Size"].default_value = (part * w, part * w); out = blend('MIX', bloom * amount, out, g.call(blur, {0: picture}))
    n = np.random.default_rng(11).normal(size=(h, w)).astype(np.float32)
    if w > 2000: n = (n + .35 * (np.roll(n, 1, 0) + np.roll(n, 1, 1)) + .15 * np.roll(n, (1, 1), (0, 1))) / 1.13      # in a big picture a grain is one to two pixels wide
    q = np.ones((h, w, 4), np.float32); q[..., :3] = (2 ** (n * grain))[..., None]; i = bpy.data.images.new("grain", w, h, float_buffer=True); i.colorspace_settings.name = "Non-Color"; i.pixels.foreach_set(q.ravel()); i.update()
    g.put(t.nodes["Composite"].inputs[0], blend('MULTIPLY', 1., out, g.add("CompositorNodeImage", image=i).outputs[0]))

def build(night):
    S = NIGHT if night else DAY; X, Y, Z = shape(S["hem"]); surface(lambda u, v: (X, Y, Z), X.shape[1], X.shape[0], mat=lacquer(S), name="body")
    surroundings(S); camera(**CAMERA)
    for b in S["box"]: lit_sheet(*b, lights_paint=not night)      # at night the lamp shows in the lacquer only; the red has its own small lamp, so none spills onto the side
    for f in S["fill"]: area(*f).visible_glossy = False      # they wake the red and leave no reflection
    grade(-.1, "AgX - High Contrast"); film(S["bloom"], S["grain"])
run(build, samples=128)
