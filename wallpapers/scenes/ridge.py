"""Ridge walk: one green mountain rises out of a sea of mist, and a footpath follows its crest up to a small hut.

By day the low sun stands on the right: it lights the crest and the far slope, and the mountain throws its long shadow over the mist. At night a moon behind the left shoulder does the opposite, and one window is lit.
ridge_make.py works out the land once (scenes/cache/ridge.npz) from the rough shape in ridge_shape.py. This file gives it colours, grass, a hut, air and light. Nothing else is loaded.
It is a model: one metre stands for about a hundred. At 3840x2160 Blender takes about 6 GB of memory for it, most of it for the grass and the ground.
"""
import os, sys; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from studio import *

LAND = dict(np.load(os.path.join(HERE, "cache", "ridge.npz")))
AT, TURN = (3.2, 1, 0), math.radians(62)                      # where the land lies in the world and how far it is turned
EYE, TARGET, LENS = (-3.6, -11.5, 5.2), (.4, 2, 1.1), 32      # the camera

# ---------- the picture in numbers ----------
# ground  colours of the land: low down in the mist, higher up, on the crest, and the heights in the world between which the first turns into the second; then how velvety and how grainy it is
# cover   what lies on it, colour and amount: dry earth in broad patches, bare soil on the spurs, damp growth in the hollows, dark tufts, bare rock and its cracks, the path (also how ragged its edge is, how fine the worn and the overgrown places on it are, and how much of it is left where it is overgrown)
# grass   dark to pale blades; how much their colour varies over broad areas, over small ones, from plant to plant, inside a plant, from blade to blade; where tussocks grow (more for lower numbers)
#         root: light left at the foot of a blade, shine: its gloss, calm: how far it takes the light like the slope below it instead of like a blade, short: how much of it is trodden down beside the path far away, where long grass would hide it
# hut     boards, roof and stone, each light and dark; the colour of the lamp, how bright the window is, its light on the ground, the size and strength of the glow round it
# mist    low: how thick it lies in the valley, base: how high, fall: how fast it thins upwards, waves and billows: height, fineness and place of its large and small swells, form: which billows,
#         rise and soften: how much higher and softer it gets with distance, thin: what is left of it high up, far: the same in the distance, soot: light it swallows, glow: light it gives off
# light   sun or moon: the way it travels, strength, colour, size in degrees; sky: how it lights the land, below and above, strength; air: the sky as the camera sees it; fill: the open sky on shaded ground
# lens    graduated filters: colour on the left edge and how far it reaches, on the top edge, in the lower left corner, in the lower right corner; then exposure and contrast
DAY = dict(
    ground=("#d5d8d8", "#1b383b", "#62735a", (.25, .8)), velvet=.15, grain=.3,
    earth=("#8b8a72", .35), soil=("#a39c80", .6), damp=("#2f4438", .5), tufts=.4, cliff=("#66665d", "#3f413b", .85), track=("#aca28a", .75, .016, 4, .5),
    grass=("#33483a", "#4d6249", "#6d7a5b", "#9a9773"), vary=(.17, .1, .12, .06, .1), tussocks=(-.6, 1.4), root=.45, shine=.15, calm=0., short=0.,
    boards=("#4a4036", "#2f2923"), roof=("#47433d", "#34312d"), stone=("#7d796f", "#55534c"), lamp="#ffa552", window=0., spill=0., halo=(.06, 0.),
    low=.6, base=.66, fall=.37, waves=(2.3, .36, (4, 11, 0)), billows=(1.25, .95), form=1.3, rise=.6, soften=2., thin=.0015, far=.026, soot=0., glow=(.11, "#bcd8ea"), mist="#ffffff", forward=.4,
    light=((-.8, .22, -.17), 13, "#ffdfb9", 1.2), sky=("#5f94bc", "#255a86", .5), air="#d9dcdb", fill=((.35, .45, -.8), .5, "#86a9c2"),
    left=(.60, .655, .69), top=(.62, .665, .7), foot=(.42, .46, .5), corner=1., film=(.58, "AgX - Very High Contrast"))
NIGHT = dict(DAY,
    ground=("#2b3a46", "#1b383b", "#3f4a42", (.25, .8)), velvet=.1, grain=.28,
    earth=("#53564b", .35), soil=("#5b5c51", .6), damp=("#26332f", .5), cliff=("#29332e", "#1c2421", .85), track=("#6f6e64", .85, .026, 15, .2),
    grass=("#26342f", "#3a4a40", "#545e50", "#7b7c69"), vary=(.24, .12, .05, .03, .05), tussocks=(0., 1.6), root=.75, shine=0., calm=.8, short=.6,
    roof=("#3c4a48", "#2c3837"), lamp="#ffa040", window=8., spill=.15, halo=(.06, .1),
    low=1.3, base=1.05, fall=.22, waves=(.95, .2, (7, 3, 1)), billows=(.9, .7), form=2.9, far=.034, soot=.8, glow=(0., "#bcd8ea"), mist="#cbe0ea", forward=.55,
    light=((.57, -.72, -.49), 9.5, "#d2dae3", 9), sky=("#2b4554", "#182b36", 3.), air="#16232e", fill=((-.3, .5, -.8), 1.2, "#7f9fb8"),
    left=(.48, .54, .59), top=(.24, .28, .325), foot=(.66, .7, .76), corner=.4, film=(-.05, "AgX - High Contrast"))
FAR_NIGHT = ("tone", "#262d28", .8), ("wood", "#131a18", .9), ("bare", "#272c29", .85)  # what grows on the hills in the distance: map, colour, amount
# By day a hill outside the picture, on the sun's side, shades the foreground and leaves only the crest in the light: place across the light, and the height of its shadow there.
SHADE = (-14, 3.1), (-7.85, 3.), (-7.5, 2.76), (-7.05, 2.6), (-6.7, 2.4), (-5.2, 2.38), (-4.2, 1.9), (-3., 1.35), (-1.5, .6), (0, 0)

# ---------- tools ----------
def smooth(v, a, b): k = np.clip((v - a) / (b - a), 0, 1); return k * k * (3 - 2 * k)
def ease(v, a, b): k = np.clip((v - a) / (b - a), 0, 1); return k * k * k * (k * (6 * k - 15) + 10)
class Kit:
    """Materials written as formulas. An input of a node may be a number, a colour or what another node gives."""
    def __init__(s, tree): s.tree = tree
    def put(s, socket, v):
        if isinstance(v, bpy.types.NodeSocket): s.tree.links.new(v, socket)
        else: socket.default_value = srgb(v) if isinstance(v, str) else v
    def node(s, kind, inputs={}, **settings):
        n = s.tree.nodes.new("ShaderNode" + kind); [setattr(n, k, v) for k, v in settings.items()]; [s.put(n.inputs[k], v) for k, v in inputs.items()]; return n
    def calc(s, what, *a): return s.node("Math", dict(enumerate(a)), operation=what).outputs[0]
    def times(s, a, *more):
        for b in more: a = s.calc('MULTIPLY', a, b)
        return a
    def mix(s, much, a, b, kind='MIX'):
        n = s.node("Mix", data_type='RGBA', blend_type=kind); [s.put(i, v) for i, v in zip([n.inputs["Factor"]] + [i for i in n.inputs if i.type == 'RGBA'], (much, a, b))]
        return [o for o in n.outputs if o.type == 'RGBA'][0]
    def read(s, name): return s.node("Attribute", attribute_name=name).outputs["Fac"]
    def step(s, v, a, b, low=0., high=1.): return s.node("MapRange", {0: v, 1: a, 2: b, 3: low, 4: high}, interpolation_type='SMOOTHSTEP').outputs[0]
    def noise(s, scale, detail, rough=.6, twist=0., stretch=(1, 1, 1)):
        at = s.node("Mapping", {"Vector": s.node("TexCoord").outputs["Object"], "Scale": stretch}).outputs[0]
        return s.node("TexNoise", {"Vector": at, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": twist}).outputs[0]
    def height(s): return s.node("SeparateXYZ", {0: s.node("NewGeometry").outputs["Position"]}).outputs["Z"]

# ---------- the ground ----------
def view(x, y, z, at, turn):
    """What the camera has of a height map: how far each point is away, which points are in the picture and not hidden behind others, and the same with a little to spare.
    The picture is divided into 800 x 450 cells; what lies well behind the nearest point of its cell is hidden."""
    c, q = math.cos(turn), math.sin(turn); X, Y = x[None].astype(np.float32), y[:, None].astype(np.float32); look = np.array((Vector(TARGET) - Vector(EYE)).to_track_quat('-Z', 'Y').to_matrix()).astype(np.float32)
    P = np.stack([c * X - q * Y + (at[0] - EYE[0]), q * X + c * Y + (at[1] - EYE[1]), z + np.float32(at[2] - EYE[2])], -1).astype(np.float32) @ look; away = -P[..., 2]; k = LENS / 36 / np.maximum(away, .1)
    U, V = .5 + P[..., 0] * k, .5 + P[..., 1] * k * 16 / 9; del P, k
    inside = (away > 1) & (U > -.02) & (U < 1.02) & (V > -.03) & (V < 1.03); w, h = 800, 450
    cell = np.clip(((V + .05) / 1.1 * h).astype(np.int32), 0, h - 1) * w + np.clip(((U + .05) / 1.1 * w).astype(np.int32), 0, w - 1); del U, V
    front = np.full(w * h, 1e9); np.minimum.at(front, cell[inside], away[inside]); seen = inside & (away < front[cell] + .3); f = np.pad(front.reshape(h, w), 1, mode="edge")
    f = np.max([f[1 + a:h + 1 + a, 1 + b:w + 1 + b] for a in (-1, 0, 1) for b in (-1, 0, 1)], 0).ravel(); return away, seen, inside & (away < f[cell] + .3)
def land(x, y, z, mat, at, turn=0., maps={}):
    """A height map as ground: a column for every x, a row for every y. maps are more numbers for each point, which the colours read.
    Only what the camera sees is built in full, which saves gigabytes of memory. Just under it lies the whole land as a coarse sheet that is never seen: it throws the shadows of the rest and lets no light through."""
    # the squares that are seen, and only their corners
    nx = len(x); near = view(x, y, z, at, turn)[2]; near[:, :-1] |= near[:, 1:]; near[:-1] |= near[1:]; near[-1] = near[:, -1] = False; i = np.flatnonzero(near).astype(np.int32)
    quads = np.stack([i, i + 1, i + nx + 1, i + nx], 1).ravel(); used = np.zeros(z.size, bool); used[quads] = True; quads = (np.cumsum(used, dtype=np.int32) - 1)[quads]; i = np.flatnonzero(used)
    row, column = np.divmod(i, nx)
    # the mesh is filled from arrays: Blender's own way, point by point, would take minutes
    m = bpy.data.meshes.new("land"); m.vertices.add(len(i)); m.vertices.foreach_set("co", np.stack([x[column], y[row], z.ravel()[i]], -1).astype(np.float32).ravel()); m.loops.add(len(quads))
    m.loops.foreach_set("vertex_index", quads); m.polygons.add(len(quads) // 4); m.polygons.foreach_set("loop_start", np.arange(0, len(quads), 4, dtype=np.int32))
    m.polygons.foreach_set("use_smooth", np.ones(len(quads) // 4, bool)); m.update()
    for k, a in maps.items(): m.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set("value", a.ravel()[i].astype(np.float32))
    m.materials.append(mat); ground = bpy.data.objects.new("land", m); bpy.context.collection.objects.link(ground); n = 4; low = z
    # the coarse sheet: every fourth point, as low as the lowest ground around it
    for axis in (0, 1): low = np.min([np.roll(low, k, axis) for k in range(-n, n + 1)], 0)
    sheet = surface(lambda U, V: np.broadcast_arrays(x[None, ::n], y[::n, None], low[::n, ::n] - .005), len(x[::n]), len(y[::n]), mat=mat, name="land")
    for o in (ground, sheet): o.location = at; o.rotation_euler[2] = turn
def worn_round(s=.01, reach=12):
    """The land for the night. By moonlight the edges that were cut for the path would shine like a kerb, so the ground is worn round there: blurred on the path, less and less beside it.
    Feet have left the tread uneven, which breaks up the light on it."""
    x, y, z, path = (LAND[k] for k in ("x", "y", "z", "path")); soft = z; steps = range(-reach, reach + 1)
    for axis, at in ((0, y[:, None]), (1, x[None])):  # every point takes from its neighbours, the more the nearer they are
        w = [np.exp(-.5 * ((np.roll(at, k, axis) - at) / s) ** 2) * np.roll(np.gradient(at, axis=axis), k, axis) for k in steps]
        soft = sum((v / sum(w)).astype(np.float32) * np.roll(soft, k, axis) for k, v in zip(steps, w))
    z = z + (1 - smooth(path, .03, .09)) * (soft - z); j, i = np.nonzero(path < .02)
    z[j, i] += .0022 * fbm(x[i] * 32, y[j] * 32, octaves=3, seed=14) * (1 - smooth(path[j, i], .008, .02)); return z
def bare_ground(p):
    """Plain ground: pale at its feet, so that the mist over them stays clean, dark higher up, lighter on the crest."""
    low, high, crest, (a, b) = p["ground"]; m = principled(high, rough=.95, spec=.12, sheen=p["velvet"], sheen_rough=.5)
    ramp_on(m, None, [(0, low), ((b - a) / (3 - a), high), (1, crest)], coord="World", lo=a, hi=3.); return m
def cover(m, p):
    """Breaks the plain colour up the way land does: dry earth and soil on the spurs, darker growth in the hollows, uneven grass between, rock where the ground is steep, and the trodden path."""
    # hollow is above 0 on spurs, below 0 in hollows
    b, tree = shader(m); k = Kit(tree); step, noise, times, less = k.step, k.noise, k.times, lambda a, b: k.calc('SUBTRACT', a, b); plain = b.inputs["Base Color"].links[0].from_socket
    rock, hollow = k.read("rock"), k.read("hollow")
    (earth, much_earth), (soil, much_soil), (damp, much_damp), (cliff, crack, much_rock), (track, worn, ragged, fine, least), tufts = (p[q] for q in ("earth", "soil", "damp", "cliff", "track", "tufts"))
    c = k.mix(times(step(noise(1.1, 7, .62, .4), .42, .62), much_earth), plain, earth)                       # broad patches of dry and green
    c = k.mix(times(step(hollow, -.05, -.8), much_damp), c, damp)
    c = k.mix(times(step(noise(30, 6, .72), .38, .66), tufts), c, damp)                                      # tufts, and single plants that are seen only close up
    c = k.mix(times(step(noise(130, 4, .75), .46, .68), tufts), c, damp); c = k.mix(times(step(noise(95, 5, .75), .5, .7), tufts), c, earth)
    c = k.mix(times(step(hollow, 0., .7), step(noise(9, 8, .7, .6), .47, .56), much_soil), c, soil)          # soil shows on the spurs, with a crisp edge
    c = k.mix(times(step(less(rock, times(noise(40, 7, .65), .7)), -.12, .16), much_rock), c, cliff)         # rock, and dark cracks between its beds
    c = k.mix(times(step(rock, .2, .7), step(noise(1, 7, .7, .35, (6, 6, 48)), .46, .62), much_rock), c, crack)
    c = k.mix(times(step(less(k.read("path"), times(noise(24, 5), ragged)), .0035, -.0035), step(noise(fine, 6), .4, .56, least, 1.), worn), c, track)
    dry = step(k.height(), .7, 1.35); k.put(b.inputs["Base Color"], k.mix(dry, plain, c))                    # where thin mist covers it the ground stays plain
    # beds and joints shape the rock too
    stony = step(rock, .15, .5); k.put(bump(m, 1, 0, .025, 8, (6, 6, 48)).inputs["Strength"], stony); k.put(bump(m, 24, 0, .016, 0, (1, 1, .45), "voronoi").inputs["Strength"], times(stony, .7))
    for scale, deep, detail in ((22, .012, 10), (90, .006, 8), (300, .003, 4)): k.put(bump(m, scale, 0, deep, detail).inputs["Strength"], times(dry, p["grain"]))
def hills(m, night):
    """The ridge behind the hut is the same land once more, twice as large, seen from its other side. By day haze covers it and the plain ground is enough.
    At night it stands dark against the mist, so it has finer ground, uneven grass, scrub in the hollows and rock where it is steep, all without gloss."""
    at = (20, 24, -.2)
    if not night: z = LAND["plain"]; land(np.linspace(-26, 26, z.shape[1]), np.linspace(-8.45, 8.45, z.shape[0]), 1.3 * z, m, at); return
    b, tree = shader(m); k = Kit(tree); c = b.inputs["Base Color"].links[0].from_socket; b.inputs["Sheen Weight"].default_value = b.inputs["Specular IOR Level"].default_value = 0
    for name, colour, much in FAR_NIGHT: c = k.mix(k.times(k.read(name), much), c, colour)
    k.put(b.inputs["Base Color"], c); land(LAND["hills_x"], LAND["hills_y"], LAND["hills"], m, at, maps={name: LAND[name] for name, *_ in FAR_NIGHT})

# ---------- grass ----------
def grass(p, blades=1700000, tussocks=45000, strands=26, seed=4):
    """Mountain grass, blade by blade: a short sward and, here and there, tussocks. It is sown only where the camera looks,
    and evenly over the picture, not over the land, so near and far slopes carry the same fine grain."""
    r = np.random.default_rng(seed); x, y, z, rock, path, hollow = (LAND[k] for k in ("x", "y", "z", "rock", "path", "hollow")); X, Y = np.meshgrid(x, y)
    R = np.array([[math.cos(TURN), -math.sin(TURN)], [math.sin(TURN), math.cos(TURN)]])
    patch = lambda x, y, scale, seed: (lambda v: v / v.std())(fbm(x * scale, y * scale, octaves=5, seed=seed)); away, seen, _ = view(x, y, z, AT, TURN)
    # where grass can grow: not on rock, steep faces, the path or under the hut, and not down in the mist
    slope_x, slope_y = np.gradient(z, x, axis=1), np.gradient(z, y, axis=0); hx, hy, _ = LAND["hut"]; size = np.outer(np.gradient(y), np.gradient(x)) / np.maximum(away, 3) ** 2 * seen * (z > .7)
    grow = (1 - .82 * smooth(rock + .12 * fbm(X * 14, Y * 14, octaves=3, seed=10), .14, .45)) * (1 - .7 * smooth(np.hypot(slope_x, slope_y), 2., 3.2))
    grow = grow * smooth(np.hypot(X - hx, Y - hy), .1, .2) * smooth(path + .003 * fbm(X * 9, Y * 9, octaves=3, seed=9), .005, .013)
    z = LAND["worn"]; slope_x, slope_y = np.gradient(z, x, axis=1), np.gradient(z, y, axis=0)  # what they stand on
    def sow(n, grow):
        """n places for plants: row and column of the nearest point of the land, and the exact spot."""
        c = np.cumsum((size * grow).ravel().astype(np.float64)); i = np.searchsorted(c, r.uniform(0, c[-1], n)); j, i = np.divmod(np.minimum(i, z.size - 1), len(x))
        return j, i, x[i] + r.uniform(-.5, .5, n) * np.gradient(x)[i], y[j] + r.uniform(-.5, .5, n) * np.gradient(y)[j]
    # one material for all: the colour runs from dark to pale, darker at the root
    m = principled("#667058", rough=.75, spec=p["shine"]); b, tree = shader(m); k = Kit(tree); ramp = k.node("ValToRGB", {0: k.read("tone")}); [ramp.color_ramp.elements.new(.5) for _ in range(2)]
    for e, at, colour in zip(ramp.color_ramp.elements, (0, .35, .65, 1), p["grass"]): e.position = at; e.color = srgb(colour)
    k.put(b.inputs["Base Color"], k.mix(1., ramp.outputs[0], k.node("MapRange", {0: k.read("root"), 3: p["root"]}).outputs[0], 'MULTIPLY'))
    if p["calm"]:  # by moonlight the blades take the light the way the slope below them does, so the ground reads as land and not as grit
        n = k.node("Mix", {"Factor": p["calm"]}, data_type='VECTOR'); a = [i for i in n.inputs if i.type == 'VECTOR']; k.put(a[0], k.node("NewGeometry").outputs["Normal"])
        k.put(a[1], k.node("Attribute", attribute_name="ground").outputs["Vector"])
        k.put(b.inputs["Normal"], k.node("VectorMath", {0: [o for o in n.outputs if o.type == 'VECTOR'][0]}, operation='NORMALIZE').outputs[0])
    def plant(name, j, i, x_, y_, long_, lean, tone):
        """Blades as curves of four points: they grow half upright, half square to the slope, and hang over the way they lean."""
        n = len(x_); sx, sy = slope_x[j, i], slope_y[j, i]; t = np.array([0, .35, .7, 1.])[None]; up = np.stack([-.35 * sx, -.35 * sy, np.ones(n)], -1); up /= np.linalg.norm(up, axis=1, keepdims=True)
        P = np.stack([x_, y_, z[j, i] + (x_ - x[i]) * sx + (y_ - y[j]) * sy - .0012], -1)[:, None] + up[:, None] * (long_[:, None] * (t - .18 * t * t))[..., None]
        P[..., :2] += (lean * long_[:, None])[:, None] * (t ** 1.7)[..., None]; P[..., 2] -= np.hypot(*lean.T)[:, None] * long_[:, None] * .3 * t * t
        ground = np.stack([-(sx * R[0, 0] + sy * R[0, 1]), -(sx * R[1, 0] + sy * R[1, 1]), np.ones(n)], -1); ground /= np.linalg.norm(ground, axis=1, keepdims=True)
        c = bpy.data.hair_curves.new(name); c.add_curves([4] * n); c.attributes["position"].data.foreach_set("vector", P.astype(np.float32).ravel())
        # never thinner than about half a point of the 4K picture
        thick = np.maximum(.00017 * away[j, i], .0008)[:, None] * np.array([1, .9, .65, .2])[None]
        for name_, kind, where, how, v in (("radius", 'FLOAT', 'POINT', "value", thick), ("tone", 'FLOAT', 'CURVE', "value", tone),
                                          ("root", 'FLOAT', 'POINT', "value", np.broadcast_to(t, (n, 4))), ("ground", 'FLOAT_VECTOR', 'CURVE', "vector", ground)):
            (c.attributes.get(name_) or c.attributes.new(name_, kind, where)).data.foreach_set(how, v.astype(np.float32).ravel())
        c.materials.append(m); o = bpy.data.objects.new(name, c); bpy.context.collection.objects.link(o); o.location = AT; o.rotation_euler[2] = TURN
    broad, small, each, inside, blade = p["vary"]; tone = lambda j, i, x, y: .5 + broad * patch(x, y, 1.1, 1) + small * patch(x, y, 7., 2) + .12 * hollow[j, i]
    trodden = lambda j, i: 1 - p["short"] * (1 - smooth(path[j, i], .01, .06)) * smooth(away[j, i], 6.5, 9.5)
    # the sward
    j, i, u, v = sow(blades, grow); n = blades; long_ = .0062 * np.clip(away[j, i] / 7, .8, 2.2) ** .5 * np.exp(r.normal(0, .3, n)) * (.8 + .3 * smooth(patch(u, v, 5., 3), -1, 1.5)) * trodden(j, i)
    lean = r.normal(0, .5, (n, 2)) + [.25, -.1]; plant("sward", j, i, u, v, long_, lean, tone(j, i, u, v) + r.normal(0, blade, n))
    # the tussocks: a tuft of strands each, short and leaning at its rim
    n, m_ = tussocks, strands; j, i, u, v = sow(n, grow * smooth(patch(X, Y, 2.3, 7) - .6 * hollow, *p["tussocks"])); shade = np.repeat(tone(j, i, u, v) + r.normal(0, each, n), m_) + r.normal(0, inside, n * m_)
    wide = np.repeat(.0125 * np.exp(r.normal(0, .32, n)), m_); j, i, u, v = (np.repeat(a, m_) for a in (j, i, u, v)); a = r.uniform(0, 2 * np.pi, n * m_); rim = np.sqrt(r.uniform(size=n * m_))
    out = np.stack([np.cos(a), np.sin(a)], -1) * rim[:, None]
    plant("tussock", j, i, u + out[:, 0] * wide * .45, v + out[:, 1] * wide * .45, wide * trodden(j, i) * (1.15 - .5 * rim) * r.uniform(.7, 1.1, n * m_), out * .75 + [.2, -.08], shade)
    bpy.context.scene.cycles_curves.shape = 'RIBBONS'

# ---------- the hut ----------
def hut(p, size=(.215, .122, .084), roof=.074):
    """A walker's shelter on the summit, about fifty points wide in the 4K picture: a stone footing, board walls, a pitched board roof, a door, a chimney and two windows. At night one of them is lit."""
    x, y, z = LAND["hut"]; house = bpy.data.objects.new("hut", None); bpy.context.collection.objects.link(house)
    house.location = (x * math.cos(TURN) - y * math.sin(TURN) + AT[0], x * math.sin(TURN) + y * math.cos(TURN) + AT[1], z + AT[2]); house.rotation_euler[2] = math.radians(24); w, d, h = size; low = .013
    def boards(colours, stretch, rough):
        m = principled(colours[0], rough=rough, spec=.2); b, tree = shader(m); k = Kit(tree)
        k.put(b.inputs["Base Color"], k.mix(k.node("MapRange", {0: k.noise(1, 2, .5, 0., stretch), 1: .36, 2: .64}).outputs[0], *colours)); return m
    wood = boards(p["boards"], (75, 75, 4), .85); tiles = boards(p["roof"], (60, 9, 9), .7); stone = boards(p["stone"], (55, 55, 90), .95)
    def solid(V, faces, mat):
        m = bpy.data.meshes.new("hut"); m.from_pydata(V, [], faces); m.update(); m.materials.append(mat); o = bpy.data.objects.new("hut", m); bpy.context.collection.objects.link(o); o.parent = house; return o
    def box(x0, x1, y0, y1, z0, z1, mat): solid([(X, Y, k) for k in (z0, z1) for X, Y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], mat)
    # walls with their gables
    solid([(a * w / 2, b * d / 2, k) for k in (low, h) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [(-w / 2, 0, h + roof), (w / 2, 0, h + roof)],
          [(0, 1, 5, 4), (1, 2, 6, 9, 5), (2, 3, 7, 6), (3, 0, 4, 8, 7)], wood)
    # the footing is laid stone, no two the same height
    r = np.random.default_rng(12)
    for a in np.linspace(-w / 2 - .006, w / 2 + .006, 9):
        for b in (-1, 1): e = r.uniform(.012, .018); box(a - .0145, a + .0145, *sorted((b * (d / 2 - .03), b * (d / 2 + e))), -.06, low + r.uniform(-.004, .005), stone)
    for b in np.linspace(-d / 2 + .02, d / 2 - .02, 4):
        for a in (-1, 1): box(*sorted((a * (w / 2 - .03), a * (w / 2 + r.uniform(.012, .018)))), b - .015, b + .015, -.06, low + r.uniform(-.004, .005), stone)
    # roof, chimney, door
    e = .014; k = roof / (d / 2)
    for b in (-1, 1):
        solid([(a * (w / 2 + e), b * c, h + roof - k * c + up) for up in (0, .007) for a, c in ((-1, 0), (1, 0), (1, d / 2 + e), (-1, d / 2 + e))],
              [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], tiles)
    box(.045, .073, .004, .032, h, h + roof + .03, stone); box(.036, .064, -d / 2 - .0015, -d / 2, low, low + .056, principled("#15140f", rough=.8))
    # windows, and a lamp outside the lit one for its light on the grass
    for c, bright in ((-.074, 0.), (-.012, p["window"])):
        solid([(c + a * .0135, -d / 2 - .0012, h * .6 + b * .0155) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)],
              principled("#0c1214", rough=.2, emission=p["lamp"], emission_strength=bright))
    if not p["window"]: return None
    l = bpy.data.lights.new("lamp", 'POINT'); l.energy = p["spill"]; l.color = srgb(p["lamp"])[:3]; l.shadow_soft_size = .02; o = bpy.data.objects.new("lamp", l); bpy.context.collection.objects.link(o)
    o.parent = house; o.location = (-.012, -d / 2 - .05, h * .55); return o

# ---------- air and light ----------
def mist(p):
    """Air that lies thick in the valley and thins with height, with slow waves and small billows on its upper side. With distance it rises, softens and thickens."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 40, 5)); o = bpy.context.object; o.name = "mist"; o.scale = (160, 160, 12); m = bpy.data.materials.new("mist"); m.use_nodes = True; t = m.node_tree
    t.nodes.clear(); k = Kit(t); calc, times = k.calc, k.times; place = k.node("NewGeometry").outputs["Position"]; at = k.node("SeparateXYZ", {0: place})
    high, fine, drift = p["waves"]; high2, fine2 = p["billows"]; swell = k.node("Mapping", {"Vector": place, "Scale": (1, 1, 1.6), "Location": drift}).outputs[0]
    waves = k.node("TexNoise", {"Vector": swell, "Scale": fine, "Detail": 3, "Roughness": .5}).outputs[0]; billows = k.node("TexNoise", noise_dimensions='4D')
    [k.put(billows.inputs[q], v) for q, v in (("Vector", swell), ("W", p["form"]), ("Scale", fine2), ("Detail", 4), ("Roughness", .55), ("Distortion", .5))]
    h = calc('ADD', at.outputs["Z"], times(calc('SUBTRACT', waves, .5), -high)); h = calc('ADD', h, times(calc('SUBTRACT', billows.outputs[0], .5), -high2))
    far = calc('MINIMUM', calc('MAXIMUM', calc('DIVIDE', calc('SUBTRACT', at.outputs["Y"], 8.), 30.), 0.), 1.)
    e = calc('DIVIDE', calc('SUBTRACT', calc('ADD', times(far, p["rise"]), p["base"]), h), calc('ADD', times(far, p["fall"] * p["soften"]), p["fall"]))
    thick = calc('ADD', calc('ADD', times(calc('EXPONENT', calc('MINIMUM', e, 2.)), p["low"]), p["thin"]), times(far, p["far"]))
    out = k.node("VolumeScatter", {"Color": p["mist"], "Anisotropy": p["forward"], "Density": thick}).outputs[0]
    if p["soot"]: out = k.node("AddShader", {0: out, 1: k.node("VolumeAbsorption", {0: "#000000", 1: times(thick, p["soot"])}).outputs[0]}).outputs[0]
    glow, colour = p["glow"]
    if glow: out = k.node("AddShader", {0: out, 1: k.node("Emission", {0: colour, 1: times(thick, glow)}).outputs[0]}).outputs[0]
    k.node("OutputMaterial", {"Volume": out}); m.cycles.volume_step_rate = .2; o.data.materials.append(m)
def unseen(corners, faces):
    """A sheet that is never seen, it only throws its shadow."""
    m = bpy.data.meshes.new("shade"); m.from_pydata(corners, [], faces); o = bpy.data.objects.new("shade", m); bpy.context.collection.objects.link(o)
    for k in ("camera", "diffuse", "glossy", "transmission", "volume_scatter"): setattr(o, "visible_" + k, False)
def shade_tuft(way, at=(.12, -7.9, 2.23), half=.3):
    """In the black lower right corner the moon would still reach one tuft of grass, and the eye would go there. A small sheet just above it, square to the light, keeps it dark."""
    way = Vector(way).normalized(); turn = way.to_track_quat('Z', 'Y'); unseen([Vector(at) - .4 * way + turn @ Vector((a * half, b * half, 0)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(0, 1, 2, 3)])
def shade_hill(way):
    """The hill outside the picture: an upright sheet with a rough upper edge."""
    way = np.array(way); run = np.hypot(*way[:2]); e = way[:2] / run; fall = -way[2] / run; across = np.array([-e[1], e[0]]); across = across if across[1] > 0 else -across
    back, s = -9., np.linspace(SHADE[0][0], SHADE[-1][0], 900); n = len(s)
    k = np.hanning(61); edge = np.convolve(np.pad(np.interp(s, *np.array(SHADE).T), 30, mode="edge"), k / k.sum(), "valid") + .02 * fbm(s * 2.2, s * 0, octaves=5, seed=6); top = edge - fall * (back + 2.07)
    unseen([(*(e * back + across * a), z) for a, z in zip(s, top)] + [(*(e * back + across * a), -2.) for a in s], [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)])
def filters(p, lamp):
    """What a photographer would screw on the lens: graduated filters that quieten the left side, the top edge and the lower corners.
    Then the soft glow that damp air puts round a lamp, and the grain of film, about one level in 255, which keeps the soft tones from banding."""
    s = bpy.context.scene; w, h = map(int, (sys.argv[sys.argv.index("--size") + 1] if "--size" in sys.argv else "1280x720").split("x")); U, V = np.meshgrid((np.arange(w) + .5) / w, (np.arange(h) + .5) / h)
    s.use_nodes = True; t = s.node_tree; t.nodes.clear()
    def layer(picture, rgb, how):
        a = np.ones((h, w, 4), np.float32); a[..., :3] = np.stack(rgb, -1); i = bpy.data.images.new(how, w, h, float_buffer=True, is_data=True); i.pixels.foreach_set(a.ravel()); i.pack(); i.buffers_free()  # only the packed one stays, until it is needed
        n = t.nodes.new("CompositorNodeImage"); n.image = i; m = t.nodes.new("CompositorNodeMixRGB"); m.blend_type = how; t.links.new(picture, m.inputs[1]); t.links.new(n.outputs[0], m.inputs[2])
        return m.outputs[0]
    grain = 1 + .02 * np.random.default_rng(5).normal(size=U.shape); left, top, foot = 1 - ease(U, 0, .62), ease(V, .74, 1.04), (1 - ease(V, -.1, .24)) * (1 - ease(U, .2, .55))
    corner = 1 + (p["corner"] - 1) * ease(U, .84, .95) * (1 - ease(V, .02, .14))
    picture = layer(t.nodes.new("CompositorNodeRLayers").outputs["Image"],
                    [grain * corner * (1 + (a - 1) * left) * (1 + (b - 1) * top) * (1 + (c - 1) * foot) for a, b, c in zip(p["left"], p["top"], p["foot"])], 'MULTIPLY')
    if lamp:
        from bpy_extras.object_utils import world_to_camera_view
        bpy.context.view_layer.update(); q = world_to_camera_view(s, s.camera, lamp.matrix_world.translation); wide, much = p["halo"]; d = np.hypot((U - q.x) * w / h, V - q.y) / wide
        f = much * np.maximum(1 / (1 + (d * 6) ** 2) - 1 / 37, 0) * np.clip(1 - d, 0, 1); picture = layer(picture, [f * c for c in srgb("#ffb469")[:3]], 'ADD')
    t.links.new(picture, t.nodes.new("CompositorNodeComposite").inputs[0])

def build(night):
    p = NIGHT if night else DAY; near = bare_ground(p); far = near.copy(); cover(near, p)
    # Whatever is made with bpy.ops comes first: each such call makes Blender work through the whole scene, which takes time and memory once the land and the grass are in it.
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 60, -.03)); bpy.context.object.data.materials.append(principled(p["ground"][0], rough=1, spec=0)); mist(p)  # the valley floor and the mist over it
    lamp = hut(p); camera(EYE, TARGET, LENS); filters(p, lamp); grade(*p["film"])
    LAND["worn"] = worn_round() if night else LAND["z"]
    hills(far, night); land(LAND["x"], LAND["y"], LAND["worn"], near, AT, TURN, {k: LAND[k] for k in ("hollow", "path", "rock")}); grass(p); LAND.clear()  # Blender has its own copy now
    # the open sky lights the shaded ground, but not the air: that would turn the mist grey
    c = bpy.data.collections.new("ground"); [c.objects.link(o) for o in bpy.context.scene.objects if o.name.split(".")[0] in ("land", "sward", "tussock", "hut") and o.type != 'EMPTY']
    sun(*p["fill"], 120).light_linking.receiver_collection = c; sun(*p["light"]); low, high, strength = p["sky"]; world(low, high, strength, p["air"], p["air"])
    (shade_tuft if night else shade_hill)(p["light"][0])

run(build)
