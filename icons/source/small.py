"""The icons from 16 to 48 pixels: an empty folder rendered for that size, and the mark laid in pixel by pixel."""
import numpy as np
from PIL import Image
from colours import COLOURS, ICONS, PLAIN
from shapes import arch, cut, disc, ellipse, join, poly, rect, seg

# ---------- the marks ----------
# Up to 24 pixels, and three times at 32, a scaled shape turns to mush, so these are drawn by hand:
# the first number is the top row, # is a full pixel, 1-9 are tenths of one.
ART = {
16: {
"code": (8, """
.......#....
..#8...#8#..
.#8...#..8#.
#8....#...8#
.#8..#...8#.
..#8.#..8#..
....#.......
"""),
"documents": (8, """
####..
#####.
######
#....#
######
#....#
######
"""),
"downloads": (8, """
...##...
...##...
.######.
..####..
...##...
........
########
"""),
"games": (9, """
.8######8.
##.#######
#...###.##
##.#######
###8..8###
##......##
"""),
"home": (8, """
....##....
...####...
..######..
.########.
..##..##..
..##..##..
..##..##..
"""),
"ideas": (8, """
.####.
######
######
######
.####.
.3333.
.####.
"""),
"music": (8, """
..######
..######
..#....#
..#....#
.##...##
###..###
##6..##6
"""),
"pictures": (8, """
........##..
...##...##..
..####......
.######..#..
#######.###.
############
"""),
"private": (8, """
.8##8.
.#..#.
.#..#.
######
######
######
######
"""),
"study": (8, """
.....##.....
...######...
############
...######..#
...........#
...######..#
....####....
"""),
"videos": (8, """
5#####5...#
#######..##
#######.###
#######.###
#######..##
5#####5...#
"""),
"work": (8, """
...####...
...#..#...
##########
##########
....##....
##########
##########
"""),
},
20: {
"code": (10, """
...##...##.##...
..##....##..##..
.##....##....##.
##.....##.....##
.##....##....##.
..##..##....##..
...##.##...##...
"""),
"documents": (10, """
#####6..
######6.
########
##....##
########
##....##
########
"""),
"downloads": (10, """
....##....
....##....
.8######8.
..8####8..
...8##8...
..........
##########
"""),
"games": (10, """
.8########8.
###.#####.##
##...#######
###.###.####
############
###8....8###
##8......8##
"""),
"home": (10, """
.....##.....
....####....
...######...
..########..
.##########.
..###..###..
..###..###..
"""),
"ideas": (10, """
.####.
######
######
######
.####.
.3333.
.####.
"""),
"music": (10, """
...#######
...#######
...#.....#
...#.....#
.###..####
####.#####
8##5.8###5
"""),
"pictures": (10, """
..........##..
....##....##..
...####.......
..######...#..
.########.###.
##############
##############
"""),
"private": (10, """
.8####8.
.#5..5#.
.#5..5#.
########
###..###
########
8######8
"""),
"study": (10, """
....####....
.##########.
############
...######..#
...........#
...######..#
...8####8...
"""),
"videos": (11, """
4######4...#
########..##
########.###
########.###
########..##
4######4...#
"""),
"work": (10, """
...8####8...
...#....#...
8##########8
############
.....##.....
############
8##########8
"""),
},
24: {
"code": (11, """
........##......
...##...##.##...
..##....##..##..
.##....##....##.
##.....##.....##
.##....##....##.
..##..##....##..
...##.##...##...
......##........
"""),
"documents": (11, """
#####.6.
#####.#6
#####...
########
##....##
########
##....##
########
########
"""),
"downloads": (11, """
....##....
....##....
.##.##.##.
..######..
...####...
....##....
..........
##########
##########
"""),
"games": (12, """
.8##########8.
####.#####.###
###...########
####.###.#####
##############
####8....8####
###8......8###
8#8........8#8
"""),
"home": (11, """
.....##.....
....####....
...######...
..########..
.##########.
############
..###..###..
..###..###..
..###..###..
"""),
"ideas": (11, """
..####..
.######.
########
########
########
.######.
..####..
..3333..
..####..
"""),
"music": (11, """
...#########
...#########
...##.....##
...##.....##
...##.....##
.####..#####
#####.######
#####.######
7###5.7####5
"""),
"pictures": (11, """
............8#8.
.....##.....###.
....####....8#8.
...######.......
..########...#..
.##########.###.
################
################
"""),
"private": (11, """
.7######7.
.##8..8##.
.##....##.
.##....##.
##########
####..####
####..####
##########
8########8
"""),
"study": (11, """
......##......
....######....
..##########..
##############
...########..#
.....####....#
.............#
...########..#
...8######8...
"""),
"videos": (12, """
4#######4....#
#########...##
#########..###
#########.####
#########.####
#########..###
#########...##
4#######4....#
"""),
"work": (11, """
...######...
...#....#...
8##########8
############
############
.....##.....
############
############
8##########8
"""),
},
32: {
"games": (15, """
.6##############6.
6################6
#####.#######..###
#####.#######..###
###.....##..######
#####.####..######
#####.############
######6....6######
#####6......6#####
6###6........6###6
"""),
"ideas": (14, """
..38##83..
.7######7.
3########3
4########4
4########4
2########2
.7######7.
..8####8..
...####...
...5555...
...####...
...5##5...
"""),
"videos": (15, """
7#########7.......
###########.....7#
###########...5###
###########.28####
###########.######
###########.######
###########.28####
###########...5###
###########.....7#
7#########7.......
"""),
},
}

def drawn(n, size):
    row, text = ART[size][n]; lines = text.split(); left = (size - len(lines[0])) // 2; o = np.zeros((size, size))
    for j, line in enumerate(lines): o[row + j, left:left + len(line)] = [1 if ch == "#" else 0 if ch == "." else int(ch) / 10 for ch in line]
    return o

def shape(n, size, x, y):
    """The other marks as distance to their edge. x, y in pixels from the middle of the icon; straight edges sit on whole pixels."""
    middle, h = {48: (-7.5, 8.5), 40: (-6, 7), 32: (-4, 6)}[size]; y = y - middle; pick = lambda *v: v[(48, 40, 32).index(size)]
    if n == "code":
        a, i, o, lean, w = pick((6, 6.7, 12.7, 2, 1.5), (5, 5.6, 10.6, 1.7, 1.25), (4, 4.5, 8.5, 1.4, 1))
        hook = lambda e: join(seg(x, y, (e * i, a), (e * o, 0), w), seg(x, y, (e * o, 0), (e * i, -a), w))
        return join(hook(-1), hook(1), seg(x, y, (lean, a + .25), (-lean, -a - .25), w))
    if n == "music":
        a, b = -2, pick(9, 7, 6); beam, stem = pick((3, 3), (3, 2), (2, 2)); hx, hy = pick((3.6, 2.7), (3, 2.3), (2.6, 2)); d = pick(1.5, 1, 0)
        top = poly(x, y, [(a - stem, h - beam - d), (b, h - beam), (b, h), (a - stem, h - d)], .5)
        stems = join(rect(x, y, a - stem, a, -h + hy, h - 1 - d, .3), rect(x, y, b - stem, b, -h + hy + d, h - 1, .3))
        return join(top, stems, ellipse(x, y, (a - hx + .1, -h + hy), hx, hy, .3), ellipse(x, y, (b - hx + .1, -h + hy + d), hx, hy, .3))
    if n == "pictures":
        a, near, far, sun, r = pick((14, (-4, 6), (7, -.2), (8.6, 5.4), 2.4), (11.5, (-3.5, 5), (5.6, 0), (7, 4.5), 2), (9, (-2.5, 4.4), (4.6, .3), (5.5, 4), 1.6))
        peak = lambda foot, tip, r: poly(x, y, [(foot, -h), (2 * tip[0] - foot, -h), tip], r)
        return join(peak(-a, near, .4), peak(a, far, .3), disc(x, y, sun, r))
    if n == "videos":
        a, b, l, t, g, r = pick((-13, 3, 13, 6.5, 2, 2.4), (-11, 2, 11, 6, 1, 2)); body = rect(x, y, a, b, -t, t, r)
        if size == 48: body = cut(body, poly(x, y, [(-7.2, -3.2), (-1.6, 0), (-7.2, 3.2)], .3))  # smaller, the play sign is a blot
        return join(body, poly(x, y, [(b + g, -.2 * t), (l, -.94 * t), (l, .94 * t), (b + g, .2 * t)], .5))
    if n == "documents":
        a, f, g, side, lines = pick((7, 5, 2, 3, (.5, -3.5)), (5, 4, 1, 2, (-1, -4)), (5, 4, 1, 2, (0, -3))); t = h - 1
        page = cut(rect(x, y, -a, a, -h, t, 1), rect(x, y, a - f, 99, t - f, 99, .3))
        flap = poly(x, y, [(a - f + g, t), (a - f + g, t - f + g), (a, t - f + g)], .2)
        return join(cut(page, *[rect(x, y, -a + side, a - side, v - g, v) for v in lines]), flap)
    if n == "downloads":
        x = x - pick(0, .5, 0); stem, tray, half, a, w, gap = pick((4, 3, 8, 5.2, 1.75, 2), (3, 2, 6.5, 4.2, 1.45, 2), (2, 2, 6, 3.7, 1.25, 1))
        tip = -h + tray + gap
        head = join(seg(x, y, (-a, tip + a + w * 1.2), (0, tip + w * 1.2), w), seg(x, y, (a, tip + a + w * 1.2), (0, tip + w * 1.2), w))
        return join(rect(x, y, -stem / 2, stem / 2, tip + 1.2, h, .5), head, rect(x, y, -half, half, -h, -h + tray, .8))
    if n == "games":
        a, t, r, (cx, cy), one, two, br = pick((12, 6.5, 4.3, (-6, 1.5), (4.5, 0), (7.5, 3), 1.55), (11, 6, 4, (-5, 1), (4, 0), (7, 3), 1.32))
        pad = cut(rect(x, y, -a, a, -t, t, r), ellipse(x, y, (0, -t - r * .15), a * .5, r, 0))
        cross = join(rect(x, y, cx - 3, cx + 3, cy - 1, cy + 1), rect(x, y, cx - 1, cx + 1, cy - 3, cy + 3))
        return cut(pad, cross, disc(x, y, one, br), disc(x, y, two, br))
    if n == "work":  # the seam is the line of the ledge: level, one step up, level
        a, top, bar, hw, g, lo, up, s = pick((10, 4, 2, 4, 2, -1.5, 2, 2), (8, 3, 1.5, 3.5, 1, -2, 2, 1.5), (7, 2, 1, 3, 1, -1, 1, .5))
        r, hr = pick((2, 1.5), (1.6, 1.2), (1.2, .9))
        handle = cut(rect(x, y, -hw, hw, h - top - 1.5, h, hr), rect(x, y, -hw + bar, hw - bar, h - top, h - bar, .2)); hi = lo + up; e = g * .35
        seam = poly(x, y, [(-99, lo), (-s, lo), (s, hi), (99, hi), (99, hi - g), (s + e, hi - g), (-s + e, lo - g), (-99, lo - g)])
        return cut(join(rect(x, y, -a, a, -h, h - top, r), handle), seam)
    if n == "study":
        a, t, b, g, cap, foot, w, tx, end = pick((14, 8, -2.5, 1.7, 7, -8, 1, 11, -6), (11, 6.5, -2, 1.3, 6, -6.5, .6, 8.5, -5), (9, 6, -1.5, 1.1, 5, -6, .5, 6.5, -5))
        mid = (t + b) / 2
        board = poly(x, y, [(-a, mid), (0, b), (a, mid), (0, t)], .6); low = g * np.hypot(1, (mid - b) / a)
        above = poly(x, y, [(-a, mid - low), (0, b - low), (a, mid - low), (a, 99), (-a, 99)])
        body = cut(join(rect(x, y, -cap, cap, foot + 2.5, mid), ellipse(x, y, (0, foot + 2.6), cap, 2.6, 0)), above)
        return join(board, body, rect(x, y, tx - w, tx + w, end, mid, .4))
    if n == "home":
        a, eaves, b, d, door, r, wr = pick((13, -.5, 8, 2, -3.5, 1, 1.4), (11, 0, 7, 2, -2, .8, 1.1), (9, 0, 5, 1, -2, .6, .8))
        walls = rect(x, y, -b, b, -h, eaves + 1, wr)
        return cut(join(poly(x, y, [(-a, eaves), (0, h + .2), (a, eaves)], r), walls), rect(x, y, -d, d, -99, door, .3))
    if n == "ideas":  # the wire inside only comes in from 64 pixels up
        r, neck, bands = pick((6.1, -3.5, [(3, -6.5, -4.5), (2, -8.5, -7.5)]), (5, -3, [(3, -5, -4), (2, -7, -6)])); cy = h - r
        taper = poly(x, y, [(-r * .86, cy - r * .5), (-3, neck + .8), (-3, neck), (3, neck), (3, neck + .8), (r * .86, cy - r * .5)], .2)
        return join(disc(x, y, (0, cy), r), taper, *[rect(x, y, -v, v, lo, hi, .4) for v, lo, hi in bands])
    if n == "private":
        a, t, r, ro, bar = pick((7, .5, 1.8, 5, 2.4), (6, 0, 1.5, 4, 2), (5, 1, 1.2, 4, 2))
        lock = join(rect(x, y, -a, a, -h, t, r), arch(x, y, (0, h - ro), ro - bar / 2, bar / 2, t - 1))
        if size == 32: return cut(lock, rect(x, y, -1, 1, -4, -1, .4))
        ky, kr, w, end = pick((-3.5, 1.6, .7, -6.5), (-3, 1.2, .5, -5.2)); return cut(lock, disc(x, y, (0, ky), kr), rect(x, y, -w, w, end, ky))

def mark(n, size, k=16):
    """How much of each pixel the mark covers, 0 to 1."""
    if n in ART.get(size, {}): return drawn(n, size)
    g = (np.arange(size * k) + .5) / k - size / 2; X, Y = np.meshgrid(g, -g)
    return np.clip(.5 - shape(n, size, X, Y) * k, 0, 1).reshape(size, k, size, k).mean((1, 3))

# ---------- folder and mark together ----------
K = 16                                                                # render pixels to one icon pixel
MORE = {48: 1, 40: 1.02, 32: 1.05, 24: 1.08, 20: 1.10, 16: 1.12}      # a little more colour as the icon shrinks
GLOW = {48: .40, 40: .36, 32: .20, 24: .08}                           # how much of the folder's light tints the top of a mark
SHADE = {48: .08, 40: .06, 32: .04}                                   # how dark the edge of the cut is, upper left
CALM = .77                                                            # at 16 and 20 the ledge keeps this much of its brightness

rgb = lambda h: np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255
linear = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
encoded = lambda v: np.where(v <= .0031308, v * 12.92, 1.055 * np.maximum(v, 1e-9) ** (1 / 2.4) - .055)
WEIGHTS = np.array([.2126, .7152, .0722]); brightness = lambda c: linear(c) @ WEIGHTS

def folders(im, n):
    """The empty folder of every colour, cut out of the render and averaged down: colour and cover."""
    a = np.asarray(im) / 255.; cell = n + 8
    for i, k in enumerate(COLOURS):
        x, y = (i % 4 * cell + 4) * K, (i // 4 * cell + 4) * K; t = a[y:y + n * K, x:x + n * K]; cover = t[..., 3:]
        mean = lambda v: v.reshape(n, K, n, K, -1).mean((1, 3)); c = mean(t[..., :3] * cover) / np.maximum(mean(cover), 1e-4)
        grey = (c * [.299, .587, .114]).sum(-1, keepdims=True); yield k, np.clip(grey + (c - grey) * MORE[n], 0, 1), mean(cover)

def calm(c, k):
    """Mute the ledge, so that the mark and not a white stripe is the brightest thing in a list of small icons."""
    glow, pale = map(rgb, COLOURS[k][2:]); soft = linear(pale * .5 + glow * .5); soft = encoded(soft * CALM * brightness(pale * .985) / (soft @ WEIGHTS))
    b = brightness(c); hi = np.percentile(b, 98); lo = min(brightness(glow) * 1.04, .92 * hi); w = np.clip((b - lo) / (hi - lo), 0, 1)[..., None]
    return c * (1 - w) + soft * w

def lay(c, cover, k, n):
    """The mark in the front panel: palest at its foot, a touch of the folder's light at its top."""
    glow, pale = map(rgb, COLOURS[k][2:]); rows = np.nonzero(cover.max(1) > .3)[0]; m = cover[..., None]
    t = np.clip((rows[-1] - np.arange(n)) / max(6, rows[-1] - rows[0]), 0, 1)[:, None, None] ** 1.6 * GLOW.get(n, 0); ink = (pale * (1 - t) + glow * t) * .985
    if n in SHADE:  # light comes from the upper left, over the edge of the cut
        above = np.pad(m, ((1, 0), (0, 0), (0, 0)))[:-1]; left = np.pad(m, ((0, 0), (1, 0), (0, 0)))[:, :-1]
        edge = np.clip(m - (.65 * above + .35 * left), 0, 1) * SHADE[n]; ink = ink * (1 - edge) - edge * .12
    return c * (1 - m) + ink * m

def icons(im, n):
    """All twenty icons at n pixels, from the render "small-n"."""
    empty = {k: (calm(c, k) if n <= 20 else c, a) for k, c, a in folders(im, n)}
    for name, k in ICONS.items():
        c, a = empty[k]; c = c if name in PLAIN else lay(c, mark(name, n), k, n)
        yield name, Image.fromarray((np.concatenate([c, a], -1) * 255 + .5).astype(np.uint8))
