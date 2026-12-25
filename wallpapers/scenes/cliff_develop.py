"""The darkroom for cliff.py: takes the linear picture Blender has drawn and gives back the finished one. numpy only.

A long exposure at the sea is mostly about soft things: mist that swallows an outline, spray along the waterline, foam drawn out in threads. They are laid on here,
led by a second "measured" view that says for every point how much of it is rock, how high above the water that rock is and how far away.
Lengths in points are meant for a picture 3840 wide; S shrinks them for smaller ones.
"""
import struct, zlib
import numpy as np

# where the camera stands, which way it looks (level), its lens and how far the frame is pushed down. cliff_make.py and cliff.py need this too
EYE, TOWARDS, LENS, SHIFT = (-22., -41., 12.6), (-4., 0.), 50., -.2
_f = np.subtract(TOWARDS, EYE[:2]); FORWARD = _f / np.hypot(*_f)

# u, v: places in the picture, 0..1 from left to right and from top to bottom
DAY = dict(exposure=.55, contrast=1.6, pivot=.64, colour=1.10, white=(1, 1, 1),
    left=(.42, .485, .55), top=(.68, .72, .76), bottom=(.78, .90, 1.),  # the light dies away towards these sides
    air=.023, air_colour=(.82, 1., 1.17), wet=.42, soften=.4, drift=.05, thread_light=(.08, .35), contact=.42, contact_far=.75,
    # small chips of rock that catch the sun on the dark side and look like dust: x, y and half width, half height at 3840 x 2160
    chips=[(2413, 1418, 13, 11), (2392, 1519, 21, 14), (2426, 1541, 13, 7), (2370, 1612, 13, 8), (3727, 523, 15, 9), (3740, 543, 10, 6), (3304, 506, 11, 7), (3548, 505, 13, 5), (3613, 507, 13, 5), (3672, 508, 14, 5)],
    # wide soft fields of light held in the air: (u, spread), (v, spread), colour
    glow=[((.55, .17), (.24, .26), (1.10, 1.115, 1.13)), ((1., .24), (0., .2), (.86, .90, .95))],
    # icons and the taskbar need calm, darker ground for white letters: (u, spread), (v, spread), strength
    quiet=[((0., .19), (.21, .18), .44), ((.61, .17), (1.02, .06), .88), ((.88, .12), (1.02, .05), .24)])
NIGHT = dict(exposure=.16, contrast=1.38, pivot=.6, colour=.90, white=(1.06, 1, .94),
    left=(.7, .74, .78), top=(.6, .64, .7), bottom=(1, 1, 1),
    air=.006, air_colour=(.93, 1., 1.06), wet=.5, soften=.9, drift=.8, thread_light=(.012, .05), contact=.5, contact_far=0., chips=[], glow=[], quiet=[])

# ---------- tools ----------
def smooth(x, a, b):
    """0 at a, 1 at b, soft at both ends."""
    k = np.clip((x - a) / (b - a), 0, 1); return k * k * (3 - 2 * k)
def smoother(x, a, b): k = np.clip((x - a) / (b - a), 0, 1); return k * k * k * (k * (6 * k - 15) + 10)
def light(c): return c @ np.array([.2126, .7152, .0722], np.float32)
def rgb(*c): return np.array(c, np.float32)
def curve(u): return (1 - u) ** 3 / 6, (3 * u ** 3 - 6 * u ** 2 + 4) / 6, (-3 * u ** 3 + 3 * u ** 2 + 3 * u + 1) / 6, u ** 3 / 6  # weights of four neighbours, cubic
def in_picture(x, y, z, w=3840):
    """Where a point of the world falls in the picture (16:9, w wide), and how deep it lies."""
    dx, dy = x - EYE[0], y - EYE[1]; d = dx * FORWARD[0] + dy * FORWARD[1]
    return ((dx * FORWARD[1] - dy * FORWARD[0]) / d * LENS / 36 + .5) * w, w * 9 / 32 - ((z - EYE[2]) / d * LENS / 36 - SHIFT) * w, d
def blur(a, s):
    """Soft blur of (h, w) or (h, w, n) by s points. Wide ones are worked out on a smaller picture."""
    if s < .3: return a.copy()
    if s > 6:
        f = int(s // 3); h, w = a.shape[:2]; H, W = -(-h // f), -(-w // f); q = np.pad(a, ((0, H * f - h), (0, W * f - w)) + ((0, 0),) * (a.ndim - 2), mode="edge")
        return enlarge(blur(q.reshape((H, f, W, f) + a.shape[2:]).mean((1, 3)), s / f), h, w, f)
    k = int(np.ceil(s * 3)); g = np.exp(-.5 * (np.arange(-k, k + 1) / s) ** 2).astype(np.float32); g /= g.sum()
    for axis in (0, 1):
        q = np.pad(a, [(k, k) if e == axis else (0, 0) for e in range(a.ndim)], mode="edge"); a = sum(g[e] * np.take(q, np.arange(e, e + a.shape[axis]), axis=axis) for e in range(2 * k + 1))
    return a.astype(np.float32)
def enlarge(q, h, w, f):
    for axis, n in ((0, h), (1, w)):
        x = (np.arange(n) + .5) / f - .5; i = np.floor(x).astype(int); c = curve((x - i).astype(np.float32).reshape([-1 if e == axis else 1 for e in range(q.ndim)]))
        q = sum(c[e] * np.take(q, np.clip(i + e - 1, 0, q.shape[axis] - 1), axis=axis) for e in range(4))
    return q.astype(np.float32)
def clouds(x, y, seed, octaves=3, gain=.5):
    """Soft cloud noise, spread about 1, one cloud about 1 wide."""
    T = np.random.default_rng(seed).normal(size=(octaves, 128, 128)).astype(np.float32); o = n = 0
    for k in range(octaves):
        a, b = x * 2.03 ** k + 17.3 * k, y * 2.03 ** k + 5.1 * k; i, j = np.floor(b).astype(np.int32), np.floor(a).astype(np.int32); wy, wx = curve(b - i), curve(a - j)
        o = o + gain ** k / .30 * sum(wy[e] * wx[g] * T[k][(i + e) % 128, (j + g) % 128] for e in range(4) for g in range(4)); n += gain ** (2 * k)
    return (o / np.sqrt(n)).astype(np.float32)
def sample(t, i, j):
    """Reads the picture t between its points."""
    i0, j0 = np.clip(np.floor(i).astype(np.int32), 0, t.shape[0] - 2), np.clip(np.floor(j).astype(np.int32), 0, t.shape[1] - 2); a, b = np.clip(i - i0, 0, 1), np.clip(j - j0, 0, 1)
    return (t[i0, j0] * (1 - a) + t[i0 + 1, j0] * a) * (1 - b) + (t[i0, j0 + 1] * (1 - a) + t[i0 + 1, j0 + 1] * a) * b
def field(U, V, u, v): return np.exp(-.5 * ((U - u[0]) / u[1]) ** 2 - .5 * ((V - v[0]) / v[1]) ** 2)

# ---------- mist, spray and foam ----------
def sea_air(c, view, threads, box, p, night):
    h, w = c.shape[:2]; S = w / 3840; U = ((np.arange(w) + .5) / w)[None].astype(np.float32)
    # the ray through each point: its slopes, and where it meets the water (X, Y and the distance D)
    a, b = ((U - .5) * 36 / LENS).astype(np.float32), (((.5 * h - (np.arange(h) + .5)) / w + SHIFT) * 36 / LENS)[:, None].astype(np.float32)
    D = EYE[2] / np.maximum(-b, .004); X, Y = EYE[0] + D * (FORWARD[0] + a * FORWARD[1]), EYE[1] + D * (FORWARD[1] - a * FORWARD[0]); D = np.broadcast_to(D, (h, w))
    below = np.zeros((h, 1), np.float32); below[np.flatnonzero(b[:, 0] < -.02)[0]:] = 1  # rows under the horizon
    # what the measured view says: share of rock, height z above the water, depth
    rock = np.clip(view[..., 0], 0, 1); q = np.maximum(rock, 1e-3); z = np.where(rock > .02, view[..., 1] / q - 1, 0).astype(np.float32)
    depth = (np.where(rock > .02, view[..., 2] / q, 0) / np.sqrt(1 + a * a + b * b)).astype(np.float32)
    # one smooth depth for the whole foot of the wall, so mist and spray do not break at every corner of the rock. side: metres to the right
    wide = blur(rock, 45 * S); side = (a * np.where(wide > .02, blur(depth * rock, 45 * S) / np.maximum(wide, 1e-3), D)).astype(np.float32); del wide
    water = (1 - np.minimum(blur((rock > .01).astype(np.float32), 1.5 * S) * 3, 1)) * below; air = np.array(p["air_colour"], np.float32)

    # thick air between the lens and the wall
    k = p["air"] * (1 - np.exp(-np.maximum(depth - 43, 0) / 16)) ** 1.1 * rock; k *= 1 + .25 * clouds(side * .22, z * .22, 61); c = c + k[..., None] * air
    # single lit chips on the dark side come down to the tone around them
    for x0, y0, rx, ry in p["chips"]:
        x0, y0, rx, ry = x0 * S, y0 * S, rx * S, ry * S; k = int(90 * S) + 2; ys, xs = slice(max(int(y0) - k, 0), int(y0) + k), slice(max(int(x0) - k, 0), int(x0) + k); m = c[ys, xs]
        i, j = np.ogrid[ys, xs]
        e = np.exp(-(((j - x0) / rx) ** 2 + ((i - y0) / ry) ** 2) ** 2)[..., None]; low = np.array([np.percentile(m[..., q][e[..., 0] > .02], 35) for q in range(3)], np.float32)
        c[ys, xs] = m * (1 - e) + np.minimum(m, low * (.8 + .3 * m / np.maximum(blur(m, 4 * S), 1e-6))) * e
    # wet rock gets darker towards the water. At night the foot of the wall keeps a trace of light all the same
    n = clouds(side * .45, z * .6, 71); far = smooth(depth, 47., 55.); wet = smooth(z + .40 * n * (1 - .8 * far), 3., .5) * rock * (1 - .5 * far); c = c * (1 - p["wet"] * wet[..., None])
    if night: k = rock * smooth(z + .5 * n, 4.6, 1.2) * smooth(depth, 52., 46.5); c = c * (1 + .45 * k)[..., None] + (.0011 * k * (.75 + .25 * smooth(n, -1.5, 1.5)))[..., None] * air
    del n, far, wet
    # mist softens an outline as well as a tone: the lower and the farther, the softer
    haze = rock * smooth(z + .6 * clouds(side * .30, z * .5, 81) + .035 * np.clip(depth - 46, -4, 24), 4.2, .8); edge = blur(haze, 5 * S)
    deep = blur(np.where(rock > .02, np.maximum(smooth(depth, 45.5, 53.), .9 * smooth(z, .8, .25)), 0).astype(np.float32), 5 * S)
    for s, lo, hi, near in ((2.2, .0, .35, .25), (5., .25, .7, 0), (7., .6, 1., 0)):
        k = (smooth(edge, lo, hi) * (near + deep * (1 - near)))[..., None] * p["soften"]; c = c * (1 - k) + blur(c, s * S) * k
    k = blur(haze, 12 * S) * np.clip(.36 + .26 * clouds(side * .30 + .25 * z, z * .40, 91), 0, .85) * (.35 + .65 * blur(deep, 20 * S)) * p["drift"]
    c = c * (1 - k[..., None]) + blur(c, 64 * S) * k[..., None]
    if not night: c = wisps(c, blur(haze, 10 * S) * rock, blur(deep, 14 * S), U, S)
    del haze, edge
    # the folds of the water on the right are too sharp for a long exposure: they run into each other
    q = blur(np.concatenate([c * water[..., None], water[..., None]], -1), 15 * S); k = (.75 * water * smooth(U, .42, .60))[..., None]
    c = c * (1 - k) + q[..., :3] / np.maximum(q[..., 3:], 1e-6) * k
    c = foam_threads(c, X, Y, D, U, below, rock, threads, box, p, S)
    return waterline(c, rock, z, side, D, deep, water, below, p, S)

def wisps(c, haze, deep, U, S):
    """By day the spray in front of the shaded wall is cool like the shade it hangs in, and torn into wisps that drift up along the wall."""
    h, w = c.shape[:2]; x, y = np.meshgrid((np.arange(w, dtype=np.float32) - .5 * w) / (90 * S), (.5 * h - np.arange(h, dtype=np.float32)) / (90 * S)); up, on = np.sin(.7), np.cos(.7)
    s, t = x * on + y * up, y * on - x * up; q = clouds(x * .5, y * .5, 141, 2)
    torn = clouds(s * .55 + .5 * q, t * 1.5 + .7 * q, 143, 7, .60) + .35 * clouds(s * 1.7 + .4 * q, t * 3.6 + .5 * q, 147, 5, .60)
    l = light(c)[..., None]; e = (.9 * haze * smooth(U, .605, .655))[..., None]; c = c * (1 - e) + l * rgb(.93, 1., 1.075) * e
    return c * np.exp(.042 * haze * deep * smooth(l[..., 0], .02, .10) * (np.clip(torn, -2.6, 2.6) - .15))[..., None]

def foam_threads(c, X, Y, D, U, below, rock, threads, box, p, S):
    """Fine threads of foam that follow the stream round the rock, most of them on the right, where the water is bright."""
    T = threads.astype(np.float32); T = T / np.maximum(T.std((1, 2), keepdims=True), 1e-6); i, j = (Y - box[1]) / float(box[2]) - .5, (X - box[0]) / float(box[2]) - .5
    inside = smooth(X, box[0], box[0] + 6) * smooth(Y, box[1], box[1] + 2) * smooth(D, 78, 52) * below; patch = smooth(clouds(X * .20, Y * .28, 101), -1.1, 1.0)
    t = (.75 * sample(T[0], i, j) * patch + .6 * sample(T[1], i, j) * (1.15 - .5 * patch)) * inside * (1 - rock); g = smooth(light(blur(c, 30 * S)), *p["thread_light"])
    right = (.45 + .55 * smooth(X * .4 - Y * .9 - 1.0, -4, 6)) * smooth(U, .40, .60); return c * np.exp(.14 * right * (.35 + .65 * g) * np.clip(t, -2.4, 2.6))[..., None]

def waterline(c, rock, z, side, D, deep, water, below, p, S):
    """Where rock meets sea nothing may end in a line: a dark stain on the water, spray carried up over the foot, and a little of it in front of the edge."""
    h = len(c); n2 = clouds(side * .42 + .25 * z, z * .55 + 4, 111, 2); n3 = clouds(side * .95 + .5 * z, z * 1.5, 121)
    height = .48 * np.exp(.42 * n2 + .12 * n3); thin = smooth(clouds(side * .33, z * .1, 131, 2) + .35 * n2, -.4, 1.8)  # how high the spray stands and where it is thin
    rim = ((rock > .004) & (below > 0) & ((np.abs(z) < .05) | ((z < .5) & (blur(rock, 1.5 * S) < .92)))).astype(np.float32)
    q = blur(np.stack([thin * rim, rim], -1), 55 * S); q = q + .02 * blur(q, 160 * S); gap = q[..., 0] / np.maximum(q[..., 1], 1e-6) * (q[..., 1] > 1e-5)
    # the dark of the rock in the water right under it, only where the spray is thin
    q = blur(rock * below * smooth(z, 3., 1.), 30 * S); k = int(16 * S); q = np.concatenate([q[:k], q[:h - k]]) if k else q
    stain = blur((np.where(rock > .5, np.exp(-np.maximum(z, 0) / .30), np.clip(1.9 * q, 0, 1)) * gap * p["contact"]).astype(np.float32), 12 * S)
    stain = stain * (1 - p["contact_far"] * blur(np.maximum(deep, smooth(D, 47., 56.) * below), 20 * S))
    # the foam as it lies in front of the rock, spread over the rock behind it ...
    F = W = 0
    for s, k in ((14, 1.), (40, .05), (120, .002)): q = blur(np.concatenate([c * water[..., None], water[..., None]], -1), s * S); F = F + k * q[..., :3]; W = W + k * q[..., 3:]
    F = F / np.maximum(W, 1e-7)
    # ... as high as the spray reaches
    k = np.exp(-(np.maximum(z, 0) / height) ** 1.35) * (1 - .42 * thin * smooth(z, 0, .55)) * np.clip(1 + .14 * n3 * smooth(z, 0, .4), 0, 1.15)
    k = blur(np.stack([np.clip(k, 0, 1) * rock, rock], -1), 4 * S)
    k = np.where(rock > .001, k[..., 0] / np.maximum(k[..., 1], 1e-3), 0); k = np.where(rock > .5, k, np.clip(blur(rim, 9 * S) * 9, 0, 1))
    k = np.maximum(k, np.clip(blur(rim, 2.5 * S) * 4, 0, 1))
    k = blur(k.astype(np.float32), 5 * S)[..., None]; c = (c * (1 - k) + F * k) * (1 - stain[..., None])
    lip = np.exp(-(np.abs(z) / .10) ** 2) * rock; lip = (np.clip(blur(lip.astype(np.float32), 7 * S) * 1.6, 0, 1) * .85)[..., None]; return c * (1 - lip) + blur(c, 9 * S) * lip

# ---------- tone and colour ----------
TO = np.array([[.6274, .3293, .0433], [.0691, .9195, .0113], [.0164, .0880, .8956]])
IN = np.array([[.856627153315983, .0951212405381588, .0482516061458583], [.137318972929847, .761241990602591, .101439036467562], [.11189821299995, .0767994186031903, .811302368396859]])
OUT = np.array([[1.1271005818144368, -.11060664309660323, -.016493938717834573], [-.1413297634984383, 1.157823702216272, -.016493938717834257], [-.14132976349843826, -.11060664309660294, 1.2519364065950405]])
def tone(c, p):
    """AgX, the film curve Blender uses, but as a formula: Blender's table draws faint contours in pale mist. Linear picture in, 0..1 as shown out."""
    x = (np.log2(np.maximum(c @ (IN @ TO).T.astype(np.float32), 1e-10)) + 12.47393) / 16.5; x = np.clip(p["pivot"] + (x - p["pivot"]) * p["contrast"], 0, 1)
    y = x * x; z = y * y; v = 15.5 * z * y - 40.14 * z * x + 31.96 * z - 6.868 * y * x + .4298 * y + .1191 * x - .00232; g = light(v)[..., None]; v = g + (v - g) * p["colour"]
    v = np.maximum(v @ OUT.T.astype(np.float32), 0) ** 2.2; v = np.clip(v @ np.linalg.inv(TO).T.astype(np.float32), 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055)
def one_blue(o, view, V):
    """By day all greys stay on one line from slate to warm grey, and open air and water keep close to a single slate blue: only the light changes across them, so slow drifts of colour cannot turn into patches."""
    w = o.shape[1]; y = o @ rgb(.299, .587, .114); b, r = (o[..., 2] - y) * .564, (o[..., 0] - y) * .713; e = (b + r + 1.4 / 255) * .5 * smooth(np.hypot(b, r), .085, .045); b -= e; r -= e
    q = np.clip(view[..., 0], 0, 1); k = q * smooth(view[..., 1] / np.maximum(q, 1e-3) - 1, 3.4, .5); k = blur((1 - q) * smooth(V, .5, .56) + k, 7 * w / 3840)
    k = np.maximum(1 - q, np.minimum(k, 1)) * .97
    b += (5.8 / 255 - b) * k; r += (-7.2 / 255 - r) * k; r /= .713; b /= .564; return np.clip(np.stack([y + r, y - (.299 * r + .114 * b) / .587, y + b], -1), 0, 1)
def develop(c, view, threads, box, night):
    """c: the linear picture (h, w, 3). view: rock, height + 1 and distance for every point. threads, box: from cliff_make.py. Returns 8 bit colours."""
    p = NIGHT if night else DAY; h, w = c.shape[:2]; U, V = ((np.arange(w, dtype=np.float32) + .5) / w)[None], ((np.arange(h, dtype=np.float32) + .5) / h)[:, None]
    c = sea_air(c, view, threads, box, p, night)
    for u, v, colour in p["glow"]: c = c * (1 + field(U, V, u, v)[..., None] * (rgb(*colour) - 1))
    if p["quiet"]: c = c * np.exp(-blur(sum(k * field(U, V, u, v) for u, v, k in p["quiet"]).astype(np.float32), 1.))[..., None]
    a, b, d = 1 - smoother(U, 0, .62), smoother(1 - V, .7, 1.05), smoother(V, .45, 1.)
    f = np.stack([(1 + (l - 1) * a) * (1 + (t - 1) * b) * (1 + (e - 1) * d) * k for l, t, e, k in zip(p["left"], p["top"], p["bottom"], p["white"])], -1)
    o = tone(c * f * 2 ** p["exposure"], p).astype(np.float32); del c, f
    if not night: o = one_blue(o, view, V)
    # fine grain, and a random last digit so that slow gradients show no steps
    r = np.random.default_rng(11); g = r.normal(size=(h, w)).astype(np.float32); g = (g + .5 * (np.roll(g, 1, 0) + np.roll(g, 1, 1))) / 1.225; l = o.mean(-1, keepdims=True)
    o = o + g[..., None] * .006 * (.35 + 2.6 * l * (1 - l))
    return np.clip(o * 255 + r.random((h, w, 3), np.float32), 0, 255.999).astype(np.uint8)
def save(path, a):
    """Writes a PNG. Blender's Python has no Pillow."""
    h, w = a.shape[:2]; raw = np.concatenate([np.zeros((h, 1), np.uint8), a.reshape(h, -1)], 1); part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw.tobytes(), 6)) + part(b"IEND", b""))
