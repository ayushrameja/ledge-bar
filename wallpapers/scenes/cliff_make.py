"""Works out the headland for cliff.py, once: the broken rock, the turf on top of it and the foam on the water. Everything comes from code and chance, nothing is loaded. numpy only.

The result is scenes/cache/cliff.npz, 400 MB. It takes about two minutes and 3 GB of memory. If the file is there already, nothing happens.
The wall is a sheet wound round the outline of the headland: one row for each step up, one column for each step along the foot. More rows on top of it run from the rim to the
middle of the plateau. 1 unit is about 6 metres, and places in the picture are meant for 3840 x 2160.
"""
import os, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from cliff_develop import EYE, curve, in_picture, smooth

HERE = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(HERE, "cache", "cliff.npz")
TOP, UP, ALONG = 10., .005, .02 / 2.4  # height of the wall, distance of its rows and of its columns
WALL, PLATEAU = 2100, 327              # rows of the wall, from half a unit under water to the rim, and of the plateau
SEA = (-60, -45), (80, 75)             # the piece of water that has foam on it: two corners
THREADS = (-30, -20), (46, 22), .022   # the smaller piece with fine threads: two corners and the size of a point
POOL = ThreadPoolExecutor(min(8, os.cpu_count()))

# ---------- tools ----------
def bumps(x, y, seed):
    """Smooth random hills and hollows, spread 1, one about 1 wide."""
    # random heights on a grid of 256 x 256, sharpened just enough for the smooth curve between them to pass through them
    t = np.random.default_rng(seed).normal(size=(256, 256)); k = (4 + 2 * np.cos(2 * np.pi * np.fft.fftfreq(256))) / 6
    t = np.fft.ifft2(np.fft.fft2(t) / (k[:, None] * k)).real.astype(np.float32).ravel()
    x, y = np.broadcast_arrays(np.asarray(x, np.float32), np.asarray(y, np.float32)); shape = x.shape; x, y = x.ravel(), y.ravel(); out = np.empty(x.size, np.float32); n = 50000
    def part(a):
        u, v = x[a:a + n] % 256, y[a:a + n] % 256; j, i = u.astype(np.int32), v.astype(np.int32); wx, wy = curve(u - j), curve(v - i); s = 0
        for e in range(4): row = ((i + e - 1) & 255) << 8; s = s + wy[e] * sum(wx[g] * t[row + ((j + g - 1) & 255)] for g in range(4))
        out[a:a + n] = s
    list(POOL.map(part, range(0, x.size, n))); return out.reshape(shape)
def noise(x, y, seed, octaves=5, gain=.5):
    """Bumps with smaller bumps on them."""
    o = n = 0
    for k in range(octaves): o = o + gain ** k * bumps(x * 2.03 ** k + 17.3 * k, y * 2.03 ** k + 5.1 * k, seed + k); n += gain ** (2 * k)
    return o / float(np.sqrt(n))
def soft(a, *spread, edge="symmetric"):
    """Gaussian blur. spread: one number for each axis, in points; 0 leaves that axis alone."""
    for axis, s in enumerate(spread):
        if not s: continue
        a = np.moveaxis(a, axis, 0); n = len(a); r = int(4 * s + .5); g = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2); g = [float(q) for q in g / g.sum()]; flat = a.reshape(n, -1)
        out = np.empty_like(flat); m = 256
        def part(c):
            p = np.pad(flat[:, c:c + m], ((r, r), (0, 0)), mode=edge); o = g[r] * p[r:r + n]
            for k in range(1, r + 1): o += g[r + k] * (p[r + k:r + k + n] + p[r - k:r - k + n])
            out[:, c:c + m] = o
        list(POOL.map(part, range(0, flat.shape[1], m))); a = np.moveaxis(out.reshape(a.shape), 0, axis)
    return a
def nearest(points, at, count, tile):
    """The nearest points to every place in `at`: how far, and which. Goes tile by tile, so that only points near a tile have to be compared."""
    key = np.floor(at / tile).astype(np.int64) @ [1000003, 1]; order = np.argsort(key, kind="stable"); far = np.empty((len(at), count)); which = np.empty((len(at), count), np.int64)
    def part(m):
        q = at[m]; c = q.mean(0); d = np.hypot(*(points - c).T); near = np.flatnonzero(d <= np.partition(d, count - 1)[count - 1] + 2 * np.hypot(*(q - c).T).max()); p = points[near]
        for a in range(0, len(m), 500):
            b = m[a:a + 500]; e = (at[b, :1] - p[:, 0]) ** 2 + (at[b, 1:] - p[:, 1]) ** 2; i = np.argpartition(e, count - 1, 1)[:, :count] if count > 1 else e.argmin(1)[:, None]
            far[b] = np.sqrt(np.take_along_axis(e, i, 1)); which[b] = near[i]
    list(POOL.map(part, np.split(order, np.flatnonzero(np.diff(key[order])) + 1))); return far, which
def smooth_line(p, at):
    """A smooth curve through the points p, at places 0..1 of its length."""
    t = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))]); t /= t[-1]; B = lambda x: np.stack([x ** e for e in range(4)] + [np.maximum(x - k, 0) ** 3 for k in t[2:-2]], 1)
    return (B(at) @ np.linalg.solve(B(t), p)).T
def length(x, y): return np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
def outward(x, y): dx, dy = np.gradient(x), np.gradient(y); l = np.hypot(dx, dy); return -dy / l, dx / l
def between(a, q): i = np.clip(q.astype(int), 0, a.shape[-1] - 2); f = (q - i).astype(np.float32); return a[..., i] * (1 - f) + a[..., i + 1] * f

# ---------- the way sandstone breaks ----------
def beds(low, high, thin, thick, r, skew=1.):
    """Edges of layers of random thickness, one on top of the other."""
    e = [low]
    while e[-1] < high: e.append(e[-1] + thin * (thick / thin) ** (r.random() ** skew))
    return np.array(e)
def blocks(s, z, edges, shape, r):
    """Every bed is cut by its own upright joints. For each point (s along, z up): number of its bed and block, place in the block (-1..1 both ways), distance to its sides and to its
    top or bottom, thickness of the bed. Last, a function that deals out one random number to every block."""
    n = len(edges) + 1; b = np.clip(np.searchsorted(edges, z), 1, len(edges) - 1); low = edges[b - 1]; thick = edges[b] - low
    wide = (thick * r.uniform(*shape, n)[b]).astype(np.float32); u = s / wide + r.uniform(0, 50, n)[b] + 300; J = r.uniform(-.38, .38, (n, 997)).astype(np.float32)
    j = np.floor(u).astype(np.int64); f = u - j
    j = np.where(f < J[b, j % 997], j - 1, np.where(f >= 1 + J[b, (j + 1) % 997], j + 1, j)); left = j + J[b, j % 997]; right = j + 1 + J[b, (j + 1) % 997]
    small = lambda a: a.astype(np.float32)
    return b, j % 997, small(2 * (u - left) / (right - left) - 1), small(2 * (z - low) / thick - 1), small(np.minimum(u - left, right - u) * wide), small(np.minimum(z - low, edges[b] - z)), small(thick), lambda spread: small(r.normal(0, spread, (n, 997)))

def rock():
    """The headland as it stands: wall and plateau, and where grass can grow."""
    r = np.random.default_rng(5); bell = lambda x, w: np.exp(-(x / w) ** 2)
    # the outline of the foot seen from above, from the inland front past the point to the back, and the middle line of the plateau
    outline = np.array([(64, 24), (46, 17.2), (35, 13.4), (27, 11.2), (20.5, 9.6), (15, 6.6), (10.6, 4.4), (6.6, 3.2), (3.4, .7), (1.2, -1.5), (-.7, -2.1), (-1.9, -.9), (-1.9, 2.4), (-.4, 7), (4, 13), (13, 20), (28, 29), (46, 37), (64, 43)])
    middle = np.array([(62, 33), (46, 27), (28, 20), (14, 13), (5, 8), (.2, 1.2)])
    x, y = smooth_line(outline, np.linspace(0, 1, 20001)); S = length(x, y); g = np.linspace(0, S[-1], 6000); gx, gy = np.interp(g, S, x), np.interp(g, S, y)
    # columns stand close together only where the camera looks at them
    dx, dy = np.gradient(gx, g), np.gradient(gy, g); vx, vy = gx - EYE[0], gy - EYE[1]; far = np.hypot(vx, vy)
    w = np.where(dx * vy - dy * vx < 0, np.maximum(np.abs(dx * vy - dy * vx) / far, .42) * 44 / far, .10); w[gx > 34] = .10; w = soft(w, 50)
    q = np.concatenate([[0], np.cumsum((w[1:] + w[:-1]) / 2 * np.diff(g))]); along = np.interp(np.linspace(0, q[-1], int(q[-1] / ALONG)), q, g)
    x, y = np.interp(along, S, x), np.interp(along, S, y); nx, ny = outward(x, y)
    s = along[None].astype(np.float32); z = (-.5 + np.arange(WALL) * UP)[:, None].astype(np.float32); n = len(along)
    # beds dip a little and wander, so no line is ruled. rough: where the face is broken and where it stands whole
    Z = z + (.018 * x + .03 * y)[None].astype(np.float32) + .10 * noise(s * .12, z * .1, 11, 3) + .018 * noise(s * 1.3, z * 1.3, 21, 4)
    Sx = s + .22 * noise(s * .3, z * .28, 31, 4) + .02 * noise(s * 3, z * 3, 41, 3)
    rough = smooth(noise(s * .16, z * .22, 51, 3), -1.1, 1.1)
    # d: how far the face stands out from the outline. First the big form: buttresses, a lean, a notch cut by the sea
    d = (.55 * noise(s * .15, z * .035 + 3, 61, 2) + .28 * (1 - 2 * np.abs(np.tanh(noise(s * .34, z * .05, 71, 2))))) * smooth(z, TOP + 2.5, TOP - 5)
    d += .12 * (TOP - z) + .45 * smooth(z, 2.8, 0.) + .16 * smooth(z, 2.4, .3) * noise(s * .9, z * .9, 201, 3)
    # upright master joints split the face into pillars; many are broken off part of the way up, which leaves a shelf
    cs = s + .30 * noise(z * .22, s * .10, 171, 3) + .05 * noise(z * 1.1, s * .4, 175, 3); e = beds(-2, S[-1] + 4, .9, 4.2, r); i = np.clip(np.searchsorted(e, cs), 1, len(e) - 1)
    m = len(e) + 1; u = 2 * (cs - e[i - 1]) / (e[i] - e[i - 1]) - 1; side = np.minimum(cs - e[i - 1], e[i] - cs)
    broken = r.uniform(1.5, TOP - 1.2, m)[i] + .25 * noise(s * .9, z * .1, 181, 3); back = ((r.random(m) < .6) * r.uniform(.15, .75, m))[i]
    d += (.4 + .6 * smooth(z, .2, 3.2)) * (r.normal(0, .24, m)[i] + r.normal(0, .14, m)[i] * u)
    d += .5 * back - back * smooth(z, broken - .03, broken + .05) - .22 * np.exp(-(side / .07) ** 1.3) * (.4 + .6 * smooth(noise(z * .4, s * .3, 185, 2), -.8, .8))
    del cs, i, u, side, broken, back
    # thick formations
    b, j, u, v, a1, a2, thick, deal = blocks(Sx, Z, beds(-4, TOP + 6, 1.0, 3.4, r), (1.1, 2.6), r); off = deal(.17); step = r.normal(0, .13, len(off))
    d += off[b, j] + step[b] + deal(.10)[b, j] * u - .10 * bell(a1, .07); tone = r.normal(0, 1, len(off))[b] * .5
    # beds: hard ones stand out and break into blocks, soft ones are worn back and split into thin leaves
    e = beds(-4, TOP + 6, .10, .85, r, 1.2); b, j, u, v, a1, a2, thick, deal = blocks(Sx, Z, e, (.8, 2.8), r); m = len(e) + 1; hard = (r.random(m) > .33).astype(np.float32)
    hard[1:-1][np.diff(e) > .5] = 1; h = hard[b]
    thin = np.clip((thick / .32) ** .8, .22, 1.3); d += (h * .05 - (1 - h) * .085) * thin * (.6 + .8 * smooth(bumps(s * .21 + b * 7.7, b * 3.1, 81), -1, 1)) * (.45 + .75 * rough)
    off = deal(.062); off[r.random(off.shape) < .05] -= .24; k = h * (.35 + .9 * rough) * thin; d += k * (off[b, j] + deal(.035)[b, j] * u + deal(.03)[b, j] * v)
    d -= k * .06 * bell(a1, .022) + .05 * bell(a2, .018) + k * .05 * (1 - np.sqrt(np.clip(np.minimum(a1, a2) / .06, 0, 1)))
    tone = tone + r.normal(0, .7, m)[b] - .5 * (1 - h) + .25 * deal(1.)[b, j]
    # smaller breaks
    b, j, u, v, a1, a2, thick, deal = blocks(Sx + .01 * noise(s * 9, z * 9, 91, 2), Z + .006 * noise(s * 7, z * 7, 95, 2), beds(-4, TOP + 6, .035, .22, r), (1.0, 3.6), r); off = deal(.028)
    off[r.random(off.shape) < .05] -= .07; k = (.25 + rough) * (.55 + .45 * h)
    d += k * (off[b, j] + deal(.016)[b, j] * u) - (.4 + .6 * (1 - h)) * .020 * bell(a2, .010) - k * .018 * bell(a1, .010) + (1 - h) * r.normal(0, .022, len(off))[b]
    del b, j, u, v, a1, a2, thick, k, h, Sx, Z
    d += .035 * noise(s * 1.6, z * 2.2, 101, 5, .55) + .009 * noise(s * 14, z * 18, 111, 4, .6)
    # chutes that cut the rim: place along the foot, width, depth
    for at, wide, deep in (47, .7, 1.0), (57.5, .3, .5), (38, 1.0, 1.2):
        at = at + .042 * (TOP - z) + .15 * noise(z * .5, at, 121, 3)
        d -= deep * smooth(z, TOP - 8, TOP - .5) * np.exp(-np.abs((s - at) / (wide * (.35 + .65 * smooth(z, TOP - 7, TOP)))) ** 1.6)
    # in places the weather has rounded everything off, and the sea does so low down
    d = d.astype(np.float32); k = .55 * smooth(noise(s * .5, z * .8, 191, 3), .1, 1.6)
    d = d * (1 - k) + soft(d, .03 / UP, .03 / ALONG) * k + k * (.030 * noise(s * 4, z * 5, 193, 5, .62) + .012 * np.minimum(noise(s * 11, z * 13, 197, 3), .3))
    k = .22 * smooth(z, 1.7, .2); d = d * (1 - k) + soft(d, .05 / UP, .05 / ALONG) * k; del rough
    # the topmost hand's breadth is soil that juts out over the rock, except where it is washed bare
    deep = np.clip(.12 + .07 * noise(s * .9, 0, 131, 4, .6), .03, .30); bare = smooth(noise(s * .22, 9, 133, 4, .55), .75, 1.25)
    soil = smooth(z, TOP - deep - .03, TOP - deep + .01) * (1 - bare); mean = soft(d[-80:].mean(0), .10 / ALONG)
    d = d * (1 - soil) + soil * (mean[None] + .02 + .05 * noise(s * 1.7, 0, 135, 5, .6) + .03 * noise(s * 6, z * 7, 137, 4, .6) + .05 * smooth(z, TOP - .07, TOP - .01)) - (1 - bare) * .05 * bell(z - TOP + deep + .03, .03)
    X, Y = x[None] + nx[None] * d, y[None] + ny[None] * d; crest = .22 * noise(x * .09, y * .13, 141, 3) + .012 * x; zz = z + crest[None] * smooth(z, TOP * .3, TOP)
    cavity = np.clip((d - soft(d, .10 / UP, .10 / ALONG)) / .08, -1.5, 1.5)

    # the plateau: every column runs on from the rim to the middle line, closer rows near the rim
    q = np.linspace(0, 1, 60); lx, ly = (soft(np.interp(q, np.linspace(0, 1, len(middle)), middle[:, e]), 3, edge="edge") for e in (0, 1))
    i = soft(np.argmin((x[:, None] - lx) ** 2 + (y[:, None] - ly) ** 2, 1).astype(float), n * .012, edge="edge"); mx, my = np.interp(i, np.arange(60), lx), np.interp(i, np.arange(60), ly)
    T = np.linspace(0, 1, PLATEAU + 1)[1:, None] ** 2; w = np.exp(-T * np.hypot(X[-1] - mx, Y[-1] - my) / .22)
    tx, ty = ((a * w + soft(a, .5 / ALONG) * (1 - w)) * (1 - T) + m * T for a, m in ((X[-1], mx), (Y[-1], my))); away = np.hypot(tx - X[-1], ty - Y[-1])
    tz = zz[-1] + (.22 * noise(tx * .09, ty * .13, 141, 3) + .012 * tx - crest) * T + .30 * (1 - np.exp(-away / 1.6)) + .05 * (1 - np.exp(-away / .05)) + (.030 * noise(tx * .7, ty * .7, 151, 3) + .012 * noise(tx * 5, ty * 5, 161, 4, .6)) * smooth(away, 0, .12)
    grown = smooth(away - bare * (.25 + .18 * noise(s * .8, 0, 139, 4)) + .05 * noise(tx * 3, ty * 3, 213, 3) * bare, -.01, .06)
    # a million blades of grass: denser where they are close and where they stand on the rim. Place, nearness to the rim, two random moods (colour and length), and the way out over the edge
    r = np.random.default_rng(9)
    q = np.hypot(np.gradient(tx, axis=1), np.gradient(ty, axis=1)) * np.hypot(np.gradient(tx, axis=0), np.gradient(ty, axis=0)) * (44 / np.hypot(tx - EYE[0], ty - EYE[1])) ** 2 * (1 + 7 * np.exp(-away / .2)) * grown * (.35 + smooth(noise(tx * .8, ty * .8, 211, 4, .6), -1.2, 1.2))
    q[:, x > 36] = 0; q = q.ravel().astype(np.float64); i = r.choice(q.size, 1000000, p=q / q.sum()); jx, jy = r.normal(0, .02, (2, i.size)); gx, gy = tx.ravel()[i], ty.ravel()[i]
    grass = np.stack([gx + jx, gy + jy, tz.ravel()[i] - .004, np.exp(-away.ravel()[i] / .12), noise(gx * .9, gy * .9, 215, 4, .6), noise(gx * 3.1, gy * 3.1, 217, 3, .6), np.arctan2(ny, nx)[i % n]], 1).astype(np.float32)
    top = lambda a, b=None: np.concatenate([a, np.zeros((PLATEAU, n)) if b is None else b]).astype(np.float32)
    return dict(x=top(X, tx), y=top(Y, ty), z=top(zz, tz), soil=top(soil), turf=top(0 * soil, grown), tone=top(tone), cav=top(cavity)), np.stack([x, y]), grass

def recesses(G, foot):
    """The walls inside the recesses turn towards the camera but have few columns, so the rock there is stretched like rubber. They get more columns, then joints and broken faces of
    their own. Returns the finer sheet and the new outline."""
    # more columns where one step along the rock is a long step in the picture
    px = in_picture(*(G[k][:WALL] for k in "xyz"))[0]; n = px.shape[1]; j = np.arange(n - 1); step = np.where((px[:, :-1] < 3900) & (j > 300) & (j < 2560), np.abs(np.diff(px, axis=1)), 0)
    step = np.percentile(soft(np.minimum(step, 40), 0, 1.), 92, axis=0)
    q = np.concatenate([[0], np.cumsum(np.clip(soft(step, 3) / 2.4, 1, 6))]); q = np.interp(np.linspace(0, q[-1], int(q[-1]) + 1), q, np.arange(n))
    G = {k: between(a, q) for k, a in G.items()}; foot = between(foot, q); n = len(q); del px, step
    # d: how far the face stands out from the outline; s: way along it
    x, y, z = (G[k][:WALL] for k in "xyz"); fx, fy = foot.astype(np.float32); nx, ny = (a.astype(np.float32) for a in outward(soft(foot[0], 3), soft(foot[1], 3)))
    d = (x - fx) * nx + (y - fy) * ny; s = length(*foot).astype(np.float32); up = (-.5 + np.arange(WALL) * UP)[:, None].astype(np.float32)
    # side: where the face turns away from the general run of the wall. The sunlit prow is left as it is
    side = np.abs(np.gradient(soft(d, 3, 1), axis=1)) / np.gradient(s)[None]; side = soft(smooth(soft(side, 8, 2), .55, 1.7), 6, 2); prow = np.arange(n) >= np.argmin(foot[0])
    m = np.median(d, 0)
    side = np.clip(side * 1.15, 0, 1) * smooth(up, .3, 1.) * smooth(up, TOP - .10, TOP - .22) * np.where(prow, 0, smooth(in_picture(fx + nx * m, fy + ny * m, 9.)[0], 2440, 2500))[None].astype(np.float32)
    d = d * (1 - .85 * side) + soft(d, 11, 0) * .85 * side
    # beds and joints, counted along the depth of the recess, large ones and small ones; then a rough broken skin
    r = np.random.default_rng(12); m = side > .02; up_ = np.broadcast_to(up, d.shape)[m]; s_ = np.broadcast_to(s, d.shape)[m]; t = d[m] + .35 * s_
    Z = up_ + .05 * noise(t * .9, up_ * .5, 501, 3) + .02 * s_; cut = tone = crack = 0; bell = lambda x, w: np.exp(-(x / w) ** 2)
    for thin, thick, shape, amount, joint, share, seed in (.16, .55, (.7, 1.9), .055, .055, 1, 0), (.05, .17, (.9, 2.6), .020, .022, .6, 9):
        b, j, u, v, a1, a2, _, deal = blocks(t + .03 * noise(t * 4, up_ * 4, 511 + seed, 2), Z + .012 * noise(t * 5, up_ * 5, 515 + seed, 2), beds(-3, TOP + 4, thin, thick, r), shape, r)
        g1, g2 = bell(a1, joint * .32), bell(a2, joint * .28)
        cut = cut + deal(amount)[b, j] + deal(amount * .7)[b, j] * u + deal(amount * .5)[b, j] * v - joint * (.9 * g1 + .55 * g2) - .4 * joint * (1 - np.sqrt(np.clip(np.minimum(a1, a2) / (joint * 1.1), 0, 1)))
        crack = crack + (.8 * g1 + .6 * g2) * share; tone = tone + deal(.45)[b, j]
    cut += .030 * noise(t * 2.6, up_ * 3.4, 521, 5, .58) + .010 * noise(t * 13, up_ * 16, 531, 4, .62); push = np.zeros_like(d); push[m] = cut * side[m]
    x, y = fx + nx * d, fy + ny * d; tx, ty = (np.gradient(soft(a, 10, 6), axis=1) for a in (x, y)); l = np.hypot(tx, ty) + 1e-9; x -= ty / l * push; y += tx / l * push
    for k, f in ("cav", .8), ("tone", .5): G[k][:WALL] *= 1 - f * side
    G["cav"][:WALL][m] -= np.clip(crack, 0, 1.2) * side[m]; G["tone"][:WALL][m] += tone * side[m]
    # the rim is worn back by different amounts and sags a little, and bare earth shows along it
    wear = .15 + .85 * smooth(noise(s * .8, 3, 541, 4, .62), -.9, .7); cut = .075 * wear * smooth(up, TOP - .085, TOP - .02)
    cut[-40:] += .030 * noise(s[None] * 5, up[-40:] * 9, 547, 3, .6) * smooth(up[-40:], TOP - .12, TOP - .05); x -= nx * cut; y -= ny * cut
    X, Y, away, soil = G["x"][WALL:], G["y"][WALL:], np.hypot(G["x"][WALL:] - G["x"][WALL - 1], G["y"][WALL:] - G["y"][WALL - 1]), G["soil"]; X -= nx * cut[-1] * np.exp(-away / .16)
    Y -= ny * cut[-1] * np.exp(-away / .16)
    sag = np.clip(.05 * noise(s * 1.1, 5, 549, 4, .6) + .015, 0, .09); G["z"][WALL:] -= np.exp(-away / .10) * sag; z -= sag * smooth(up, TOP - .30, TOP); G["x"][:WALL], G["y"][:WALL] = x, y
    bare = np.clip(.012 + .045 * noise(s * 2.3, 1, 551, 5, .68), 0, .15); earth = np.maximum(1 - smooth(away, bare * .5, bare + .03), .62 * bell(away, .09))
    G["turf"][WALL:] = np.minimum(G["turf"][WALL:], 1 - earth)
    soil[WALL:] = np.maximum(soil[WALL:], earth); soil[:WALL] = np.maximum(soil[:WALL], smooth(up, TOP - .05, TOP - .03) * smooth(soil[WALL - 1], .2, .6))
    # three chips on the dark side would catch the sun: stained dark. Place in the picture, size, how much
    px, py, far = in_picture(*(G[k][:WALL] for k in "xyz")); G["dim"] = np.ones_like(G["x"])
    for cx, cy, size, k in (2413, 1417, 13, .97), (2400, 1517, 16, .80), (2370, 1612, 17, .85):
        e = np.exp(-(((px - cx) ** 2 + (py - cy) ** 2) / size ** 2) ** 2); G["dim"][:WALL] *= 1 - k * e * (far < far[e > .3].min() + 1.2)
    return G, foot

def turf(G, foot, grass):
    """Turf is never flat: hummocks and hollows, a rim that rises and dips, places where a piece has broken away, tussocks, mats of grass that hang over the edge and tufts on
    the first ledges under it. Changes G and returns the blades: standing, hanging and on the ledges."""
    ROWS = 320; a = WALL - ROWS; x, y, soil, green = (G[k][WALL:] for k in ("x", "y", "soil", "turf")); n = x.shape[1]; rx, ry = x[0].copy(), y[0].copy(); away = np.hypot(x - rx, y - ry)
    up = (TOP - np.arange(ROWS, 0, -1) * UP).astype(np.float32)[:, None]
    # bite: where turf breaks away at the rim. tussock: where it grows in tufts. kind: straw or olive. lift: how much higher the ground gets
    bite = lambda x, y: smooth(noise(x * .95, y * .95, 621, 2), .50, 1.15); tussock = lambda x, y: smooth(noise(x * 1.5, y * 1.5, 631, 3, .6), .05, 1.25)
    kind = lambda x, y: noise(x * .33, y * .50, 641, 4, .55) + .5 * tussock(x, y) - .25
    near = 1 - .72 * smooth(x, 9, 20)
    lift = near * np.clip(.13 * noise(x * .42, y * .42, 611, 3, .55), -.26, .20) * np.exp(-away / .9) - near * .20 * bite(x, y) * np.exp(-(away / .42) ** 1.5)
    # the topmost rock moves with the rim
    lift += .06 * noise(x * .50, y * .50, 601, 2) * smooth(away, .1, 1.6) + .018 * noise(x * 1.6, y * 1.6, 605, 2) * smooth(away, 0, .5) + .028 * tussock(x, y); G["z"][WALL:] += lift
    G["z"][a:WALL] += lift[0] * smooth(up, TOP - ROWS * UP, TOP)
    # bare earth where turf has broken away, and all along the very edge
    b = bite(rx, ry); scar = b * np.clip(1.25 - away / (.16 + .10 * noise(rx * 3, ry * 3, 623, 3)), 0, 1); scar = smooth(scar + .16 * noise(x * 7, y * 7, 625, 3, .6), .34, .60)
    lip = 1 - smooth(away, .05, .12 + .03 * noise(rx * 5, ry * 5, 627, 3))
    green[:] = np.minimum(green, 1 - np.maximum(scar, lip)); soil[:] = np.maximum(soil, np.maximum(scar * .95, lip))
    G["soil"][a:WALL] = np.maximum(G["soil"][a:WALL], smooth(up, TOP - .10, TOP - .03) * smooth(soil[0], .2, .6)); G["patch"] = np.zeros_like(G["x"]); G["patch"][WALL:] = kind(x, y)
    # standing blades: set on the new ground, long on the tussocks and here and there along the rim, none on bare earth
    g = np.flatnonzero(x[0] < 40); e, i = nearest(np.stack([x[:, g].ravel(), y[:, g].ravel()], 1), grass[:, :2], 3, .25); w = 1 / (e + 1e-3); w /= w.sum(1)[:, None]
    there = lambda a: (a[:, g].ravel()[i] * w).sum(1).astype(np.float32); r = np.random.default_rng(31); gx, gy = grass[:, 0], grass[:, 1]
    tall = (1 + 1.6 * tussock(gx, gy) ** 1.3 * r.uniform(.4, 1.15, len(grass))) * (.72 + .28 * smooth(noise(gx * .6, gy * .6, 651, 3), -1, .6)) * (1 + .5 * np.exp(-there(away) / .12) * smooth(noise(gx * 1.9, gy * 1.9, 655, 3), -.2, 1.))
    keep = r.random(len(grass)) > there(scar) * .97
    grass = np.concatenate([grass, tall[:, None], kind(gx, gy)[:, None]], 1).astype(np.float32); grass[:, 2] += there(lift); grass = grass[keep]
    # mats over the edge: long and thick in some places, nothing at all in others. Place, way out, length
    lx, ly, lz = (G[k][WALL + 4] for k in "xyz"); s = length(*foot); nx, ny = outward(soft(foot[0], 3), soft(foot[1], 3)); thick = smooth(noise(s * .9, 2, 661, 4, .62), -.05, 1.25)
    u = np.gradient(s) * (lx < 36) * (.42 + 2.2 * thick ** 1.4) * (1 - .8 * b) * (44 / np.hypot(lx - EYE[0], ly - EYE[1])); u[:int(n * .08)] = 0; j = r.choice(n, 40000, p=u / u.sum())
    m = len(j); back = r.uniform(-.02, .07, m); long = np.minimum(.045 * r.lognormal(0, .5, m) * (.75 + 1.9 * thick[j]) * (1 + 1.4 * (r.random(m) < .05)), .34)
    hang = np.stack([lx[j] - nx[j] * back + r.normal(0, .008, m), ly[j] - ny[j] * back + r.normal(0, .008, m), lz[j], np.arctan2(ny, nx)[j], long], 1).astype(np.float32)
    # tufts have rooted where the rock under the rim is level enough and can be seen
    X, Y, Z = (G[k][WALL - 900:WALL, ::2] for k in "xyz"); (ax, ay, az), (bx, by, bz) = ([np.gradient(q, axis=e) for q in (X, Y, Z)] for e in (1, 0))
    N = -np.stack([ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx]); q = np.sqrt((N ** 2).sum(0)) + 1e-12; px, _, far = in_picture(X, Y, Z)
    under = np.arange(900, 0, -1)[:, None] * UP
    faces = N[0] * (EYE[0] - X) + N[1] * (EYE[1] - Y) + N[2] * (EYE[2] - Z) > 0
    p = q * smooth(N[2] / q, .55, .9) * faces * (px > 1880) * (px < 2425) * np.exp(-under / 1.15) * smooth(under, .10, .22) * smooth(noise(s[None, ::2] * .55, (TOP - under) * .5, 671, 3), -.1, 1.1) * (44 / far) ** 1.2
    # o: the tuft each blade belongs to
    p = p.ravel().astype(np.float64); j = r.choice(p.size, 90, p=p / p.sum()); size = r.lognormal(0, .35, 90); o = np.repeat(np.arange(90), (170 * size).astype(int)); m = len(o); S = size[o]
    ox, oy = nx[::2][j % X.shape[1]], ny[::2][j % X.shape[1]]
    along = r.normal(0, .055, m) * S; bx = X.ravel()[j][o] - oy[o] * along + ox[o] * r.normal(0, .01, m); by = Y.ravel()[j][o] + ox[o] * along + oy[o] * r.normal(0, .01, m)
    L = .095 * S * r.lognormal(0, .35, m); turn = np.arctan2(oy, ox)[o] + r.normal(0, .9, m); out = r.uniform(.25, .9, m) * L; sag = r.uniform(.5, 1.7, m)
    T = np.array([0, .4, .75, 1.])
    ledge = np.stack([bx[:, None] + (np.cos(turn) * out)[:, None] * T ** 1.5, by[:, None] + (np.sin(turn) * out)[:, None] * T ** 1.5, Z.ravel()[j][o][:, None] - .004 + L[:, None] * (T - sag[:, None] * T ** 2)], -1).astype(np.float32)
    return grass, hang, ledge, np.clip(r.normal(0, 1, 90)[o] * .4 + r.normal(0, .5, m) - .5, -2, 2).astype(np.float32)

# ---------- the water ----------
def foam(foot):
    """Foam smeared by a long exposure: thickest at the foot of the rock, drawn out along it. Three layers: the foam, how near the rock is, and the foam once more, softer, for the spray above it."""
    (x0, y0), (x1, y1) = SEA; gx, gy = np.meshgrid(np.linspace(x0, x1, 1500), np.linspace(y0, y1, 1500)); px = gx[0, 1] - gx[0, 0]; w = lambda seed: 1.1 * noise(gx * .11, gy * .15, seed, 3)
    a, b = gx + w(301), gy + w(311)
    # r: way to the rock, run: place along its foot
    r, i = (q.reshape(gx.shape) for q in nearest(foot.T, np.stack([a.ravel(), b.ravel()], 1), 1, 2.)); run = length(*foot)[i]; a, b = a * .9 + b * .42, b * .9 - a * .42
    # near the rock the streaks follow its outline, farther out they drift with the swell. Where the outline would tear them apart the drift takes over
    ring = noise(run * .10, r * .85 + run * .05, 321, 4, .55); drift = noise(a * .07, b * .50, 331, 4, .55)
    torn = np.clip(22 * soft((np.hypot(np.gradient(run, axis=0), np.gradient(run, axis=1)) / px > 4).astype(float) * (r > .3), 1.7 / px, 1.7 / px), 0, 1)
    k = np.maximum(smooth(r, 1.5, 6), smooth(torn, 0, 1))
    thick = ring * (1 - k) + drift * k; wisp = noise(run * .22 + .5 * ring, r * 2.6 + .8 * ring, 341, 4, .62) * (1 - k) + noise(a * .16, b * 1.5 + .7 * drift, 351, 4, .62) * k
    f = np.exp(-(r * np.clip(1 + .40 * noise(gx * .35, gy * .45, 361, 4, .6), .5, 2) / 1.5) ** 1.2) * .8 * (.30 + .70 * smooth(noise(gx * .30, gy * .40, 371, 4, .6) + .4 * wisp, -1.0, .8)) + np.exp(-r / 4.5) * smooth(thick + .45 * wisp, -.8, 1.9) * .95 + .12 * np.exp(-r / 14) * smooth(drift + .35 * wisp, .0, 1.9)
    f = np.clip(f, 0, 1); k = smooth(np.clip(1.6 * soft(torn, .8 / px, .8 / px), 0, 1) * smooth(r, .8, 2.5), 0, 1); f = f * (1 - k) + soft(f, 1.3 / px, 1.3 / px) * k
    f, near, wide = soft(f, 1, 1), np.exp(-(r / 1.1) ** 2), soft(f, 1.1 / px, 1.1 / px)
    # two crests would meet in a hard Y in front of the point: both fade out before. Middle, half length, half width, turn, how much
    for cx, cy, long, broad, turn, k in (-5.9, -2.75, 1.9, .95, .64, .92), (-5.35, -3.75, 1.25, .8, .5, .8):
        u, v = gx - cx, gy - cy; e = 1 - k * np.exp(-(((u * np.cos(turn) + v * np.sin(turn)) / long) ** 2 + ((v * np.cos(turn) - u * np.sin(turn)) / broad) ** 2)); f = f * e; wide = wide * e
    return np.stack([f, near, wide]).astype(np.float32)
def stream(foot, step=.25):
    """Smooth water going round the headland: a height that is zero on the rock, grows with the distance along the border and is as even as possible in between. The water flows along its contour lines."""
    (x0, y0), (x1, y1) = SEA; gx, gy = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step)); px, py = np.hstack([foot, [[120, 120], [43, 24]]])
    qx, qy = np.roll(px, -1), np.roll(py, -1); land = np.zeros(gx.shape, bool)
    # inside the outline: an odd number of crossings to the left
    for i, v in enumerate(gy[:, 0]):
        e = np.flatnonzero((py > v) != (qy > v)); land[i] = np.searchsorted(np.sort(px[e] + (v - py[e]) / (qy[e] - py[e]) * (qx[e] - px[e])), gx[i]) % 2 == 1
    free = ~land; free[[0, -1]] = False; free[:, [0, -1]] = False; h = np.where(land, 0, nearest(foot.T, np.stack([gx.ravel(), gy.ravel()], 1), 1, 2.)[0].reshape(gx.shape) ** .8)
    lap = lambda a: free * (4 * a - np.roll(a, 1, 0) - np.roll(a, -1, 0) - np.roll(a, 1, 1) - np.roll(a, -1, 1)); r = -lap(h); p = r; e = (r * r).sum(); stop = e * 1e-20
    while e > stop: q = lap(p); k = e / (p * q).sum(); h = h + k * p; r = r - k * q; e, old = (r * r).sum(), e; p = r + e / old * p  # conjugate gradients
    return h, step
def threads(foot, reach=5.5, h=.066):
    """Noise drawn out along the stream, the way a long exposure draws out foam: threads with no hard ends, fine ones and broad ones."""
    psi, step = stream(foot); vy, vx = np.gradient(soft(psi, 3, 3), step); l = np.hypot(vx, vy) + 1e-6; vx, vy = -vy / l, vx / l; (x0, y0), (x1, y1), px = THREADS; (sx, sy), _ = SEA
    w, n = int((x1 - x0) / px), int((y1 - y0) / px)
    # large slow bends, so that no thread runs beside its neighbour for long
    gx, gy = sx + np.arange(psi.shape[1])[None] * step, sy + np.arange(psi.shape[0])[:, None] * step; a = .34 * noise(gx * .16, gy * .16, 401, 3) + .16 * noise(gx * .5, gy * .5, 405, 2)
    vx, vy = ((vx * np.cos(a) - vy * np.sin(a)).astype(np.float32), (vx * np.sin(a) + vy * np.cos(a)).astype(np.float32))
    r = np.random.default_rng(6); speck = lambda s, *size: (lambda a: a / a.std())(soft(r.normal(size=size).astype(np.float32), s, s)); fine = speck(1.6, n, w) * .55
    fine += speck(5., n, w) * .7; broad = speck(4.5, n // 4 + 1, w // 4 + 1); out = np.zeros((2, n, w), np.float32)
    def pick(t, y, x):  # reads t between its points
        i, j = np.floor(y).astype(np.int32), np.floor(x).astype(np.int32); a, b = y - i, x - j; H, W = t.shape; i0, i1, j0, j1 = i % H * W, (i + 1) % H * W, j % W, (j + 1) % W; t = t.ravel()
        return (t[i0 + j0] * (1 - b) + t[i0 + j1] * b) * (1 - a) + (t[i1 + j0] * (1 - b) + t[i1 + j1] * b) * a
    def part(m):
        Y, X = np.meshgrid(y0 + (np.arange(m, min(m + 16, n)) + .5) * px, x0 + (np.arange(w) + .5) * px, indexing="ij"); Y, X = Y.astype(np.float32), X.astype(np.float32)
        for way in (1, -1):
            x, y = X.copy(), Y.copy()
            for k in range(int(reach / h)):  # follow the stream, and add up what lies along it
                f = float(np.cos(k / int(reach / h) * np.pi / 2) ** 2); i, j = (y - y0) / px - .5, (x - x0) / px - .5; out[0, m:m + 16] += f * pick(fine, i, j)
                out[1, m:m + 16] += f * pick(broad, i / 4, j / 4)
                i, j = (y - sy) / step, (x - sx) / step; x, y = x + way * h * pick(vx, i, j), y + way * h * pick(vy, i, j)
    list(POOL.map(part, range(0, n, 16))); return (out / out.std((1, 2), keepdims=True)).astype(np.float16)

if __name__ == "__main__" and not os.path.exists(FILE):
    print("cliff: working out the rock, the turf and the foam, once. This takes a few minutes ...", flush=True); t = time.time(); G, foot, grass = rock(); outline = foot
    G, foot = recesses(G, foot); grass, hang, ledge, hue = turf(G, foot, grass)
    G = {k: a if k in "xyz" else a.astype(np.float16) for k, a in G.items()}; os.makedirs(os.path.dirname(FILE), exist_ok=True)
    np.savez(FILE + ".part.npz", grass=grass, hang=hang, ledge=ledge, hue=hue, foam=foam(outline), threads=threads(outline), box=np.array([*THREADS[0], THREADS[2]]), **G)
    os.replace(FILE + ".part.npz", FILE); print(f"cliff: done in {time.time() - t:.0f} s", flush=True)
