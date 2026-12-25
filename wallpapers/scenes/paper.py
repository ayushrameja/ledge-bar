"""Torn paper: a sheet of heavy cotton paper, torn along its front, curls up from a red table. We look at the tear and at the underside below it.

By day a low sun from the front makes the torn cotton the brightest thing, and the lifted edge throws a soft shadow on the open sheet behind it. By night the moon does the same in blue, and a small warm lamp glows on the curl.
Everything is made of numbers here: the bend of the sheet, the tear with its fibres, the grain, the light. No picture files, nothing to prepare. One unit is a centimetre.
"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from functools import lru_cache
from studio import *

# ---------- the picture in numbers ----------
CAMERA = dict(loc=(10.5, -15.5, 6.2), target=(1.9, .8, 1.), lens=75, shift=(0, .10), fstop=.34); SHARP = 3.      # SHARP: the lens is focused on the tear at this x
THICK = .13; ROUND = math.pi * THICK * .45      # thickness of the sheet, and the way round its torn edge from the underside to the top
APEX, LIFT = (-7.3, -3.2), math.radians(36)     # the lift fans out of this point; paper to the left of this direction lies flat
TEAR = [(-1, 0), (1, -.06), (2.4, .08), (3.1, -.05), (3.9, .16), (5.2, .06), (6.4, -.06), (7.4, .05), (14, 0)]      # the torn line: x, and how far it strays from straight
END = [(-1, -.9), (.5, -.3), (1.5, -.7), (2.6, .7), (4, .6), (5.5, 2.), (8, 2.6)]      # the same for the far right end. It is outside the picture, but its shadow is not
FOLDS = [(0, 0), (12, .2), (22, -.15), (36, 0), (52, -.05), (66, -.05), (84, .13), (102, -.05), (122, -.17), (134, -.12), (150, 0)]      # soft folds: direction seen from APEX in degrees, and slope

# face, buried   colour of the paper's surface, and of the threads lying deepest in the tear
# grain, rag     depth of the fine felt, and of three coarser bumps in the paper: size (more is finer), depth, detail
# glow           share of the light that goes through the sheet
# table          the red: colour as seen, colour it throws back at the paper, and a floor so that it never turns black
# sun            the big soft light, sun or moon, for paper and table: direction, strength, colour, its own size in degrees
# edge           the same light once more for the torn threads only, from further round and small, so that each thread throws its own shadow
# fade           how much of both is taken away towards the left of the picture
# lamp           place, target, size, power, colour, cone in degrees; table_lamp: power and colour of the weaker, redder share that the table gets
# card           a black card in front of one light: which, picture places (0..1 from the top left) its shadow line passes on the left and on the right, how far it stands from the paper towards the light (0..1)
# fill           a weak light from the side, so that the night shadow has a slope inside it
# sky            colour and strength;  exposure: of the whole picture
DAY = dict(
    face="#e4dfd7", buried="#e6e3df", grain=.5, rag=[(1.3, .015, 2), (3.5, .012, 3), (11, .006, 3)], glow=.12, table=("#64131e", "#665856", .07),
    sun=((-.6, .8, -.215), 13., "#ffdfba", 7.5), edge=((-.82, .55, -.19), 14.04, "#ffdfba", 2.2), fade=.30, lamp=None, fill=None,
    card=("sun", (0, 1.22), (1, .66), .12), sky=("#b0bccf", .40), exposure=.3)
NIGHT = dict(
    face="#e9e4dc", buried="#fbf9f5", grain=.25, rag=[(1.3, .015, 2), (3.5, .006, 3), (11, .003, 3)], glow=0., table=("#5c1c28", "#4a2a24", .10),
    sun=((-.67, .73, -.235), 1.95, "#8bafda", 7.), edge=((-.70, .69, -.24), 2.0475, "#8bafda", 2.6), fade=.25,
    lamp=((14.2, -2.6, 2.4), (7.6, 1.2, -.42), (2, 2), 195, "#ffd27c", 40), table_lamp=(117, "#ffa890"), fill=((.8, .5, -.3), .5, "#5f86c0", 30.),
    card=("lamp", (0, 1.05), (1, .82), .35), sky=("#243a5e", .28), exposure=.35)
COTTON = "#fbf9f5"      # the torn core and its threads: whiter than the face of the sheet

# ---------- chance ----------
TILE, DOTS = 12., 2048      # side of a noise tile in centimetres and in points
@lru_cache(None)
def tile(lo, hi, seed):
    """Random bumps that are only lo to hi centimetres wide. The tile repeats without a seam, its spread is 1."""
    f = np.fft.fftfreq(DOTS, TILE / DOTS); k = np.hypot(f[None, :], f[:, None]) + 1e-9; keep = np.exp(-(k * lo) ** 2) * (1 - np.exp(-(k * hi) ** 2))
    t = np.fft.ifft2(np.fft.fft2(np.random.default_rng(seed).standard_normal((DOTS, DOTS))) * keep).real; return (t / t.std()).astype(np.float32)
def bumps(lo, hi, seed, x, y):
    """Height of such a tile at any place, blended between its points."""
    t = tile(lo, hi, seed); x = (x / TILE % 1) * DOTS; y = (y / TILE % 1) * DOTS; i = np.floor(x).astype(int); j = np.floor(y).astype(int); a = x - i; b = y - j; i %= DOTS; j %= DOTS; i2 = (i + 1) % DOTS; j2 = (j + 1) % DOTS
    return t[j, i] * (1 - a) * (1 - b) + t[j, i2] * a * (1 - b) + t[j2, i] * (1 - a) * b + t[j2, i2] * a * b

MAT, SPAN = 3072, 5.      # side of the felt in points and in centimetres
def even(h): return np.tanh(h / h.std() * .6) * .5 + .5      # heights to 0..1, the highest and lowest pressed flat
@lru_cache(None)
def felt():
    """Matted cotton seen from above: 160,000 short curling fibres laid over each other, as a height tile."""
    n, k = 160000, 220; r = np.random.default_rng(9); length = r.gamma(3., .13, n) * MAT / SPAN; start = r.uniform(0, 6.283, n); curl, wave = r.normal(0, 1.6, n), r.normal(0, .8, n)
    phase = r.uniform(0, 6, n); x0, y0 = r.uniform(0, MAT, n), r.uniform(0, MAT, n); weight = r.uniform(.3, 1., n); q = np.linspace(0, 1, k)[None]; h = np.zeros(MAT * MAT)
    for part in np.array_split(np.arange(n), 16):      # each fibre is walked in k small steps and leaves its weight where it passes
        c = lambda v: v[part][:, None]; a = c(start) + c(curl) * q + c(wave) * np.sin(q * 6 + c(phase)); step = c(length) / k
        x = c(x0) + np.cumsum(np.cos(a), 1) * step; y = c(y0) + np.cumsum(np.sin(a), 1) * step
        h += np.bincount(((y.astype(np.int64) % MAT) * MAT + x.astype(np.int64) % MAT).ravel(), np.broadcast_to(c(weight) * step, x.shape).ravel(), MAT * MAT)
    k = frequencies(); h = np.fft.ifft2(np.fft.fft2(h.reshape(MAT, MAT)) * np.exp(-(k * .0075) ** 2)).real; return even(h - h.mean())
def frequencies(): f = np.fft.fftfreq(MAT, SPAN / MAT); return np.hypot(f[None, :], f[:, None])
def felt_picture():
    """The felt as a Blender image for the materials. Only its fine tooth: wider dents would look like worms."""
    h = even(np.fft.ifft2(np.fft.fft2(felt()) * (1 - np.exp(-(frequencies() * .10) ** 2))).real); return image("felt", h)
def image(name, grey):
    h, w = grey.shape; i = bpy.data.images.new(name, w, h, float_buffer=True, is_data=True); dots = np.ones((h, w, 4), np.float32); dots[..., :3] = grey[..., None]; i.pixels.foreach_set(dots.ravel()); i.update(); return i

# ---------- the bend of the sheet ----------
class Cone:
    """A flat sheet bent the way a real corner lifts: along straight lines that fan out of one point, without stretching anywhere."""
    def __init__(s):
        s.angle = np.linspace(0, 1.4, 4000); h = s.angle[1]; along = np.array([math.cos(LIFT), math.sin(LIFT), 0]); across = np.array([math.sin(LIFT), -math.cos(LIFT), 0]); up = np.array([0., 0, 1]); A = []; U = []
        for a in s.angle:      # turn on in tiny steps from the first line; k is how sharply the paper curves there: a tight fold first, then a gentle roll
            A.append(along); U.append(up); k = 5.2 * math.exp(-((a - .115) / .10) ** 2) + (.8 * (1 - math.exp(-((a - .1) / .1) ** 2)) if a > .1 else 0)
            along, across, up = along + h * across, across + h * (-along + k * up), up - h * k * across
            along = along / np.linalg.norm(along); across = across - along * (across @ along); across /= np.linalg.norm(across); n = np.cross(along, across); up = n if n @ up > 0 else -n
        s.along, s.up = np.array(A), np.array(U)
    def __call__(s, x, y):
        """Where a place on the flat sheet ends up, and which way its top side faces there."""
        dx = x - APEX[0]; dy = y - APEX[1]; r = np.hypot(dx, dy); a = LIFT - np.arctan2(dy, dx); turn = lambda table: np.stack([np.interp(a, s.angle, table[:, i]) for i in range(3)], -1)
        P = np.where((a < 0)[..., None], np.stack([x, y, 0 * x], -1), np.array([*APEX, 0.]) + r[..., None] * turn(s.along)); N = turn(s.up); return P, N / np.linalg.norm(N, axis=-1, keepdims=True)

def smoothed(points, q, soft, reach):
    """A line through (place, value) points with rounded corners, given at the evenly spaced places q. A corner is felt as far as reach."""
    d = q[1] - q[0]; n = round(reach / d); g = np.exp(-(np.arange(-n, n + 1) * d / soft) ** 2 / 2); return np.convolve(np.pad(np.interp(q, *zip(*points)), n, 'edge'), g / g.sum(), 'valid')
def stray(points, x, soft): q = np.arange(-72, 40, .01); return np.interp(x, q, smoothed(points, q, soft, .4))

def folds(x, b):
    """How far the sheet is off its bend. A sheet lifted at one corner never lies quite flat: soft folds fan out of the same point as the lift. Nothing moves near the tear."""
    a = np.degrees(np.arctan2(b - APEX[1], x - APEX[0])); r = np.minimum(np.hypot(x - APEX[0], b - APEX[1]), 90.); q = np.linspace(0, 180, 3601); first = math.degrees(LIFT)
    h = np.cumsum(smoothed(FOLDS, q, 3.5, 20.)) * math.radians(q[1]); h -= np.interp(first, q, h)
    bow = .40 * np.exp(-((a - 34) / 9) ** 2) * np.clip((r - 7) / 8, 0, 1.6) ** 2      # the line where the sheet leaves the table is bent a little too
    return (r * np.interp(a, q, h) + bow) * (1 - np.exp(-(np.clip(b, 0, None) / 4) ** 2))

# ---------- the sheet and its tear ----------
def rows_from_the_tear(growth, widest, until):
    """Distances from 0 to 300: even steps at the tear, then slowly growing ones no wider than widest, and beyond until, where nothing fine can be seen, quickly growing ones."""
    b = [0.]; step = .006
    while b[-1] < 300: b.append(b[-1] + step); step = step if b[-1] <= .5 else min(step * growth, widest) if b[-1] < until else step * 1.05
    return np.array(b)
def sheet(cone, mat):
    """One skin: from the back along the underside to the tear, round the torn edge, and over the top to the back again. Gives the object, its points, and the columns and rows they stand on."""
    x = np.arange(-11.5, 10.5, .0065); x = x[(x > -4.5) & (x < 8) | (np.arange(len(x)) % 4 == 0)]      # columns: fine only where the camera sees the tear
    x = np.concatenate([np.linspace(-70, -11.5, 500, endpoint=False), x, np.linspace(10.5, 14.5, 60)])
    # rows: finest at the tear. Under the sheet they stay fine up to the fold, for that is the side the lens is sharp on; the top lies in the blur behind
    under = rows_from_the_tear(1.004, .035, 10.5)[::-1]; top = rows_from_the_tear(1.01, .10, 14); turn = np.linspace(-math.pi / 2, math.pi / 2, 71)[1:-1]
    back = np.concatenate([under, -np.cos(turn) * .16 * THICK, top])                 # distance behind the tear
    side = np.concatenate([0 * under - 1, np.sin(turn), 0 * top + 1])                # -1 is the underside, 1 the top
    edge = np.concatenate([0 * under, np.cos(turn), 0 * top])                        # 1 in the middle of the torn edge, 0 on both faces
    way = np.concatenate([-ROUND - under, (turn - math.pi / 2) * THICK * .45, top])  # way along the skin, 0 where the top begins
    line = stray(TEAR, x, .05) + .045 * bumps(1.5, 5, 10, x, 0 * x)
    # the layers of the paper do not break at the same place: the lower ones tear further back and bare a sloping band of core
    ply = lambda x, v: .55 * bumps(1.2, 5., 9, x, 1 + v) + .20 * bumps(.22, .9, 3, x, 9 + v * 1.8)
    band = .075 * np.exp(ply(x, 0 * x - ROUND / 2)) + .02; slope = np.hypot(THICK, band); P = np.empty((len(back), len(x), 3)); grain = np.empty(P.shape[:2], np.float32); core = grain.copy()
    for rows in np.array_split(np.arange(len(back)), 16):      # a strip at a time, to keep memory small
        X = np.broadcast_to(x, (len(rows), len(x))); B, S, E, V = (a[rows][:, None] for a in (back, side, edge, way)); behind = np.clip(B, 0, None); v = np.clip(V, -ROUND, 0)
        # small bites, different in each layer, so that nothing runs straight through the thickness
        bite = .018 * bumps(.5, 1.6, 2, X, 2 + v * 1.3) + .010 * bumps(.22, .9, 3, X, 3 + v * 1.8) + .0045 * bumps(.05, .2, 4, X, 5 + v * 1.3)
        lip = (.075 * np.exp(ply(X, v)) + .02) * (.5 - .5 * S); stays = np.exp(-behind / 1.2)      # the sheet forgets its torn front within about a centimetre
        W = V + (np.sign(S) * (line + bite) * (E == 0) - lip) * stays      # the same way measured on the real paper, so that the tear does not drag the grain along
        # towards the lip the fibres run out and the sheet gets thinner, but only on top: the underside, which faces us, runs flat right up to the break
        near = np.exp(-behind / .20); thin = np.where(S < 0, 1 - .16 * np.exp(-behind / .02), 1 - near * (.36 + .04 * bumps(.22, .9, 3, X, 7 + 0 * X)))
        tooth = np.where(S > 0, bumps(.07, .22, 6, X, W), bumps(.07, .22, 7, X, W)); tooth = tooth - .25 * tooth * tooth
        height = S * THICK / 2 * np.clip(thin, .2, 1) + .0002 * tooth * np.sign(S) * (1 + .4 * near) + .0004 * near * bumps(.05, .2, 4, X, W) + .0005 * bumps(1.5, 6, 8, X, B)
        # matted fibres stand proud of the torn slope
        at = lambda u, w, zoom: felt()[(w * MAT / SPAN * zoom).astype(np.int64) % MAT, (u * MAT / SPAN * zoom).astype(np.int64) % MAT] * 2 - 1
        matted = .7 * at(X, W, 1.) + .5 * at(X + 1.7, W + .9, .45)
        proud = np.sqrt(E) * .35 * (.0036 * bumps(.05, .2, 4, X, W + 9) + .0010 * bumps(.018, .06, 5, X, W + 2) + .0044 * matted)
        # the far right end is torn as well
        X = X + np.clip((X - 10.5) / 4, 0, 1) * (stray(END, B, .25) + .30 * bumps(1.5, 6, 8, B, 0 * B + 2) + .10 * bumps(1.2, 5, 2, B, 0 * B + 4))
        p, n = cone(X, B - proud * THICK / slope + (line + bite + lip) * stays); P[rows] = p + n * (height - proud * band / slope + folds(X, B))[..., None]
        grain[rows] = W; core[rows] = np.clip(np.where(B <= 0, 1.2, 1.1 - B / .016) + .5 * matted * (B < .04), 0, 1)
    o = surface(lambda u, v: (P[..., 0], P[..., 1], P[..., 2]), len(x), len(back), mat=mat, name="sheet")
    o.data.attributes.new("core", 'FLOAT', 'POINT').data.foreach_set("value", core.ravel()); lay_felt(o, np.broadcast_to(x, grain.shape), grain); return o, P, x, way
def lay_felt(o, x, y):
    """Lays the felt on a surface in its true size."""
    m = o.data; i = np.zeros(len(m.loops), np.int32); m.loops.foreach_get("vertex_index", i); m.uv_layers[0].data.foreach_set("uv", (np.stack([x.ravel()[i], y.ravel()[i]], -1) / SPAN).astype(np.float32).ravel())

def threads(P, xs, way, mat, n=120000, k=9):
    """Pulled cotton: fine threads matted onto the torn slope, a few of them standing free. They are laid on the real points of the sheet."""
    r = np.random.default_rng(5); free = r.random(n) < .014; column = lambda v: v[:, None]; q = np.linspace(0, 1, k)[None]
    # each thread starts somewhere on the slope and curls along it; W is the way along the skin, as in sheet()
    x = r.uniform(-6, 9, n); v = -ROUND * r.beta(1.2, 1.2, n) - .004; length = np.minimum(.28, r.gamma(2.4, .042, n)); length = np.where(free, np.minimum(length, .08), length)
    a = column(r.normal(0, .95, n) + np.where(r.random(n) < .5, 0, math.pi)) + column(r.normal(0, 1.1, n)) * q; a = a + column(r.normal(0, .5, n)) * np.sin(q * 5 + column(r.uniform(0, 6, n))); step = column(length / k)
    X = np.clip(column(x) + np.cumsum(np.sin(a) * step, 1), -11, 10); W = np.cumsum(np.cos(a) * step * .75, 1)
    stop = -ROUND - r.uniform(.004, .045, n); W = column(v) + W * column(np.clip((v - stop) / np.maximum(-W.min(1), 1e-6), .1, 1))      # hardly one reaches past the lip, or the tear turns into fur
    # from the way on the skin to its place in space, and the direction away from the paper there
    fi = np.interp(X, xs, np.arange(len(xs))); fj = np.interp(W, way, np.arange(len(way))); i = np.clip(fi.astype(int), 1, len(xs) - 3); j = np.clip(fj.astype(int), 1, len(way) - 3)
    u = (fi - i)[..., None]; w = (fj - j)[..., None]; Q = (P[j, i] * (1 - u) + P[j, i + 1] * u) * (1 - w) + (P[j + 1, i] * (1 - u) + P[j + 1, i + 1] * u) * w
    N = np.cross(P[j, i + 2] - P[j, i - 1], P[j + 2, i] - P[j - 1, i]); N /= np.linalg.norm(N, axis=-1, keepdims=True) + 1e-12
    up = column(r.uniform(-.3, 1., n)); Q = Q + N * (up * .004 + column(np.where(free, r.gamma(2., .012, n), 0)) * q ** 1.5)[..., None]
    c = bpy.data.hair_curves.new("threads"); c.add_curves([k] * n); c.attributes["position"].data.foreach_set("vector", Q.astype(np.float32).ravel())
    put = lambda name, v: (c.attributes.get(name) or c.attributes.new(name, 'FLOAT', 'POINT')).data.foreach_set("value", v.astype(np.float32).ravel())
    put("radius", .0010 * column(r.uniform(.6, 1.25, n)) * np.linspace(1, .55, k)[None])
    # how white each thread is: 0 is buried in the mat, 1 lies on top
    own = column(np.random.default_rng(55).random(n)); shade = np.clip(.15 + .35 * own + .35 * (up + .3) / 1.3 + .08 * bumps(.012, .04, 56, X, W) + .04 * bumps(.05, .2, 57, X, W), 0, 1); put("shade", np.where(column(free), 1, shade))
    o = bpy.data.objects.new("threads", c); bpy.context.collection.objects.link(o); c.materials.append(mat); bpy.context.scene.cycles_curves.shape = 'THICK'; return o

def table(mat):
    """The red below. Out of sight under the sheet it steps back, so that the soft folds have room."""
    n = 800; X, Y = np.meshgrid(np.linspace(-30, 16, n), np.linspace(-14, 8, n)); t = bumps(.07, .22, 20, X, Y)
    k = np.clip((np.degrees(np.arctan2(Y - APEX[1], X - APEX[0])) - 38) / 10, 0, 1) * np.clip((Y - 1) / 3, 0, 1)
    Z = -THICK * .75 + .0002 * (t - .25 * t * t) + .002 * bumps(1.5, 6, 21, X, Y) - 1.5 * k * k * (3 - 2 * k)
    o = surface(lambda u, v: (X, Y, Z), n, n, mat=mat, name="table"); lay_felt(o, X, Y); return o

# ---------- materials ----------
def node(m, kind, inputs, out=0, **settings):
    """Adds a shader node and gives back its output. An input may be a number, a colour or the output of another node."""
    t = m.node_tree; o = t.nodes.new("ShaderNode" + kind)
    for k, v in settings.items(): setattr(o, k, v)
    for k, v in inputs.items():
        if isinstance(v, bpy.types.NodeSocket): t.links.new(v, o.inputs[k])
        else: o.inputs[k].default_value = v
    return o.outputs[out]
def mix(m, f, a, b): return node(m, "Mix", {0: f, 6: srgb(a), 7: srgb(b)}, 2, data_type='RGBA')
def colour(m, v): p, t = shader(m); t.links.new(v, p.inputs["Base Color"])
def roughen(m, height, depth):
    """Adds bumps on top of those the material has already."""
    p, t = shader(m); old = p.inputs["Normal"].links; t.links.new(node(m, "Bump", {"Strength": 1., "Distance": depth, "Height": height, **({"Normal": old[0].from_socket} if old else {})}), p.inputs["Normal"])
def cotton(face, tooth, grain, **more):
    """Matt paper with the felt pressed into it and a little unevenness below."""
    m = principled(face, rough=.9, spec=.25, **more)
    roughen(m, node(m, "TexImage", {0: node(m, "UVMap", {})}, image=tooth, interpolation='Cubic'), .0026 * grain); bump(m, 40, .03 * grain, .010, 4); return m

def paper(S, tooth):
    m = cotton(S["face"], tooth, S["grain"]); place = node(m, "NewGeometry", {}, "Position"); noise = lambda scale, detail, rough: node(m, "TexNoise", {"Vector": place, "Scale": scale, "Detail": detail, "Roughness": rough})
    # rag tooth coarse enough to survive the soft focus. It gets smaller with distance, so the sheet reads as lying down
    for size, depth, detail in S["rag"]: roughen(m, noise(size, detail, .55), depth)
    # white in the tear, and everywhere faintly cloudy, like every cotton sheet
    white = mix(m, node(m, "Attribute", {}, "Fac", attribute_name="core"), S["face"], COTTON); clouds = node(m, "MapRange", {0: noise(1.1, 5, .6), 1: .25, 2: .75, 3: .96, 4: 1.04})
    colour(m, node(m, "VectorMath", {0: white, "Scale": clouds}, operation='SCALE'))
    if S["glow"]:      # thin cotton is never quite opaque
        through = node(m, "BsdfTranslucent", {0: srgb(S["face"])}); p, t = shader(m); t.links.new(node(m, "MixShader", {0: S["glow"], 1: p.outputs[0], 2: through}), t.nodes["Material Output"].inputs[0])
    return m
def red(S, tooth):
    """What the eye sees and what the table throws back at the paper are set apart, so the red bounce stays a hint."""
    seen, thrown, floor = S["table"]; m = cotton(seen, tooth, S["grain"], emission="#a02038", emission_strength=floor)
    colour(m, mix(m, node(m, "LightPath", {}, "Is Diffuse Ray"), seen, thrown)); return m
def thread(S):
    """No two threads are equally white: each has its own shade, and the buried ones are the darkest."""
    m = principled(COTTON, rough=.9, spec=.25); colour(m, mix(m, node(m, "Attribute", {}, "Fac", attribute_name="shade"), S["buried"], COTTON)); return m

# ---------- light ----------
def low_sun(direction, strength, tone, size, fade=0.):
    """A square sun close enough to thin out with distance, the way window light does. fade takes that share of it away towards the left of the picture, like a graduated filter."""
    away = 150; at = (4, 2, 1); d = Vector(direction).normalized(); w = 2 * away * math.tan(math.radians(size / 2))
    o = area(Vector(at) - d * away, at, (w, w), strength * math.pi * away * away, tone)
    if fade:
        l = o.data; l.use_nodes = True; left = node(l, "VectorMath", {0: node(l, "NewGeometry", {}, "Incoming"), 1: Vector((-d.y, d.x, 0)).normalized()}, "Value", operation='DOT_PRODUCT')
        l.node_tree.links.new(node(l, "MapRange", {0: left, 1: .012, 2: .050, 3: 1., 4: 1. - fade}, interpolation_type='SMOOTHSTEP'), l.node_tree.nodes["Emission"].inputs["Strength"])
    return o
def only(lamp, *things):
    """The lamp lights nothing but these things. Everything still throws a shadow."""
    k = bpy.data.collections.new("lit"); [k.objects.link(o) for o in things]; lamp.light_linking.receiver_collection = k
def card(cam, lamp, left, right, near):
    """A black card between a lamp and the paper. Its shadow falls below the line through two places of the picture; near = how far it stands from the paper towards the lamp, 0..1."""
    bpy.context.view_layer.update(); frame = cam.data.view_frame(scene=bpy.context.scene); (x0, x1), (y0, y1) = [(min(v[i] for v in frame), max(v[i] for v in frame)) for i in (0, 1)]
    def on_table(u, v): d = cam.matrix_world.to_quaternion() @ Vector((x0 + (x1 - x0) * u, y1 + (y0 - y1) * v, frame[0].z)); return cam.location - d * (cam.location.z / d.z)      # where a place of the picture is on the table
    a, b = on_table(*left), on_table(*right); e = (b - a).normalized(); a, b = [p + near * (lamp.location - p) for p in (a - e * 60, b + e * 60)]; down = Vector((e.y, -e.x, 0)) * 40
    m = bpy.data.meshes.new("card"); m.from_pydata([a, b, b + down, a + down], [], [(0, 1, 2, 3)]); m.materials.append(principled("#000000", 1., spec=0))
    o = bpy.data.objects.new("card", m); bpy.context.collection.objects.link(o); o.visible_camera = o.visible_diffuse = o.visible_glossy = False

def film(amount=.018):
    """Film grain: a hair of brightness noise, one picture dot wide. It also keeps the soft shadow free of bands."""
    size = sys.argv[sys.argv.index("--size") + 1] if "--size" in sys.argv else "1280x720"; w, h = map(int, size.split("x"))
    g = np.random.default_rng(4).standard_normal((h, w)).astype(np.float32); g = .5 * g + .125 * sum(np.roll(g, s, a) for a in (0, 1) for s in (1, -1))
    s = bpy.context.scene; s.use_nodes = True; t = s.node_tree
    m = t.nodes.new("CompositorNodeMixRGB"); m.blend_type = 'MULTIPLY'; i = t.nodes.new("CompositorNodeImage"); i.image = image("grain", 1 + g * (amount / g.std()))
    t.links.new(t.nodes["Render Layers"].outputs["Image"], m.inputs[1]); t.links.new(i.outputs["Image"], m.inputs[2]); t.links.new(m.outputs[0], t.nodes["Composite"].inputs[0])

def build(night):
    S = NIGHT if night else DAY; tooth = felt_picture(); cone = Cone()
    page, P, columns, way = sheet(cone, paper(S, tooth)); torn = threads(P, columns, way, thread(S)); red_table = table(red(S, tooth))
    cam = camera(**CAMERA, focus=cone(np.array([SHARP]), np.zeros(1))[0][0].tolist())
    lamps = dict(sun=low_sun(*S["sun"], S["fade"])); only(lamps["sun"], page, red_table); only(low_sun(*S["edge"], S["fade"]), torn)
    if S["lamp"]:      # the table gets a lamp of its own, so that the paper keeps the only warm spot
        place, target, size, _, _, spread = S["lamp"]; lamps["lamp"] = area(*S["lamp"]); only(lamps["lamp"], page, torn); only(area(place, target, size, *S["table_lamp"], spread), red_table)
    if S["fill"]: only(low_sun(*S["fill"]), page, red_table)
    which, *line = S["card"]; card(cam, lamps[which], *line); world(S["sky"][0], strength=S["sky"][1]); grade(S["exposure"]); film()
    tile.cache_clear(); felt.cache_clear()      # leaves their memory to the render
run(build, samples=400)
