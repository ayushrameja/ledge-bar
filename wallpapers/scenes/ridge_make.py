"""Works out the mountain for ridge.py, once: gullies, broken ledges, the footpath, the place for the hut and the hills in the distance. numpy only.

The result is scenes/cache/ridge.npz, about 210 MB. It takes one to two minutes and 2 GB of memory. If the file is there already, nothing happens.
The land is a height map of 26 x 13 metres (a model: one metre stands for about a hundred). It starts from the rough shape in ridge_shape.py. Rain then cuts it, first the whole land, then once more on a grid
twice as fine where it is seen from near. All chance comes from numbered random streams, so every run gives the same mountain.
"""
import heapq, os
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from ridge_shape import WIDE, DEEP, HUT, crest_line, path_line, rough

HERE = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(HERE, "cache", "ridge.npz")
COARSE = DEEP / 1279; FINE = COARSE / 2                     # distance of the points: over the whole land, and in the part that is seen from near
LEFT, RIGHT, FRONT, BACK = -10.3, 5.6, -4.2, 5.7            # that part
POOL = ThreadPoolExecutor(min(8, os.cpu_count()))

# ---------- tools ----------
def step(v, a, b): k = np.clip((v - a) / (b - a), 0, 1); return k * k * (3 - 2 * k)
def even(z): return z / z.std()
def spread(at, points, s):
    """Weights of a Gaussian blur of width s as a matrix: a row for every place in `at`, a column for every point. The points may be unevenly spaced."""
    w = np.exp(-.5 * ((at[:, None] - points[None]) / s).astype(np.float32) ** 2) * np.gradient(points).astype(np.float32); return w / w.sum(1, keepdims=True)
def soft(z, s, y, x): return spread(y, y, s) @ z.astype(np.float32) @ spread(x, x, s).T
def finer(z, y, x, y0, x0, d, dx=None):
    """Smooth curve through the points of an even grid that starts at y0, x0 with distance d, read at the places y, x."""
    def weights(at, n):
        i = np.floor(at).astype(int); f = at - i; w = np.zeros((len(at), n), np.float32); taps = (-f ** 3 + 2 * f * f - f, 3 * f ** 3 - 5 * f * f + 2, -3 * f ** 3 + 4 * f * f + f, f ** 3 - f * f)
        for k, t in enumerate(taps): np.add.at(w, (np.arange(len(at)), np.clip(i + k - 1, 0, n - 1)), t / 2)
        return w
    return weights((y - y0) / d, z.shape[0]) @ z.astype(np.float32) @ weights((x - x0) / (dx or d), z.shape[1]).T
def noise(shape, seed, sizes, amounts):
    """Smooth random hills of several sizes on top of each other. Sizes are in points."""
    r = np.random.default_rng(seed); out = 0
    for s, a in zip(sizes, amounts):
        k = max(1, int(s / 3)) if s > 6 else 1; m = [n // k + 8 if k > 1 else n for n in shape]; places = [np.arange(n) * ((c - 1) / (c * k - 1) if k > 1 else 1) for n, c in zip(shape, m)]
        out = out + a * even(spread(places[0], np.arange(m[0]), s / k) @ r.normal(size=m).astype(np.float32) @ spread(places[1], np.arange(m[1]), s / k).T)
    return out
def nearest(X, Y, line, reach=1.):
    """Distance from every place to a line that never turns back in x, and the number of the nearest point of it. The points of the line are evenly spaced."""
    n = len(line); x, y = line.T; m = int(reach / np.hypot(*(line[1] - line[0]))); i = np.searchsorted(x, X).clip(0, n - 1); best = np.full(X.shape, 1e9)
    for tries in (range(-m, m + 1, 8), range(-7, 8)):
        start = i.copy()
        for k in tries: j = np.clip(start + k, 0, n - 1); d = (X - x[j]) ** 2 + (Y - y[j]) ** 2; w = d < best; best[w] = d[w]; i[w] = j[w]
    return np.sqrt(best), i
def line_of(f):
    """The curve y = f(x) as points 3 mm apart, as long as the path is."""
    x = np.arange(LEFT, 3.08, .003); t = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(f(x))))]; x = np.interp(np.arange(0, t[-1], .003), t, x); return np.c_[x, f(x)]
def smooth_line(v, s): return spread(np.arange(len(v)), np.arange(len(v)), s) @ v
def wander(n, s, seed): return even(smooth_line(np.random.default_rng(seed).normal(size=n + 400), s)[200:200 + n])

PATH = line_of(path_line)

# ---------- rain ----------
AROUND = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
def rain(z, d, cut, steep, r, stray, hours):
    """One shower: every point drains to its lowest neighbour, with a little chance in it, and is cut down the more the more land drains through it. cut = how easily the ground gives way,
    steep = the slope at which it slides, hours = how long it rains. Points are sorted by how far they are from the edge of the map, so that whole rows of points can be worked out at once."""
    # to = the point that each point drains to
    ny, nx = z.shape; n = z.size; h = z.ravel(); own = np.arange(n, dtype=np.int32); to = own.reshape(ny, nx).copy(); luck = r.random((ny + 8, nx + 24), np.float32)
    def lowest(a):
        s = slice(max(a, 1), min(a + 128, ny - 1)); best = np.zeros((s.stop - s.start, nx - 2), np.float32); way = np.zeros(best.shape, np.int32); here = z[s, 1:-1]
        for k, (a, b) in enumerate(AROUND):
            fall = (here - z[s.start + a:s.stop + a, 1 + b:nx - 1 + b]).astype(np.float32); fall *= (1 - stray / 2 + stray * luck[s.start + k:s.stop + k, 3 * k:3 * k + nx - 2]) / float(np.hypot(a, b))
            np.copyto(way, a * nx + b, where=fall > best); np.maximum(best, fall, out=best)
        to[s, 1:-1] += way
    list(POOL.map(lowest, range(0, ny - 1, 128))); to = to.ravel(); end = to
    while True:  # follow the water to the end, twice as far each time
        q = end[end]
        if np.array_equal(q, end): break
        end = q
    # hollows without a way out run over at the lowest point of their rim, from the edge of the map inwards
    inner = np.zeros((ny, nx), bool); inner[1:-1, 1:-1] = True; pits = np.flatnonzero(inner.ravel() & (to == own))
    if len(pits):
        basin = np.zeros(n, np.int32); basin[pits] = np.arange(1, len(pits) + 1); basin = basin[end].reshape(ny, nx); cell = own.reshape(ny, nx); rims = []
        for a, b in ((0, 1), (1, 0), (1, 1), (1, -1)):
            p = slice(0, ny - a), slice(max(0, -b), nx - max(0, b)); q = slice(a, ny), slice(max(0, b), nx + min(0, b)); m = basin[p] != basin[q]; i, j = cell[p][m], cell[q][m]; rims += [(i, j), (j, i)]
        i, j = np.concatenate(rims, 1); basin = basin.ravel(); u, v = basin[i].astype(np.int64), basin[j]; rim = np.maximum(h[i], h[j]); pair = u * (len(pits) + 1) + v; o = np.lexsort((rim, pair))
        o = o[np.r_[True, np.diff(pair[o]) > 0]]
        u, v, i, rim = u[o], v[o].tolist(), i[o], rim[o].tolist(); first = np.searchsorted(u, np.arange(len(pits) + 2)).tolist(); way = [-1] * (len(pits) + 1); heap = [(-1., -1)]; done = set()
        while heap:
            _, e = heapq.heappop(heap); b = v[e] if e >= 0 else 0
            if b in done: continue
            done.add(b); way[b] = e; [heapq.heappush(heap, (rim[k], k)) for k in range(first[b], first[b + 1]) if v[k] not in done]
        to = to.copy(); to[pits] = i[way[1:]]
    # how many points it is to the edge
    far = (to != own).astype(np.int32); p = to
    while True:
        q = p[p]
        if np.array_equal(q, p): break
        far += far[p]; p = q
    # sort the points by that; level = where each group begins
    order = np.argsort(far.astype(np.uint16) if far.max() < 65536 else far, kind="stable"); level = np.r_[0, np.cumsum(np.bincount(far))].tolist(); place = np.empty(n, np.int32); place[order] = own
    down = place[to[order]]
    # from the farthest points down: how much land drains through each
    area = np.full(n, d * d)
    for a, b, c in zip(level[-3::-1], level[-2:0:-1], level[:0:-1]): area[a:b] += np.bincount(down[b:c] - a, area[b:c], b - a)
    # from the edge up: cut every point towards the one it drains to, no steeper than the ground can stand
    jump = np.abs(order - to[order]); run = np.where((jump == 1) | (jump == nx), d, d * 2 ** .5); h = h[order]; w = cut.ravel()[order] * np.sqrt(area) * hours / run; top = run * steep.ravel()[order]
    keep = 1 / (1 + w); w *= keep
    for a, b in zip(level[1:], level[2:]): g = h[down[a:b]]; h[a:b] = np.minimum(h[a:b] * keep[a:b] + w[a:b] * g, g + top[a:b])
    out = np.empty(n); out[order] = h; return out.reshape(ny, nx)
def creep(z, c):
    """Loose ground slips and rounds off what the water left sharp. c = how much of it, for every point."""
    n = max(1, int(np.ceil(np.max(c) / .2))); c = c / n if np.ndim(c) == 0 else c[1:-1, 1:-1] / n
    for _ in range(n): z[1:-1, 1:-1] += c * (z[2:, 1:-1] + z[:-2, 1:-1] + z[1:-1, 2:] + z[1:-1, :-2] - 4 * z[1:-1, 1:-1])
    return z

# ---------- the mountain ----------
def gullies():
    """The whole land at medium grain: rain on ground of uneven hardness, so gullies differ in size, spacing and direction, with quiet ground between.
    The crest, the path and the summit keep their shape."""
    x, y = np.linspace(-WIDE / 2, WIDE / 2, 2560), np.linspace(-DEEP / 2, DEEP / 2, 1280); X, Y = np.meshgrid(x, y); z0 = rough(x, y).astype(float); s = z0.shape; r = np.random.default_rng(32)
    n = lambda k, sizes, amounts: noise(s, 3200 + k, sizes, amounts)
    # near = the slope right in front of the camera, which is the quiet one
    off = Y - crest_line(x)[None]; d = np.abs(off) / np.sqrt(1 + np.gradient(crest_line(x), x) ** 2)[None]; near = step(-X, 7.6, 8.8) * (1 - step(off, 0, .5))
    # free = where the rain may work, foot = nothing under the mist, hard and loose = how the ground resists and slips
    free = np.minimum(step(d, .03, .24), step(np.hypot(X - HUT[0], Y - HUT[1]), .35, .9)) * (1 + .5 * step(off, 0, .5)); foot = step(z0, .5, 1.); hard = even(n(2, (100, 40, 14, 5), (1., .8, .5, .3)))
    loose = even(n(3, (80, 30), (1., .7)))
    z = z0 + free * foot * n(1, (60, 30, 12, 4), (.015, .015, .012, .004)); cut = (1 - .5 * near) * .35 * np.exp(-.6 * hard) * free * foot; slip = np.exp(1.5 * loose)
    slip = np.clip(slip / np.percentile(slip, 98), .02, 1) * (.1 + .9 * np.minimum(free, 1)); steep = 2.6 * np.exp(.25 * hard)
    for _ in range(16): z = creep(rain(np.maximum(z, 0), COARSE, cut, steep, r, .8, .05), .006 * .05 / COARSE ** 2 * slip)
    e = z - z0; e -= soft(e, .25, y, x); return z0 + e * (.25 + .75 * np.minimum(free, 1))
def ledges(coarse):
    """The part that is seen from near, twice as fine: crisp rills, and beds of hard rock that cross the slope. Where they come out the ground climbs in uneven steps, grass on the treads and bare rock on the risers."""
    x, y = np.arange(LEFT, RIGHT, FINE), np.arange(FRONT, BACK, FINE); X, Y = np.meshgrid(x, y); s = X.shape; r = np.random.default_rng(8); n = lambda k, sizes, amounts: noise(s, 800 + k, sizes, amounts)
    blur = lambda a, w: soft(a, w * FINE, y, x)
    base = finer(coarse, y, x, -DEEP / 2, -WIDE / 2, COARSE); path = np.minimum(nearest(X, Y, PATH, .4)[0], .2); off = Y - crest_line(x)[None]
    low = step(base, .55, 1.) * step(np.minimum(np.minimum(X - LEFT, RIGHT - X), np.minimum(Y - FRONT, BACK - Y)), .02, .4)  # nothing happens under the mist and at the border of this part
    # the ground beside the path and under the hut stays as it is
    bench = np.exp(-(path / .13) ** 2); hold = np.maximum(np.maximum(np.exp(-(path / .025) ** 2), .8 * bench), np.exp(-(np.hypot(X - HUT[0], Y - HUT[1]) / .16) ** 4)); free = low * (1 - hold)
    # rills
    slope = lambda a, w: np.hypot(*np.gradient(blur(a, w), FINE)); patch = even(n(2, (170, 60, 18), (1., .8, .4))); bare = step(patch + 1.1 * (slope(base, 5) - .95), .35, 1.15) * free
    cut = 1.3 * np.exp(-.71 * patch) * free * (1 - .6 * step(-X, 7.6, 8.8) * step(-off, -.05, .2)); slip = np.clip(np.exp(-.9 * patch) / 4, .04, 1) * (1 - .8 * bare); steep = np.full(s, 3.)
    z = base + free * n(3, (2, 5, 12, 28), (.003, .006, .012, .019))
    for _ in range(14): z = creep(rain(z, FINE, cut, steep, r, .5, .02), .0012 * .02 / FINE ** 2 * slip)
    d = z - base; d -= blur(d, 24); z = base + .035 * np.tanh(d / .035) * free; del d, cut, slip, steep
    # beds of rock, each with its own thickness, slightly tilted: t is the place of a point in its bed, b the share of the bed that is a steep face, w tells where the beds show
    free = free * (1 - .9 * bench); z = z + .07 * free * (z - blur(z, 14)); z = z + .1 * free * (z - blur(z, 5)); r = np.random.default_rng(85); thick = .1 * np.exp(r.normal(-.15, .8, 400))
    top = np.r_[0, np.cumsum(thick)]; face = r.uniform(.07, .17, 400)
    at = z + .13 * X - .1 * Y + n(11, (90, 30, 9, 3), (.05, .022, .007, .0025)) + 6; i = np.clip(np.searchsorted(top, at) - 1, 0, 399); t = (at - top[i]) / thick[i]; b = face[i]
    climb = np.where(t < 1 - b, t * .4 / (1 - b), .4 + (t - 1 + b) / b * .6)
    w = step(even(n(12, (70, 26, 9), (1., .9, .5))) + .5 * patch + .9 * (slope(z, 6) - 1.), -.35, .95) * free * (1 - .5 * step(off, .1, .5))
    quiet = lambda x0, y0, a: np.exp(-(((X - x0) / a) ** 2 + ((Y - y0) / a) ** 2) ** 2); w = w * (1 - .95 * quiet(3.41, 3.31, .7)) * (1 - .8 * quiet(4.4, -2.75, .6))
    rock = np.where(t > 1 - b, w, 0); z = z + w * (climb - t) * thick[i] + rock * n(13, (1.2, 2.5, 6), (.0015, .003, .004)); z = np.where(w > .02, blur(z, .7), z); rock = blur(rock, .8); del at, i, t, b, climb, w
    # lumps just behind the crest that would catch the evening sun as loose white flecks lose their tops
    sun = np.array([.8, -.22, .17]); c, q = np.cos(np.radians(62)), np.sin(np.radians(62)); sx, sy = sun[0] * c + sun[1] * q, sun[1] * c - sun[0] * q; k = np.hypot(sx, sy); h = z.astype(np.float32)
    shade = np.full(s, -9., np.float32)
    for m in range(3, int(5 / FINE), 3):
        a, b = int(sx / k * m), int(sy / k * m); p = slice(max(0, -b), s[0] - max(0, b)), slice(max(0, -a), s[1] - max(0, a)); q = slice(max(0, b), s[0] + min(0, b)), slice(max(0, a), s[1] + min(0, a))
        np.maximum(shade[p], h[q] - float(sun[2] / k * m * FINE), out=shade[p])
    over = z - shade; z = z - blur(low * step(off, .05, .14) * step(z, .7, 1.) * (over > -.004) * (over < .5) * np.clip(over + .006, 0, None), 1.)
    # grass grows in lumps. hollow, for the colours: above 0 on spurs, below 0 in hollows
    tuft = np.clip(even(n(21, (1.1, 2.2, 5), (.35, .7, .6))), -1., 2.6) * (.45 + .55 * step(patch * .5 + n(22, (40, 12), (1., .7)), -1.2, 1.4))
    z = z + .0024 * tuft * low * (1 - .8 * np.exp(-(path / .02) ** 2)) * (1 - .5 * rock)
    hollow = blur(z, 2.) - blur(z, 12.); return z - base, rock, np.clip(hollow / (2.5 * hollow[z > .8].std()), -1, 1) * low
def finish(x, y, z, rock):
    """The crest is combed to one clean line, the footpath is cut into the slope, the ground under the hut is levelled. x and y are the final, uneven points."""
    X, Y = np.meshgrid(x, y); blur = lambda a, s: soft(a, s, y, x); front = 1 - .55 * step(X, -7.5, -5.5)
    crest = spread(x, x, .04) @ y[np.where(np.abs(Y - crest_line(x)[None]) < .3, z, -1).argmax(0)]; off = Y - crest[None]; around = (X > -10.6) & (X < 3.4); m = around & (np.abs(off) < 1); d = np.full(z.shape, 9.)
    d[m] = nearest(X[m], Y[m], line_of(lambda a: np.interp(a, x, crest)))[0]
    for s, w in ((.045, 1 - step(d, .03, .17)), (.06, 1 - step(d, 0, .07))): z = z + (blur(z, s) - z) * w * front
    rock = rock * step(d, .05, .2)
    # four places are smoothed: pale ledges and pits there would pull the eye from the path
    for a, b, wide, deep in ((-7.1, -.52, .75, .36), (-2.72, .93, .2, .2), (-5.75, -.98, .75, .3), (-9.35, .76, .75, .3)):
        w = 1 - step(np.hypot((X - a) / wide, (Y - b) / deep), .5, 1.); z = z + (blur(z, .11) - z) * w; rock = rock * (1 - w)
    # deep hollows just under the crest look like eye sockets when the moon stands behind them
    w = step(off, -.02, .1) * (1 - step(d, .45, .8)) * (X < 2.6); z = z + .9 * w * np.maximum(blur(z, .13) - z, 0); rock = rock * (1 - .7 * w)
    # the path: nearly level across, sunk a little, wider and narrower, with a bank where the slope is cut
    n = len(PATH); line = PATH + np.c_[wander(n, 26, 1), wander(n, 26, 2)] * .0035; m = around & (np.abs(Y - np.interp(X, *PATH.T)) < .45); q, i = nearest(X[m], Y[m], line, .5); q = np.minimum(q, .2)
    half = np.interp(line[:, 0], [-10, -8, 3], [.0052, .0056, .0095]) * np.exp(.24 * wander(n, 30, 3) + .12 * wander(n, 9, 4)); row, column = np.searchsorted(y, line[:, 1]), np.searchsorted(x, line[:, 0])
    level = smooth_line(z[row, column], 18) - .003 + .001 * wander(n, 8, 5); here = z[m]
    bank = np.interp(line[:, 0], [-10, -6, 3], [.016, .02, .03])[i]; a = step((q - half[i]) / bank, 0, 1); lip = .0014 * np.exp(-((q - half[i] - .75 * bank) / (.35 * bank)) ** 2)
    z[m] = (.55 * level[i] + .45 * (here - .003)) * (1 - a) + here * a + lip * (1 - step(q, .05, .1))
    path = np.full(z.shape, .2, np.float32); path[m] = np.minimum(np.maximum(q - half[i], -.02) + .0085, .2)  # .0085 is the edge of the tread
    d = np.hypot(X - HUT[0], Y - HUT[1]); top = z[np.searchsorted(y, HUT[1]), np.searchsorted(x, HUT[0])]; a = step(d, .135, .30)
    z = top * (1 - a) + z * a + (1 - a) * .002 * np.random.default_rng(3).normal(size=z.shape)
    # where it is too steep for grass, rock shows
    steep = np.hypot(np.gradient(z, x, axis=1), np.gradient(z, y, axis=0)); rock = np.maximum(rock, .8 * step(steep, 1.7, 2.7) * step(d, .2, .35)); return z, np.clip(rock, 0, 1), path, top
def distance(plain):
    """The hills in the distance are the same land once more, stretched, seen from its other side. By day the haze softens them and the plain shape is enough. At night
    their outline is dark against the mist: rain cuts small gullies into them, and what grows there is worked out too."""
    d = .0135; x, y = np.arange(-24, 18.5, d), np.arange(-7.6, 5.2, d); z0 = finer(soft(1.3 * plain, .5, *map(np.arange, plain.shape)), y, x, -8.45, -26, 16.9 / 964, 52 / 1734).astype(float); s = z0.shape
    r = np.random.default_rng(21); blur = lambda a, w: soft(a, w, y, x); n = lambda k, size: noise(s, 2100 + k, (size / d / 2,), (1,))
    def cloud(size, rough):
        """Noise of every size below this one, uneven like real plant cover."""
        ky, kx = np.fft.fftfreq(s[0], d)[:, None], np.fft.rfftfreq(s[1], d)[None]; return even(np.fft.irfft2(np.fft.rfft2(r.normal(size=s)) * (size ** -2 + kx ** 2 + ky ** 2) ** (-rough / 2), s))
    below = z0.max(0)[None] - z0; foot = step(z0, .25, .8); hard = even(n(1, .9) + .6 * n(2, .3)); steep = 1.5 * np.exp(.25 * hard)
    z = z0 + foot * (.25 + .75 * step(below, .02, .35)) * (.03 * n(3, .42) + .022 * n(4, .17) + .012 * n(5, .06))
    cut = .3 * np.exp(-.7 * hard) * (.35 + .65 * step(n(6, 1.6), -.9, .9)) * foot * (.15 + .85 * step(below, .1, 1.1))
    for _ in range(12): z = creep(rain(z, d, cut, steep, r, .7, .05), .0014 * .05 / d ** 2)
    e = z - z0; z = z0 + e - blur(e, .55); m = z0 > .8; hollow = blur(z, .1) - blur(z, .02); hollow /= hollow[m].std(); wide = blur(z, .5) - blur(z, .08); wide /= wide[m].std()
    wood = step(.35 * hollow + .6 * wide + .95 * cloud(1.3, 1.3), .05, 1.2); bare = step(np.hypot(*np.gradient(z, d)) + .22 * cloud(.3, 1.2), 1.15, 1.7) * (1 - .7 * wood)
    tone = np.clip(.5 + .34 * cloud(1.2, 1.15) - .14 * hollow, 0, 1)
    return dict(hills_x=x, hills_y=y, hills=z, wood=wood, bare=bare, tone=tone)

def main():
    if os.path.exists(FILE): return
    print("ridge: working out the mountain, about two minutes, only this once", flush=True); coarse = gullies(); detail, rock, hollow = ledges(coarse)
    at = lambda z, y, x: finer(z, y, x, -DEEP / 2, -WIDE / 2, COARSE); close = lambda z, y, x: finer(z, y, x, FRONT, LEFT, FINE)
    # the final points stand close together where the camera is near, and wide apart where only mist or the far side is
    whole = lambda n, size, parts: (np.concatenate([np.arange(a, b, c) for a, b, c in parts]) / (n - 1) - .5) * size
    def points(size, n, a, b, c, near):
        g = np.linspace(-size / 2, size / 2, n)[::2]; p = np.arange(a, b, FINE); p = np.r_[p[p <= c], p[p > c][1::2]]; p = np.r_[g[g < a - .01], p, g[g > p[-1] + .005]]
        q = p[:-1][(p[:-1] >= near[0]) & (p[:-1] < near[1])]; return np.sort(np.r_[p, q + np.diff(p)[np.searchsorted(p, q)] / 2])
    x, y = points(WIDE, 2560, LEFT, RIGHT, -1.5, (-10.28, -6.4)), points(DEEP, 1280, FRONT, BACK, 99, (-1.7, .7))
    hx, hy = whole(2560, WIDE, ((0, 60, 4), (60, 1000, 1), (1000, 2560, 2))), whole(1280, DEEP, ((0, 150, 4), (150, 1010, 1), (1010, 1280, 4)))
    plain = soft(at(coarse, hy, hx) + close(detail, hy, hx), 1.3, np.arange(len(hy)), np.arange(len(hx)))
    # hollows and spurs of the outer land too, faded out where the fine part has its own
    gx, gy = np.linspace(-WIDE / 2, WIDE / 2, 2560), np.linspace(-DEEP / 2, DEEP / 2, 1280); wide = soft(coarse, 2 * COARSE, gy, gx) - soft(coarse, 14 * COARSE, gy, gx)
    wide = np.clip(wide / (2.5 * wide[coarse > .6].std()), -1, 1); wide *= 1 - step(np.minimum(np.minimum(gx[None] - LEFT, RIGHT - gx[None]), np.minimum(gy[:, None] - FRONT, BACK - gy[:, None])), .02, .4)
    hollow = np.clip(at(wide, y, x) + close(hollow, y, x), -1, 1); z, rock, path, top = finish(x, y, (at(coarse, y, x) + close(detail, y, x)).astype(float), np.clip(close(rock, y, x), 0, 1)); del detail, coarse
    # written under another name first, so that a run that was broken off leaves no half file
    out = dict(x=x, y=y, z=z, rock=rock, path=path, hollow=hollow, hut=[*HUT, top], plain=plain, **distance(plain)); os.makedirs(os.path.dirname(FILE), exist_ok=True); part = FILE[:-4] + "-part.npz"
    np.savez(part, **{k: np.asarray(v, np.float64 if np.ndim(v) == 1 else np.float32) for k, v in out.items()}); os.replace(part, FILE)
if __name__ == "__main__": main()
