"""Felt edge: one very thick sheet of grey wool felt, cut once in a long sweep, with a red wool cord lying in the foot of the cut.

By day a low sun from behind grazes the top and lays a blade of light on the cut, which closes where the wall turns away.
By night a low, cool lamp rakes across the same cut, catches the fibres of its lip and lets go at the turn.
The wool is real geometry: solid sheets with more than two million single fibres on them. Everything is made of numbers here, no picture files, nothing to prepare.
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from studio import *

# ---------- the picture in numbers ----------
# lamp     the main light: compass angle and height in degrees, distance, size, power, colour, and the point it is aimed at
# across   its opening, sideways in metres around that point: from, to, softness of the one border, softness of the other
# up       the same in height. tilt turns the opening, in degrees
# corner   a second, fainter opening that lies level across the top left of the picture: where it begins, where it is full, how much it lets through. None: there is none
# sky      even light from all around: colour from above, from below, brightness
# swell    how strongly the slow hollows in the felt show
# cord     extra light that falls on the cord alone: direction, strength, colour, softness in degrees; shaded tells whether the felt may stand in its way
# wall     the same for the felt without its loose fibres. None: no such light
# room     warm light the room gives back into the shade: power, colour. None: no such light
CAMERA = dict(loc=(1.6, -9., 7.4), target=(.2, .2, .4), lens=50, fstop=.32, focus=(.45, .45, 1.1))             # very shallow focus on the turn of the lip, as in a close-up of something small
DAY = dict(
    lamp=(51., 13., 28., 1.25, 68., "#ffe5c9", (-.4, -1., 0.)), across=(-3., 9., 3., .5), up=(-9., 1.5, .6, .38), tilt=-11.,      # shade lies across the left, where the icons are ...
    corner=(-3.7, .5, .76), sky=("#aabcd0", "#2c3440", 1.7), swell=.2,                                          # ... but not along the top, so that a bar up there has even light behind it
    cord=((-1, .1, -.5), 2., "#a9c3e6", 45), shaded=True, wall=None, room=(90., "#ffcf9f"))                     # a cool light gives every twist of the cord a light and a dark side
NIGHT = dict(
    lamp=(35., 6., 18., 1.2, 49., "#b9cfe6", (.85, .35, .9)), across=(-1.9, 1.25, 2.4, 1.7), up=(-9., 9., 1., 1.), tilt=0.,       # widest at the turn, running out towards the foot, the left and the top corner
    corner=None, sky=("#34465f", "#0c121c", 3.9), swell=.07,
    cord=((.2, -.4, -.85), 5., "#ffdcd6", 10), shaded=False, wall=((-.4, .9, -.1), 2.2, "#2a4a74", 60), room=None)                # the cord stays red where the lamp does not reach, and the shaded wall stays blue instead of black

WOOL, FLECKS = ("#434548", "#9b9994"), ("#ece6da", "#1c1e21")          # darkest and lightest fibre, and the few that stand out
CORD, CORE = ("#862a20", "#b24c3b"), "#4c1810"                         # the same for the cord, and the wool deep in its twist
CUT = [(-.45, -6.6), (-.1, -3.4), (-.25, -.1), (1.2, 2.3), (4.7, 3.9), (14, 5.)]                                # the sweep of the knife seen from above: guiding points of one Bezier curve
BACK = np.array([-.8, .6])                                             # the way from the cut into the upper sheet
FLOOR, THICK, ROUND = .35, 1.15, .09                                   # top of the lower sheet, thickness of a sheet, radius of its shoulder
CALM, LEFT = .9, (-.4, -1.9)                                           # how much quieter the felt gets behind the icons, and between which x it gets there

# ---------- curves ----------
def sweep(points, n=1500):
    """One smooth Bezier curve, its points evenly spaced along its length."""
    P = np.array(points, float); m = len(P) - 1; t = np.linspace(0, 1, 4000)[:, None]; C = sum(math.comb(m, i) * t**i * (1 - t)**(m - i) * P[i] for i in range(m + 1))
    way = lengths(C); s = np.linspace(0, way[-1], n); return np.stack([np.interp(s, way, C[:, k]) for k in (0, 1)], 1)
def lengths(C): return np.r_[0, np.cumsum(np.hypot(*np.diff(C, axis=0).T))]
def unit(v): return v / np.linalg.norm(v, axis=1)[:, None]
def frame(C):
    """Direction of a curve at each of its points, and the direction out of the sheet."""
    t = unit(np.gradient(C, axis=0)); return t, np.stack([t[:, 1], -t[:, 0]], 1)
def behind(C, B):
    """How far each point lies behind the cut, measured square to it (exact close to the edge, where it matters)."""
    along = np.array([-BACK[1], BACK[0]]); s = C @ along; o = np.argsort(s); q = B @ along
    return (B @ BACK - np.interp(q, s[o], (C @ BACK)[o])) * np.interp(q, s[o], abs(frame(C)[1] @ BACK)[o])
# height of the slow waves in sheet k (0 the lower one, 1 the upper one): no thick felt lies perfectly flat
def rolling(x, y, k): return .010 * fbm(x * .55, y * .55, octaves=2, seed=40 + k)

def seen(P, margin=1.08):
    """Which points are inside the picture. Fibres are only made there."""
    size = sys.argv[sys.argv.index("--size") + 1] if "--size" in sys.argv else "1280x720"; w, h = map(int, size.split("x")); half = 18 / CAMERA["lens"] * margin
    eye = np.array(CAMERA["loc"]); ahead = np.array(CAMERA["target"]) - eye; ahead /= np.linalg.norm(ahead); right = np.cross(ahead, [0, 0, 1]); right /= np.linalg.norm(right); up = np.cross(right, ahead)
    q = P - eye; deep = q @ ahead; return (abs(q @ right) < deep * half * min(1, w / h)) & (abs(q @ up) < deep * half * min(1, h / w)) & (deep > 0)

# ---------- materials ----------
def node(t, kind, inputs={}, out=0, **settings):
    """One shader node. An input may be a number, a colour or the output of another node."""
    n = t.nodes.new("ShaderNode" + kind)
    for k, v in settings.items(): setattr(n, k, v)
    for k, v in inputs.items(): t.links.new(v, n.inputs[k]) if hasattr(v, "links") else setattr(n.inputs[k], "default_value", v)
    return n.outputs[out]
def fade(t, v, lo, hi, a=0., b=1.): return node(t, "MapRange", {0: v, 1: lo, 2: hi, 3: a, 4: b}, interpolation_type='SMOOTHERSTEP')      # a to b while v goes from lo to hi

def felt(dark, light, name, swell=0.):
    """The body of the wool under its fibres: matte, with a dense fine tooth, slow hollows from the fulling and soft clouds in the dye. Clouds and hollows die down behind the icons."""
    m = principled(dark, rough=.95, spec=.12, sheen=.15, sheen_rough=.6, sheen_tint=light, name=name); p, t = shader(m)
    hollows = [(bump(m, 2.6, swell, .06, detail=2), swell), (bump(m, 17, swell * .8, .010, detail=3), swell * .8)] if swell else []; bump(m, 160, .12, .003, detail=4)
    place = node(t, "NewGeometry", out="Position"); x = node(t, "SeparateXYZ", {0: place}); clouds = node(t, "TexNoise", {"Vector": place, "Scale": 1.1, "Detail": 5.})
    clouds = node(t, "Mix", {0: fade(t, x, *LEFT, 0., CALM), 2: clouds, 3: .5}); cloudy = tuple(a * .75 + b * .25 for a, b in zip(srgb(dark), srgb(light)))
    t.links.new(node(t, "Mix", {0: clouds, 6: srgb(dark), 7: cloudy}, 2, data_type='RGBA'), p.inputs["Base Color"])
    for b, strength in hollows: t.links.new(fade(t, x, *LEFT, strength, strength * (1 - CALM)), b.inputs["Strength"])
    return m
def fibre(dark, light, name, flecks=(), through=.7):
    """Every fibre takes its own shade between dark and light; a few are flecks. Light passes through them, so an edge lit from behind glows."""
    m = principled(dark, rough=.85, spec=.18, name=name); p, t = shader(m); shade = node(t, "ValToRGB", {0: node(t, "HairInfo", out="Random")}); e = shade.node.color_ramp.elements
    e[0].color = srgb(dark); e[1].color = srgb(light); e[1].position = .9
    for i, c in enumerate(flecks): e.new(.93 + .035 * i).color = srgb(c)
    t.links.new(shade, p.inputs["Base Color"]); t.links.new(node(t, "MixShader", {0: through, 1: p.outputs[0], 2: node(t, "BsdfTranslucent", {"Color": shade})}), t.nodes["Material Output"].inputs[0]); return m

# ---------- fibres ----------
def strands(rng, start, way, up, length, points=6, curl=6., lift=.0016):
    """Fibres as rows of points. Each leaves its start, bends sideways by its own amount and rises a hair above the surface."""
    n = len(start); side = np.cross(up, way); bend = rng.normal(0, curl, n) * length; phase = rng.uniform(0, 6.28, n); high = rng.uniform(.1, 1, n) * lift; out = np.zeros((n, points, 3)); q = start.copy()
    for i, s in enumerate(np.linspace(0, 1, points)):
        out[:, i] = q + up * (high * np.sin(np.pi * s * .8 + .15 + .2 * np.sin(phase)))[:, None]
        turn = bend * s + .5 * np.sin(5 * s + phase); q = q + (way * np.cos(turn)[:, None] + side * np.sin(turn)[:, None]) * (length / (points - 1))[:, None]
    return out
def hairs(P, radius, mat, name):
    """Hands the rows of points to Blender as hair, each thinning out towards its tip."""
    n, k = P.shape[:2]; h = bpy.data.hair_curves.new(name); h.add_curves([k] * n); h.position_data.foreach_set("vector", P.astype(np.float32).ravel()); h.materials.append(mat)
    a = h.attributes.get("radius") or h.attributes.new("radius", "FLOAT", "POINT"); a.data.foreach_set("value", (radius[:, None] * np.linspace(1, .45, k)).astype(np.float32).ravel())
    o = bpy.data.objects.new(name, h); bpy.context.collection.objects.link(o); return o

def nap(rng, cut, z, k, mat, upper):
    """Fibres lying on top of a sheet, loosely combed and in uneven patches: on the upper sheet behind the cut, on the lower one in front of it."""
    n = 50700 * 20 * 15; B = np.c_[rng.uniform(-10, 10, n), rng.uniform(-6, 9, n)]; luck = rng.random(n) if upper else np.ones(n)      # 50700 fibres a square metre, over more ground than the picture shows
    ok = seen(np.c_[B, np.full(n, z)]); B, luck = B[ok], luck[ok]; w = behind(cut, B); far = np.clip(w / 2.4, 0, 1) ** .7 if upper else np.zeros(len(B))
    ok = (w > ROUND * .9) & (luck > far * .35) if upper else w < .04; B, far, w = B[ok], far[ok], w[ok]      # full by the cut, sparser and finer far from it
    patch = .5 + .5 * fbm(B[:, 0] * 1.3, B[:, 1] * 1.3, octaves=4, seed=80 + k); ok = rng.random(len(B)) < .45 + .75 * patch; B, far, w, patch = B[ok], far[ok], w[ok], patch[ok]; n = len(B)
    comb = 2.4 + 2.2 * fbm(B[:, 0] * .8, B[:, 1] * .8, octaves=3, seed=90 + k) + rng.normal(0, 1.1, n) + np.pi * rng.integers(0, 2, n)
    length = (rng.lognormal(-2.9, .6, n) * (.7 + .6 * patch)).clip(.015, .34)
    if upper: length = np.minimum(length, .015 + .8 * np.clip(w, 0, 2.4))      # nothing long may hang over the lip
    P = strands(rng, np.c_[B, z + rolling(B[:, 0], B[:, 1], k)], np.c_[np.cos(comb), np.sin(comb), np.zeros(n)], np.tile([0., 0, 1], (n, 1)), length, curl=7.5, lift=.0002); radius = rng.uniform(.0002, .0004, n) * (1 - .62 * far)
    calm = np.clip((B[:, 0] - LEFT[0]) / (LEFT[1] - LEFT[0]), 0, 1); calm = CALM * calm * calm * (3 - 2 * calm)      # behind the icons the thick patches are thinned down to the others
    ok = np.random.default_rng(5).random(n) < 1 - calm * (1 - np.minimum(1, .55 / (.45 + .75 * patch).clip(.45, 1))); return hairs(P[ok], radius[ok], mat, "nap")
def fray(rng, C, z, k, mat, amount=17000):
    """Short fibres standing off the cut: most on the face, a few on its rounded shoulder, where they catch the light."""
    t, out = frame(C); n = int(amount * lengths(C)[-1]); i = rng.integers(0, len(C), n); shoulder = rng.random(n) < .075
    lean = np.where(shoulder, rng.random(n) * np.pi / 2, np.pi / 2); high = np.where(shoulder, THICK - ROUND + ROUND * np.cos(lean), rng.uniform(.02, 1, n) * (THICK - ROUND))      # lean: 0 on the flat top, a right angle on the face
    B = C[i] + out[i] * (ROUND * np.sin(lean) - ROUND)[:, None]; P = np.c_[B, z + high + rolling(B[:, 0], B[:, 1], k)]; ok = seen(P); P, i, lean = P[ok], i[ok], lean[ok]; n = len(P); face = lean >= 1.3
    up = np.c_[out[i] * np.sin(lean)[:, None], np.cos(lean)]; way = np.c_[t[i], np.zeros(n)] * rng.choice([-1, 1], n)[:, None] + up * np.where(face, abs(rng.normal(0, .4, n)), .16)[:, None]
    way[:, 2] += rng.normal(0, .25, n) * face; return hairs(strands(rng, P, unit(way), up, rng.lognormal(-3.3, .5, n).clip(.012, .09), curl=11., lift=np.where(face, .003, .0006)), rng.uniform(.00025, .00055, n), mat, "fray")

# ---------- felt and cord ----------
def sheet(C, top, k, mat, depth):
    """A solid sheet behind the curve C: flat top, soft shoulder, slightly pinched cut face, soft lower lip. outline is that edge from top to bottom, lines are the rows of points from far back over the edge and down."""
    a = np.linspace(0, np.pi / 2, 9); down = np.linspace(0, 1, 26)[1:-1]; face = THICK - 2 * ROUND; out = frame(C)[1]; s = np.linspace(0, 1, len(C)) * 26; shaky = .003 * fbm(s, s * 0, octaves=4, seed=60 + k)      # the knife is never perfectly steady
    outline = [(ROUND * np.sin(q) - ROUND, ROUND * np.cos(q) - ROUND) for q in a] + [(-.012 * np.sin(np.pi * q), -ROUND - face * q) for q in down] + [(ROUND * np.cos(q) - ROUND, -ROUND - face - ROUND * np.sin(q)) for q in a]
    lines = [(C - out * ROUND + BACK * d, 0) for d in np.r_[depth, np.arange(depth - .2, .15, -.07), .1, .05]] + [(C + out * (o + shaky * min(1, i / 9))[:, None], z) for i, (o, z) in enumerate(outline)]
    A = np.array([np.c_[B, top + z + rolling(B[:, 0], B[:, 1], k)] for B, z in lines]); return surface(lambda u, v: (A[..., 0], A[..., 1], A[..., 2]), A.shape[1], A.shape[0], mat=mat, name="sheet")

def cord(rng, C, z, mat, fuzz, deep, R=.038, turn=.34):
    """A cord of three twisted plies in the foot of the cut, with a little slack and short fuzz along every ply. R is its radius, turn the length of one full twist. Returns all its parts."""
    way = lengths(C); m = int(way[-1] / .006); s = np.linspace(0, way[-1], m); out = frame(C)[1]; C, out = [np.stack([np.interp(s, way, A[:, i]) for i in (0, 1)], 1) for A in (C, out)]; zero = s * 0; parts = []
    slack = .010 * np.clip(fbm(s * .9, zero, octaves=3, seed=7) + .25, 0, 1); lift = .004 * np.clip(fbm(s * 1.4, zero + 3, octaves=2, seed=8), 0, 1)      # it does not quite touch the wall, nor the floor
    middle = np.c_[C + out * (R * .72 + slack)[:, None], z + R * .95 + lift + rolling(C[:, 0], C[:, 1], 0)]; side = np.c_[out, zero]; up = np.tile([0., 0, 1], (m, 1)); twist = 2 * np.pi * s / turn + .5 * fbm(s * .7, zero, octaves=2, seed=9)
    for q in range(3):      # each ply is a tube wound round the middle: c its centre line, n1 and n2 square to it, r its uneven radius
        a = twist + q * 2.0944; c = middle + (side * np.cos(a)[:, None] + up * np.sin(a)[:, None]) * R * .5; along = unit(np.gradient(c, axis=0)); n1 = unit(np.cross(along, up)); n2 = np.cross(n1, along); r = R * .53 * (1 + .05 * fbm(s * 5, zero + q, octaves=3, seed=20 + q))
        g = np.linspace(0, 2 * np.pi, 21)[:-1, None, None]; V = c + (n1 * np.cos(g) + n2 * np.sin(g)) * r[:, None]; parts.append(surface(lambda u, v: (V[..., 0].T, V[..., 1].T, V[..., 2].T), 20, m, mat=mat, close_u=True, name="ply"))
        i = rng.integers(0, m, int(44000 * way[-1] / 3)); i = i[seen(middle[i])]; n = len(i); g = rng.uniform(0, 6.283, n)[:, None]; off = n1[i] * np.cos(g) + n2[i] * np.sin(g); P = c[i] + off * r[i][:, None]      # the fuzz starts on the ply ...
        d = unit(along[i] + np.cross(off, along[i]) * rng.normal(.45, .16, n)[:, None] + off * abs(rng.normal(0, .10, n))[:, None]); loose = rng.random(n) < .03; d[loose] += off[loose] * .5      # ... and follows the twist, but for a few loose ends
        S = strands(rng, P, unit(d), off, rng.lognormal(-3.1, .4, n).clip(.015, .12), curl=4.); radius = rng.uniform(.0003, .0008, n); inside = np.linalg.norm(P - middle[i], axis=1) + rng.normal(0, .05, n) * R < R * .86      # wool deep in the twist is darker
        parts += [hairs(S[~inside], radius[~inside], fuzz, "fuzz"), hairs(S[inside], radius[inside], deep, "deep")]
    return parts

# ---------- light ----------
def lamp(S):
    """One lamp a long way off, seen through an opening with soft borders, the way a window cuts sunlight. The opening is part of the lamp: it sends its own strength in every direction."""
    turn, height, away, size, power, colour, target = S["lamp"]; a, e = np.radians([turn, height]); ahead = -Vector((np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e))); right = ahead.cross(Vector((0, 0, 1))).normalized(); up = right.cross(ahead)
    l = area(Vector(target) - ahead * away, target, (size, size), power * np.pi * away ** 2, colour, 170); l.data.use_nodes = True; t = l.data.node_tree; ray = node(t, "NewGeometry", out="Incoming")
    part = lambda v: node(t, "VectorMath", {0: ray, 1: v}, "Value", operation='DOT_PRODUCT'); calc = lambda op, x, y: node(t, "Math", {0: x, 1: y}, operation=op); straight = part(ahead)
    metres = lambda v: calc('MULTIPLY', calc('DIVIDE', part(v), straight), away)      # how far a ray passes from the target, measured along v
    between = lambda v, lo, hi, soft_lo, soft_hi: calc('MULTIPLY', fade(t, v, lo - soft_lo, lo + soft_lo), fade(t, v, hi - soft_hi, hi + soft_hi, 1., 0.))
    c, s = math.cos(math.radians(S["tilt"])), math.sin(math.radians(S["tilt"])); light = calc('MULTIPLY', between(metres(right * c + up * s), *S["across"]), between(metres(up * c - right * s), *S["up"]))
    if S["corner"]:
        begin, full, most = S["corner"]; second = calc('MULTIPLY', calc('MULTIPLY', fade(t, metres(right - up * 4.19), begin, full), fade(t, metres(right), .5, 3.)), most)      # 4.19: at this slope its border runs level in the picture
        light = calc('SUBTRACT', 1., calc('MULTIPLY', calc('SUBTRACT', 1., light), calc('SUBTRACT', 1., second)))      # light through either opening, never more than full
    t.links.new(light, t.nodes["Emission"].inputs["Strength"])
def only(light, things, shaded=True):
    """The light falls on these things and on nothing else. shaded=False: nothing else can throw a shadow on them either."""
    c = bpy.data.collections.new("lit"); [c.objects.link(o) for o in things]; light.light_linking.receiver_collection = c
    if not shaded: light.light_linking.blocker_collection = c

# ---------- film ----------
def film(bright=1.35, dark=.85):
    """Fine grain of one colour, laid over the finished picture before it is rounded to 8 bit: about 1.3 levels of 255, less in the deepest tones. It keeps the soft-focus wool looking like a lens and the long slopes free of steps."""
    scene = bpy.context.scene; r = scene.render; deep = r.filepath + ".16.png"; r.image_settings.color_depth = '16'; r.dither_intensity = 0.; bpy.data.images["Render Result"].save_render(deep, scene=scene)
    i = bpy.data.images.load(deep); i.colorspace_settings.name = "Non-Color"; w, h = i.size; a = np.empty(w * h * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(h, w, 4); os.remove(deep)
    g = np.random.default_rng(29).normal(0, 1, (h + 2, w + 2)).astype(np.float32); g = g[:, 1:-1] + .32 * (g[:, :-2] + g[:, 2:]); g = g[1:-1] + .32 * (g[:-2] + g[2:]); g /= g.std()      # a grain is a little wider than one dot of the picture
    tone = np.clip(a[..., :3] @ np.array([.2126, .7152, .0722], np.float32) / .22, 0, 1); g *= dark + (bright - dark) * tone * tone * (3 - 2 * tone); a[..., :3] = np.round(np.clip(a[..., :3] * 255 + g[..., None], 0, 255)) / 255; a[..., 3] = 1
    o = bpy.data.images.new("picture", w, h); o.pixels.foreach_set(a.ravel()); o.filepath_raw = r.filepath; o.file_format = 'PNG'; o.save()

# ---------- all together ----------
def build(night):
    S = NIGHT if night else DAY; rng = np.random.default_rng(11); cut = sweep(CUT); y = np.linspace(22, -22, 900)[:, None]
    wool, wisp = felt(*WOOL, "wool", S["swell"]), fibre(*WOOL, "wool fibre", FLECKS); yarn, fuzz, deep = felt(CORE, CORD[0], "cord"), fibre(*CORD, "cord fibre", through=.15), fibre(CORE, CORD[0], "deep cord fibre", through=.1)
    lower = sheet(np.hstack([y * -BACK[1], y * BACK[0]]) - BACK * 13, FLOOR, 0, wool, 30.); nap(rng, cut, FLOOR, 0, wisp, upper=False); string = cord(rng, cut, FLOOR, yarn, fuzz, deep)      # the lower sheet begins far in front of the picture
    upper = sheet(cut, FLOOR + THICK, 1, wool, 16.); nap(rng, cut, FLOOR + THICK, 1, wisp, upper=True); lip = fray(rng, cut, FLOOR, 1, wisp)
    lamp(S); above, below, strength = S["sky"]; world(below, above, strength=strength, mid=-.1); only(sun(*S["cord"]), string, S["shaded"])
    if S["wall"]: only(sun(*S["wall"]), [lower, upper, lip])
    if S["room"]: area((5., -9., 3.), (1.5, .5, .8), (7, 5), *S["room"])
    camera(**CAMERA)
run(build, samples=256); film()
