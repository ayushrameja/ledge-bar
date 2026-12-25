"""Outlines: the folder's corners, the pieces every mark is built from, and the twelve large marks.
Units of the large drawing: the folder is 2 wide and centred on x = 0, y points up."""
import numpy as np

m, M = np.minimum, np.maximum

# ---------- closed outlines, as arrays of points ----------
def rounded_poly(pts, radii, n=28, k=.62):
    """Polygon with soft corners, points anticlockwise. The curve eases in, which looks calmer than a plain arc."""
    pts = [np.array(p, float) for p in pts]; out = []
    for i, (p, r) in enumerate(zip(pts, radii)):
        da, db = pts[i - 1] - p, pts[(i + 1) % len(pts)] - p; la, lb = np.linalg.norm(da), np.linalg.norm(db); da /= la; db /= lb
        t = min(r / np.tan(np.arccos(np.clip(np.dot(da, db), -1, 1)) / 2) * 1.18, la * .5, lb * .5); s = p + da * t; e = p + db * t
        u = np.linspace(0, 1, n)[:, None]; c1 = s - da * t * k; c2 = e - db * t * k
        out.append((1 - u) ** 3 * s + 3 * (1 - u) ** 2 * u * c1 + 3 * (1 - u) * u * u * c2 + u ** 3 * e)
    return np.concatenate(out)

def even(l, d=.014):
    """The same outline with evenly spaced points."""
    c = np.vstack([l, l[:1]]); s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])
    keep = np.concatenate([[True], np.diff(s) > 1e-9]); c, s = c[keep], s[keep]
    t = np.linspace(0, s[-1], max(12, int(s[-1] / d)), endpoint=False)
    return np.stack([np.interp(t, s, c[:, 0]), np.interp(t, s, c[:, 1])], 1)

def area2(l):
    """Twice the signed area: positive when the points run anticlockwise."""
    x, y = l.T; return np.sum(x * np.roll(y, -1) - y * np.roll(x, -1))

def inset(l, d):
    """A smooth anticlockwise outline moved inwards by d."""
    t = np.roll(l, -1, 0) - np.roll(l, 1, 0); t /= np.linalg.norm(t, axis=1)[:, None]
    return l + np.stack([-t[:, 1], t[:, 0]], 1) * d

# ---------- pieces, as distance to their edge: negative inside ----------
def seg(X, Y, a, b, r):
    """A stroke from a to b with round ends, r = half its width."""
    a = np.array(a, float); d = np.array(b, float) - a; t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / d.dot(d), 0, 1)
    return np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]) - r

def box(X, Y, c, h, r):
    """Rounded box: centre, half its size, corner radius."""
    r = min(r, *h); qx = np.abs(X - c[0]) - h[0] + r; qy = np.abs(Y - c[1]) - h[1] + r
    return np.hypot(M(qx, 0), M(qy, 0)) + m(M(qx, qy), 0) - r

def rect(X, Y, x0, x1, y0, y1, r=.01): return box(X, Y, ((x0 + x1) / 2, (y0 + y1) / 2), (abs(x1 - x0) / 2, abs(y1 - y0) / 2), r)
def disc(X, Y, c, r): return np.hypot(X - c[0], Y - c[1]) - r

def ellipse(X, Y, c, rx, ry, rot):
    x = X - c[0]; y = Y - c[1]; cs, sn = np.cos(rot), np.sin(rot)
    return (np.hypot((x * cs + y * sn) / rx, (-x * sn + y * cs) / ry) - 1) * min(rx, ry)

def poly(X, Y, pts, r=0.):
    """Polygon with corners rounded by r; its straight sides stay where they are."""
    P = np.array(pts, float); P = P if area2(P) > 0 else P[::-1]
    if r:  # move every side inwards by r, let the sides meet again, then grow by r
        d = np.roll(P, -1, 0) - P; d /= np.linalg.norm(d, axis=1)[:, None]; n = np.stack([-d[:, 1], d[:, 0]], 1); Q = []
        for i in range(len(P)):
            a = P[i] + n[i - 1] * r; b = P[i] + n[i] * r
            Q.append(a + d[i - 1] * np.linalg.solve(np.stack([d[i - 1], -d[i]], 1), b - a)[0])
        P = np.array(Q)
    D = np.full(X.shape, 1e9); s = np.ones(X.shape)
    for i in range(len(P)):
        a, b = P[i], P[i - 1]; e = b - a; wx, wy = X - a[0], Y - a[1]; t = np.clip((wx * e[0] + wy * e[1]) / e.dot(e), 0, 1)
        D = m(D, (wx - e[0] * t) ** 2 + (wy - e[1] * t) ** 2)
        c1 = Y >= a[1]; c2 = Y < b[1]; c3 = e[0] * wy > e[1] * wx; s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(D) - r

def arch(X, Y, c, R, r, foot):
    """Upside-down U: a half circle of radius R round c, with legs down to y = foot."""
    ring = np.abs(np.hypot(X - c[0], Y - c[1]) - R) - r
    legs = m(seg(X, Y, (c[0] - R, c[1]), (c[0] - R, foot), r), seg(X, Y, (c[0] + R, c[1]), (c[0] + R, foot), r))
    return np.where(Y >= c[1], ring, legs)

def step(X, Y, x0, x1, y, rise, r, slope=.105):
    """The line of the ledge itself: level, up, level. It returns as the seam of the briefcase and the wire in the bulb."""
    lo, hi = y - rise / 2, y + rise / 2
    return join(seg(X, Y, (x0, lo), (-slope, lo), r), seg(X, Y, (-slope, lo), (slope, hi), r), seg(X, Y, (slope, hi), (x1, hi), r))

def join(*p): return np.minimum.reduce(p)
def melt(a, b, k):
    """Join two pieces with a soft hollow of width k between them."""
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def cut(d, *holes):
    for h in holes: d = M(d, -h)
    return d

# ---------- the twelve large marks ----------
MARKS = ["code", "music", "pictures", "videos", "documents", "downloads", "games", "work", "study", "home", "ideas", "private"]

def mark_sdf(n, X, Y, w=.063, g=.032):
    """w = half a stroke, g = half a gap or cut line. The same two numbers run through all twelve."""
    if n == "code":
        a = join(seg(X, Y, (-.30, .265), (-.565, 0), w), seg(X, Y, (-.565, 0), (-.30, -.265), w))
        b = join(seg(X, Y, (.30, .265), (.565, 0), w), seg(X, Y, (.565, 0), (.30, -.265), w))
        return join(a, b, seg(X, Y, (.088, .272), (-.088, -.272), w))
    if n == "music":
        X, Y = X / .97, Y / .97; a, b = -.165, .305
        heads = join(ellipse(X, Y, (a + w - .147, -.245), .150, .116, .32), ellipse(X, Y, (b + w - .147, -.175), .150, .116, .32))
        beam = poly(X, Y, [(a - w, .195), (b + w, .265), (b + w, .405), (a - w, .335)], .035)
        return join(beam, rect(X, Y, a - w, a + w, -.235, .28, .02), rect(X, Y, b - w, b + w, -.165, .33, .02), heads)
    if n == "pictures":  # two peaks on one foot, and the sun
        near = poly(X, Y, [(.25, -.335), (-.18, .295), (-.61, -.335)], .045); far = poly(X, Y, [(.61, -.335), (.295, .035), (-.05, -.335)], .04)
        return join(near, far, disc(X, Y, (.375, .235), .095))
    if n == "videos":
        body = cut(box(X, Y, (-.15, 0), (.335, .26), .09), poly(X, Y, [(-.245, -.125), (-.03, 0), (-.245, .125)], .024))
        return join(body, poly(X, Y, [(.185 + 2 * g, -.07), (.545, -.25), (.545, .25), (.185 + 2 * g, .07)], .04))
    if n == "documents":
        a, h, f = .285, .355, .215  # half width, half height, size of the folded corner
        page = cut(poly(X, Y, [(-a, -h), (a, -h), (a, h), (-a, h)], .05), rect(X, Y, a - f, 1, h - f, 1, .02))
        flap = poly(X, Y, [(a - f + 2 * g, h - .005), (a - f + 2 * g, h - f + 2 * g), (a - .005, h - f + 2 * g)], .018)
        return join(cut(page, seg(X, Y, (-.135, -.045), (.135, -.045), g), seg(X, Y, (-.135, -.195), (.135, -.195), g)), flap)
    if n == "downloads":
        w = w * 1.14; head = join(seg(X, Y, (-.225, .145), (0, -.08), w), seg(X, Y, (.225, .145), (0, -.08), w))
        return join(seg(X, Y, (0, .295), (0, -.05), w), head, seg(X, Y, (-.31, -.285), (.31, -.285), w))
    if n == "games":
        k = .95; X, Y, g = X / k, Y / k - .012, g / k
        grips = join(ellipse(X, Y, (-.375, -.11), .155, .21, -.25), ellipse(X, Y, (.375, -.11), .155, .21, .25))
        pad = melt(box(X, Y, (0, .055), (.46, .215), .2), grips, .12)
        cross = join(seg(X, Y, (-.335, .06), (-.125, .06), g), seg(X, Y, (-.23, .165), (-.23, -.045), g))
        return k * cut(pad, cross, disc(X, Y, (.165, .005), .05), disc(X, Y, (.295, .115), .05))
    if n == "work":
        handle = np.abs(box(X, Y, (0, .19), (.145, .12), .055)) - .046
        return cut(join(box(X, Y, (0, -.07), (.435, .265), .085), handle), step(X, Y, -.6, .6, -.055, .11, g))
    if n == "study":
        low = -2.35 * g  # the cap starts this far below the board
        board = poly(X, Y, [(-.59, .13), (0, -.10), (.59, .13), (0, .36)], .035)
        above = poly(X, Y, [(-.59, .13 + low), (0, -.10 + low), (.59, .13 + low), (.59, 1), (-.59, 1)])
        cap = m(cut(rect(X, Y, -.31, .31, -.19, .3, 0), above), M(ellipse(X, Y, (0, -.19), .31, .145, 0), Y + .185))
        return join(board, cap, seg(X, Y, (.462, .10), (.462, -.235), .036))
    if n == "home":
        roof = poly(X, Y, [(-.545, -.05), (0, .42), (.545, -.05)], .045)
        return cut(join(roof, rect(X, Y, -.335, .335, -.345, .05, .06)), rect(X, Y, -.095, .095, -.6, -.085, .05))
    if n == "ideas":  # round glass and neck, the ledge line as its wire, the base in two bands
        glass = cut(melt(disc(X, Y, (0, .098), .272), rect(X, Y, -.13, .13, -.19, 0, .03), .085), step(X, Y, -.122, .122, .092, .09, .027, .058))
        return join(glass, seg(X, Y, (-.096, -.250), (.096, -.250), .034), seg(X, Y, (-.046, -.328), (.046, -.328), .028))
    if n == "private":
        X, Y = X / .965, Y / .965; lock = join(box(X, Y, (0, -.165), (.30, .205), .075), arch(X, Y, (0, .135), .178, .057, 0))
        return cut(lock, disc(X, Y, (0, -.13), .056), seg(X, Y, (0, -.13), (0, -.225), .029))

def contours(D, x0, y0, d):
    """Marching squares: the closed outlines where the distance field D, sampled every d, is zero."""
    inside = D < 0; follow = {}
    def cross(j, i, flat):
        a = D[j, i]; t = a / (a - (D[j, i + 1] if flat else D[j + 1, i]))
        return (x0 + (i + t) * d, y0 + j * d) if flat else (x0 + i * d, y0 + (j + t) * d)
    corner = inside[:-1, :-1]; J, I = np.nonzero((corner != inside[:-1, 1:]) | (corner != inside[1:, :-1]) | (corner != inside[1:, 1:]))
    # which side of the square the outline enters and leaves by, for every pattern of inside corners
    T = {1: "LB", 2: "BR", 3: "LR", 4: "RT", 6: "BT", 7: "LT", 8: "TL", 9: "TB", 11: "TR", 12: "RL", 13: "RB", 14: "BL", 5: "LBRT", 10: "BRTL"}
    for j, i in zip(J, I):
        s = T[int(inside[j, i] + inside[j, i + 1] * 2 + inside[j + 1, i + 1] * 4 + inside[j + 1, i] * 8)]
        side = {"B": (j, i, 1), "T": (j + 1, i, 1), "L": (j, i, 0), "R": (j, i + 1, 0)}
        for k in range(0, len(s), 2): follow[side[s[k]]] = side[s[k + 1]]
    loops = []
    while follow:
        k = next(iter(follow)); loops.append([])
        while k in follow: loops[-1].append(cross(*k)); k = follow.pop(k)
    return [np.array(l) for l in loops if len(l) > 8]

def mark(n, at, d=.004):
    """The outlines of mark n, its middle moved to the point at."""
    g = np.arange(-.7, .7, d) + .0003; X, Y = np.meshgrid(g, g)
    return [l + np.array(at) for l in contours(mark_sdf(n, X, Y), g[0], g[0], d)]
