"""Clay dune: one sharp crest of bone-coloured sand under an oxide sky, with sand smoking off its summit.

By day a low sun lights the long rippled back. By night the moon takes the other side of the same crest, and the rest lies in the last red of the evening.
Everything is made of numbers here, no picture files. The ripples and the blown sand are worked out once by dune_make.py; the lens and the line of the crest are in dune_shape.py.
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *
from concurrent.futures import ThreadPoolExecutor
from dune_shape import EYE, TARGET, LENS, FOCAL, crest, curve, ease, in_picture, view
from dune_make import FILE, VEIL

# ---------- the picture in numbers ----------
# sand   its colour near the crest, and on the low ground of the back: the wind keeps the pale fine sand up there and leaves the heavy dark grains below
# shade  how much darker the back gets toward the left, where icons stand, and toward the viewer, so that the light gathers on the summit
# suns   far lights: the way the light travels, strength, colour, size in degrees
# fill   light of the whole sky on the ground: colour, strength
# air    the dusty sky: low down on the left, low down on the right, high up, and the glow round the light on the left
# steep  between which directions, as heights, the sky turns from low to high
# veil   the blown sand: colour, thickness
# film   exposure, contrast
DAY = dict(sand=("#d8cdc0", "#3e312a"), shade=(.62, .52),
    suns=[((.70, -.67, -.12), 19., "#ffebd4", .9), ((-.4, .85, -.30), .75, "#d9a08c", 22)],       # the low sun; sky light along the shaded face, so that its old slides can be read
    fill=("#8a7068", .17), air=("#b27a69", "#b98673", "#75433a", "#b9836e"), steep=(-.30, -.06), veil=("#dcb9a3", .34), film=(-.05, "High Contrast"))
NIGHT = dict(sand=("#d0c6bc", "#d0c6bc"), shade=None,
    suns=[((-.4, -.9, -.14), 10.5, "#bcc7e2", 5.), ((.72, -.62, -.09), 1.8, "#b0553c", 12)],      # the moon; what is left of the day, low on the far horizon
    fill=("#232f42", .75), air=("#4a2523", "#2b1c26", "#20141c", "#57281f"), steep=(-.30, -.07), veil=("#98a2b8", .21), film=(-.06, "Medium High Contrast"))
SHADOW = [(868, 124), (900, 200), (952, 284), (1034, 372), (1140, 450), (1280, 528), (1420, 596)]  # where the shadow on the smooth face ends at night, in points of a 1280x720 picture
FINE = 1.5  # how closely the points of the ground lie: at 1 they are 11 mm apart beside the crest

# ---------- the ground ----------
def look_up(z, x, y):
    """The value of a repeating map between its points, with a smooth cubic curve."""
    n = len(z); i, j = np.floor(x).astype(np.int32), np.floor(y).astype(np.int32); u, v = (x - i).astype(np.float32), (y - j).astype(np.float32)
    weights = lambda f: ((1 - f) ** 3 / 6, (3 * f ** 3 - 6 * f ** 2 + 4) / 6, (-3 * f ** 3 + 3 * f ** 2 + 3 * f + 1) / 6, f ** 3 / 6); a, b = weights(u), weights(v)
    return sum(b[q] * sum(a[p] * z[(j + q - 1) % n, (i + p - 1) % n] for p in range(4)) for q in range(4))

def slides(start, down, ys, seed=9):
    """Old sand slides on the smooth face: shallow runs straight down from the crest, hollow in the middle and heaped at both sides. They open softly and thin out to nothing; a closed end would look like a scratch.
    start = the depth y at which a point's own run leaves the crest, down = metres it has gone since."""
    r = np.random.default_rng(seed); out = np.zeros_like(down); y = -7.
    while y < 62:
        far = max(1., 1 + (y - 14) / 30); w = r.uniform(.14, .55) * far; y += w * r.uniform(.7, 2.2); begin = r.uniform(.04, .5) + 2.5 * r.random() ** 4; long = r.uniform(1.6, 4.4) + 5 * r.random() ** 3; deep = r.uniform(.006, .019) * far
        a, b = np.searchsorted(ys, [y - 11, y + 11]); s = (down[a:b] - begin) / long; c = (start[a:b] - y) / (w * (.45 + .55 * np.clip(s, 0, 1) ** .6))
        out[a:b] += deep * ease(s / .22) * ease((1 - s) / .7) * (.22 * np.exp(-((np.abs(c) - 1.25) / .4) ** 2) - np.exp(-1.6 * c ** 2))
    return out

def ground():
    """The dune as a grid of points, and how far each of them is from the crest. It is worked out the other way round and turned over at the end: here x counts to the left.
    t is the way across, measured from the crest: below 0 the steep smooth face, above 0 the long back that the wind climbs."""
    def steps(end, size, growth, even):  # 0 to end, in steps of one size for the first even metres and growing steps after that
        v = [0.]
        while v[-1] < end: v.append(v[-1] + size / FINE + max(0, growth / FINE * (v[-1] - even)))
        return np.array(v)
    ys = np.concatenate([3 - steps(17, .011, .006, 13)[:0:-1], 3 + steps(417, .011, .006, 13)]); left = -steps(300, .03, .008, 4)[::-1]
    ts = np.concatenate([left[left < -.025], [-.014, -.006, -.002, 0, .002, .006], steps(300, .011, .010, 11)[1:]]); smooth = int(np.searchsorted(ts, 0))  # so many columns belong to the smooth face
    # the crest, sharp and rounded. Sand breaks off it in small bites; the line itself hardly wavers
    (x0, h0), (x1, h1) = ((-x, h) for x, h in crest(ys)); lean = np.gradient(x1, ys); bite = .005 * np.clip((ys + 8) / 30, .35, 1.4)
    h0 = h0 + bite * fbm(ys * 3.1, 1., octaves=5, seed=41); x0 = x0 + 1.4 * bite * fbm(ys * 2.8, 5., octaves=5, seed=43) + .02 * fbm(ys * .33, 9., octaves=2, seed=47)
    waves = np.load(FILE)["ripples"]; out = np.empty((4, len(ys), len(ts)), np.float32)

    def strip(first, rows=200):  # the ground is made in strips, several at the same time, which saves memory and waiting
        part = slice(first, first + rows); T, Y = np.meshgrid(ts, ys[part]); T = T * (1 + np.maximum(np.abs(Y - 3) - 13, 0) / 40)  # the columns spread out with depth
        sharp_x, sharp_h, round_x, round_h, slant = (v[part, None] for v in (x0, h0, x1, h1, lean))
        # d = distance from the crest, h = height of the crest there. Close by they follow the sharp line, further away the rounded one
        X = sharp_x + T; far = ease(np.abs(T) / 5); h = sharp_h * (1 - far) + round_h * far; d = (T * (1 - far) + (X - round_x) * far) / np.sqrt(1 + np.clip(slant, -2, 2) ** 2)
        d = np.where(T > 0, np.maximum(d, 0), np.minimum(d, 0)); up, down = np.maximum(d, 0), np.maximum(-d, 0)
        # the back: a long hollow slope that keeps falling, so its outline stays one line as far as the frame, and that goes down the other side behind that line
        u = up / (18 - 5 * np.exp(-((Y - 20) / 9) ** 2)); behind = np.maximum(Y - 24 - .21 * (X - 9.76), 0)
        back = h * (1 - np.exp(-(u + .2 * u * u))) + h * .0014 * np.maximum(d - 9, 0) ** 1.7 + .5 * (np.sqrt(behind ** 2 + 9) - 3) * ease(d / 3)
        # the smooth face: steep and fresh at the crest, easing as the sand runs out, and level at the foot
        s0, s1 = math.tan(math.radians(41)), math.tan(math.radians(24)); face = s1 * down + (s0 - s1) * 3.2 * (1 - np.exp(-down / 3.2))
        foot = np.exp(-(h - .1) / 1.5); face = 1.5 * (np.log(1 + foot) - np.log(np.exp(-face / 1.5) + foot))
        # both together, with low swells away from the crest
        Z = h - np.where(d > 0, back, face) + .1 * fbm(X * .10, Y * .10, octaves=3, seed=5) * np.clip(np.abs(d) / 9, 0, 1) ** 1.5 * np.clip(1.6 - np.abs(d) / 40, 0, 1)
        # the ripples: 20 cm from one to the next, set askew and bent by slow noise. The side toward the wind is gentle, the other one short
        a = math.radians(36); x = X + .18 * fbm(X * .35, Y * .35, octaves=2, seed=8) + 1.4 * fbm(X * .11, Y * .11, octaves=2, seed=18); y = Y + .45 * fbm(X * .3 + 5, Y * .3, octaves=2, seed=28)
        across, along = x * math.cos(a) + y * math.sin(a), y * math.cos(a) - x * math.sin(a); wave = look_up(waves, across * 80 + 200, along * 80 + 500)
        angle = np.angle(wave); ripple = .00825 * np.sin(angle + .736 * np.sin(angle) - .161 * np.sin(2 * angle)) * np.minimum(np.abs(wave) * 1.5, 1)
        # they come and go in wide sweeps with calm sand in between, stay quiet toward the bottom of the picture, and are left out where the grid is too coarse for them or the eye too far away
        size = .04 + 1.1 * np.clip((fbm(X * .13 + Y * .05, Y * .10, octaves=4, seed=21) + .18) / .75, 0, 1) ** 1.3 * (1 - .92 * np.clip((up - 2.5) / 5.5, 0, 1) ** .8)
        gap = np.maximum(np.maximum(.011, .010 * (np.abs(T) - 11)), .006 * (np.abs(Y - 3) - 13)) / FINE; size *= np.clip(1.6 - gap * 25, 0, 1) * np.clip((38 - np.sqrt((X + EYE[0]) ** 2 + (Y - EYE[1]) ** 2)) / 12, 0, 1)
        size *= (.32 + .68 * np.clip((Y + .35 * d - 9.5) / 6, 0, 1) ** 1.2) * (1 - .85 * np.clip(fbm(across * .45, along * .3, octaves=3, seed=73) / .5, 0, 1))  # inside a sweep they fade out here and there
        size /= (1 + (size / .38) ** 3) ** (1 / 3)  # none is so high that the low sun leaves a dark slot behind it
        Z += ripple * size * np.where(d > 0, 1 - np.exp(-up / .5), .10 * np.clip((down - 1) / 3, 0, 1))  # and they are weak on the smooth face
        # old slides on the smooth face, and long streaks down it
        start = Y[:, :smooth] + T[:, :smooth] * slant / (1 + slant ** 2); down = down[:, :smooth]
        Z[:, :smooth] += slides(start, down, ys[part]) * .8 * np.clip(1 + 1.1 * fbm(start * 2.2, down * 1.1, octaves=4, seed=33), 0, 2) + .010 * fbm(start * .55, down * .12, octaves=3, seed=31) * np.clip(down / 1.2, 0, 1)
        out[:, part] = np.stack([-X, Y, Z, d])[:, :, ::-1]
    with ThreadPoolExecutor(min(6, os.cpu_count())) as pool: list(pool.map(strip, range(0, len(ys), 200)))
    return out[:3], out[3]

# ---------- what stands outside the picture ----------
def wall(top):
    """An upright sheet that hangs from a line of points. Only the lights see it."""
    n = len(top); m = bpy.data.meshes.new("wall"); m.from_pydata([tuple(v) for v in top] + [(v[0], v[1], -40.) for v in top], [], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)])
    o = bpy.data.objects.new("wall", m); bpy.context.collection.objects.link(o); o.visible_camera = o.visible_diffuse = o.visible_glossy = False
def next_dunes(moon, points):
    """The dunes that keep the moon off the right part of the smooth face. Where that shadow ends is drawn in the picture and traced back to the moon."""
    w = np.array(moon, float); w /= np.linalg.norm(w); X, Y, Z = points[:, ::6, ::6].astype(float); px, py = in_picture(X, Y, Z)
    p = np.array(SHADOW, float); k = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); q = np.linspace(0, k[-1], 70); a, b = (curve(k, v)(q) for v in p.T)
    nx, ny = np.gradient(b), -np.gradient(a); waver = 5 * fbm(q / 110, 3., octaves=2, seed=6) * np.clip(q / 60, .25, 1) / np.hypot(nx, ny); a, b = a + nx * waver, b + ny * waver
    # the shoulder of the nearest one stands close behind the crest and draws away downhill, so the shadow is tight above and opens below
    hit = [np.argmin((px - u) ** 2 + (py - v) ** 2 + 1e6 * (Y > 90)) for u, v in zip(a, b)]; top = np.stack([c.flat[hit] for c in (X, Y, Z)], 1) - np.outer(3 + 26 * (q / q[-1]) ** 1.1, w)
    g = np.exp(-(np.arange(-15, 16) / 6) ** 2 / 2); top = np.stack([np.convolve(np.pad(c, 15, mode="reflect", reflect_type="odd"), g / g.sum(), "valid") for c in top.T], 1)  # a calm line: the slides on the slope break the shadow by themselves
    y = np.linspace(29, 75, 40); (x, z), _ = crest(y); start = np.stack([x, y, z + .5], 1) - np.outer(3 + (y - 29) * .1, w); start = start[start[:, 1] > top[0, 1] + 1]  # further back it follows the crest
    wall(np.concatenate([start[::-1], top, [top[-1] + (top[-1] - top[-8]) * 6]]))
    # and a long even row of them, 45 metres off. It also keeps the moon off the low ground and the evening red off the smooth face
    flat = np.hypot(w[0], w[1]); a = w[:2] / flat; wall([(-9 - a[0] * 45 - a[1] * s, 16 - a[1] * 45 + a[0] * s, 8.2 - 45 * w[2] / flat - .11 * s) for s in (-150, 150)])

# ---------- materials ----------
def words(t):
    """Four short words for building in the node tree t. An input can be a number, a '#hex' colour or the output of another node."""
    def node(kind, inputs={}, **settings):
        k = t.nodes.new("ShaderNode" + kind)
        for a, b in settings.items(): setattr(k, a, b)
        for i, x in inputs.items():
            if isinstance(x, bpy.types.NodeSocket): t.links.new(x, k.inputs[i])
            else: k.inputs[i].default_value = srgb(x) if isinstance(x, str) else x
        return k
    def calc(what, *v): return node("Math", dict(enumerate(v)), operation=what).outputs[0]
    def ramp(x, lo, hi, a=0., b=1., way='SMOOTHSTEP'): return node("MapRange", dict(enumerate((x, lo, hi, a, b))), interpolation_type=way).outputs[0]  # a at lo and below, b at hi and above
    def mix(x, a, b): return node("Mix", {0: x, 6: a, 7: b}, data_type='RGBA').outputs[2]  # colour a at 0, b at 1
    return node, calc, ramp, mix

def air(t, c):
    """Colour of the dusty air in the direction a ray looks. The sky has it, and far sand fades into it. It is brightest low down, round the light."""
    node, calc, ramp, mix = words(t); ray = node("VectorMath", {0: node("NewGeometry").outputs["Incoming"], "Scale": -1}, operation='SCALE').outputs[0]; s = node("SeparateXYZ", {0: ray}); left, right, high, glow = c["air"]
    sky = mix(ramp(s.outputs["Z"], *c["steep"]), mix(ramp(s.outputs["X"], -.6, .6), left, right), high); _, _, r, u = view(); part = []
    for axis, middle, size in ((r, -760, 760), (u, -95, 250)):  # where the glow is and how wide, across and up, in points of a 1280x720 picture from its middle
        q = calc('DIVIDE', calc('SUBTRACT', node("VectorMath", {0: ray, 1: axis}, operation='DOT_PRODUCT').outputs["Value"], middle / FOCAL), size / FOCAL); part.append(calc('MULTIPLY', q, q))
    return mix(calc('EXPONENT', calc('MULTIPLY', calc('ADD', *part), -1.)), sky, glow)

def sand(c):
    m = principled(c["sand"][0], rough=.92, spec=.18, name="sand"); p, t = shader(m); node, calc, ramp, mix = words(t); link = t.links.new
    place = node("TexCoord").outputs["Object"]; away = node("CameraData").outputs["View Distance"]; down = node("Attribute", attribute_name="away").outputs["Fac"]
    def noise(scale, detail): return node("TexNoise", {"Vector": place, "Scale": scale, "Detail": detail}).outputs[0]
    # grains that keep about the same size in the picture: the noise gets twice as coarse each time the distance doubles, and on the way one is blended into the next
    double = calc('LOGARITHM', calc('DIVIDE', away, 10.), 2.); whole = calc('FLOOR', double); part = calc('SUBTRACT', double, whole)
    def grains(scale, detail):
        a, b = (noise(calc('MULTIPLY', calc('POWER', .5, calc('ADD', whole, i)), scale), detail) for i in (0., 1.)); return calc('ADD', calc('MULTIPLY', a, calc('SUBTRACT', 1., part)), calc('MULTIPLY', b, part))
    fine = grains(400., 2.); bright = calc('ADD', calc('ADD', calc('MULTIPLY', calc('SUBTRACT', fine, .5), 1.5), calc('MULTIPLY', calc('SUBTRACT', noise(.5, 5.), .5), .16)), 1.)  # speckle of the grains, and broad pale and dark areas
    if c["shade"]:  # colour and sheen together, as if less light fell there. It is laid over the picture, not over the ground
        w = node("SeparateXYZ", {0: node("TexCoord").outputs["Window"]}); x, y = w.outputs["X"], w.outputs["Y"]; side, front = c["shade"]
        a = ramp(calc('ADD', calc('ADD', x, calc('MULTIPLY', y, .10)), calc('MULTIPLY', calc('SUBTRACT', noise(.22, 2.), .5), .10)), .05, .47, 1 - side, 1., 'SMOOTHERSTEP')
        b = ramp(calc('ADD', y, calc('MULTIPLY', calc('SUBTRACT', 1., x), .12)), -.10, .50, 1 - front, 1., 'SMOOTHERSTEP')
        dim = calc('SMOOTH_MIN', a, b, .2); bright = calc('MULTIPLY', bright, dim); link(calc('MULTIPLY', dim, .18), p.inputs["Specular IOR Level"])
    link(node("HueSaturation", {"Color": mix(ramp(down, .3, 7.5), *c["sand"]), "Value": bright}).outputs[0], p.inputs["Base Color"])
    # relief finer than the grid: lumps and clumps, stronger in the loose sand of the smooth face than on the back, and the grains themselves
    loose = ramp(down, -.6, 0., 1., .15, 'LINEAR'); lumps = node("Bump", {"Strength": loose, "Distance": .005, "Height": noise(3.5, 4.)})
    clumps = node("Bump", {"Strength": calc('ADD', calc('MULTIPLY', loose, .8), .2), "Distance": calc('MULTIPLY', away, .00028), "Height": grains(42., 5.), "Normal": lumps.outputs[0]})
    link(node("Bump", {"Strength": .6, "Distance": calc('MULTIPLY', away, .0004), "Height": fine, "Normal": clumps.outputs[0]}).outputs[0], p.inputs["Normal"])
    # the air in between, for the camera only: nothing up close, most of what you see from about 75 metres on
    dust = calc('SUBTRACT', 1., calc('EXPONENT', calc('MULTIPLY', calc('POWER', calc('DIVIDE', away, 75.), 4.), -1.))); dust = calc('MULTIPLY', dust, node("LightPath").outputs["Is Camera Ray"])
    link(node("MixShader", {0: dust, 1: p.outputs[0], 2: node("Emission", {0: air(t, c)}).outputs[0]}).outputs[0], t.nodes["Material Output"].inputs[0]); m.cycles.emission_sampling = 'NONE'; return m

def sky(c):
    """The camera sees the dusty air, the sand gets an even light from it."""
    w = bpy.data.worlds.new("sky"); bpy.context.scene.world = w; w.use_nodes = True; t = w.node_tree; node = words(t)[0]
    light = t.nodes["Background"]; light.inputs[0].default_value = srgb(c["fill"][0]); light.inputs[1].default_value = c["fill"][1]
    t.links.new(node("MixShader", {0: node("LightPath").outputs["Is Camera Ray"], 1: light.outputs[0], 2: node("Background", {0: air(t, c)}).outputs[0]}).outputs[0], t.nodes["World Output"].inputs[0])

def blown_sand(c):
    """The veil off the summit: a clear sheet across the view that only the camera sees, with the map laid on it exactly as it stands in the picture."""
    z = np.load(FILE)["veil"].astype(np.float32); high, wide = z.shape
    image = bpy.data.images.new("veil", wide, high, alpha=False, float_buffer=True, is_data=True); image.pixels.foreach_set(np.repeat(z[::-1, :, None], 4, 2).ravel()); image.pack()
    m = bpy.data.materials.new("veil"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); node, calc, _, _ = words(t); left, top, right, bottom = VEIL; colour, thick = c["veil"]
    at = node("Mapping", {0: node("TexCoord").outputs["Window"], "Location": (left / 1280, 1 - bottom / 720, 0), "Scale": ((right - left) / 1280, (bottom - top) / 720, 1)}, vector_type='TEXTURE').outputs[0]
    dust = calc('SUBTRACT', 1., calc('EXPONENT', calc('MULTIPLY', node("TexImage", {0: at}, image=image, extension='CLIP', interpolation='Cubic').outputs[0], -thick))); dust = calc('MULTIPLY', dust, node("LightPath").outputs["Is Camera Ray"])
    node("OutputMaterial", {0: node("MixShader", {0: dust, 1: node("BsdfTransparent").outputs[0], 2: node("Emission", {0: colour}).outputs[0]}).outputs[0]}); m.cycles.emission_sampling = 'NONE'
    eye, f, r, u = view(); s = bpy.data.meshes.new("veil"); s.from_pydata([tuple(eye + f * 24 + r * a + u * b) for a, b in ((-9, -5), (9, -5), (9, 5), (-9, 5))], [], [(0, 1, 2, 3)]); s.materials.append(m)
    o = bpy.data.objects.new("veil", s); bpy.context.collection.objects.link(o); o.visible_shadow = o.visible_diffuse = o.visible_glossy = False

def build(night):
    c = NIGHT if night else DAY; points, away = ground(); rows, columns = away.shape
    dune = surface(lambda U, V: points, columns, rows, mat=sand(c), name="dune"); dune.data.attributes.new("away", 'FLOAT', 'POINT').data.foreach_set("value", away.ravel())
    sky(c); blown_sand(c)
    for light in c["suns"]: sun(*light)
    if night: next_dunes(c["suns"][0][0], points)
    camera(EYE, TARGET, LENS, fstop=9, focus=(-7.6, 18.5, 10.1)); exposure, contrast = c["film"]; grade(exposure, "AgX - " + contrast)

run(build, 192, 4)
