"""The lens of the dune picture and the line of the crest: dune.py builds the dune on it, dune_make.py lets the sand blow off it. numpy only.

The crest is drawn by hand in the picture, as points of a 1280x720 frame, and then set into the ground at a chosen depth. So the composition is exact, however big the picture is drawn.
Units are metres, z is up and y runs away from the viewer.
"""
import numpy as np

EYE, TARGET, LENS = (5.6, -8, 14.4), (-6.3, 14, 8.4), 65.
FOCAL = LENS / 36 * 1280  # the same lens in picture points
# the crest as (across, down, depth). NEAR climbs from the lower right to the summit, FAR falls away behind it. NEAR leaves through the right side, so the strip along the bottom is all one sand
NEAR = [(1700, 778, 2.6), (1480, 722, 3.7), (1280, 660, 5.1), (1090, 574, 7.3), (935, 446, 10.3), (846, 318, 13.4), (808, 222, 16.7), (782, 142, 20.3), (752, 78, 24.)]
FAR = [(752, 78, 24.), (850, 118, 28.5), (985, 160, 34.), (1140, 196, 41.), (1300, 224, 49.), (1700, 270, 66.)]

def ease(v):
    """0 below 0, 1 above 1, and a smooth way between them."""
    v = np.clip(v, 0, 1); return v * v * (3 - 2 * v)

def curve(a, b):
    """One smooth line through the points (a, b), a cubic spline that goes on straight beyond its ends. Returns b as a function of a."""
    a, b = np.asarray(a, float), np.asarray(b, float); n = len(a); h = np.diff(a); s = np.diff(b) / h; A = np.eye(n); r = np.zeros(n)
    for i in range(1, n - 1): A[i, i-1:i+2] = h[i-1], 2 * (h[i-1] + h[i]), h[i]; r[i] = 6 * (s[i] - s[i-1])
    m = np.linalg.solve(A, r); start = s - h * (2 * m[:-1] + m[1:]) / 6; end = s[-1] + h[-1] * (m[-2] + 2 * m[-1]) / 6  # how much it bends at each point, how steeply it leaves each point and the last one
    def line(x):
        x = np.asarray(x, float); i = np.clip(np.searchsorted(a, x, side="right") - 1, 0, n - 2); t = np.clip(x, a[0], a[-1]) - a[i]
        return b[i] + start[i] * t + m[i] / 2 * t ** 2 + (m[i+1] - m[i]) / (6 * h[i]) * t ** 3 + np.minimum(x - a[0], 0) * start[0] + np.maximum(x - a[-1], 0) * end
    return line

def view():
    """Where the lens is, and its three directions: forward, right, up."""
    eye = np.array(EYE, float); f = np.array(TARGET) - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); return eye, f, r, np.cross(r, f)
def in_picture(x, y, z):
    """World points to picture points."""
    eye, *axes = view(); depth, right, up = (sum((p - e) * a for p, e, a in zip((x, y, z), eye, axis)) for axis in axes); return 640 + FOCAL * right / depth, 360 - FOCAL * up / depth
def in_world(across, down, y):
    """The place that is seen at a picture point and lies y metres deep."""
    eye, f, r, u = view(); ray = f + (across - 640) / FOCAL * r - (down - 360) / FOCAL * u; return eye + (y - eye[1]) / ray[1] * ray

def crest(y):
    """The crest at each depth y. Gives two pairs (x, height): the sharp line itself, and the same line with its turn at the summit rounded off, which the ground follows further away from the crest."""
    fine = np.arange(-20., 440., .02); near, far = (np.array([(p[2], *in_world(*p)[[0, 2]]) for p in points]).T for points in (NEAR, FAR)); pairs = []
    def blur(v, metres): r = int(4 * metres / .02); w = np.exp(-(np.arange(-r, r + 1) * .02 / metres) ** 2 / 2); return np.convolve(np.pad(v, r, mode="edge"), w / w.sum(), "valid")
    x, z = (np.where(fine < near[0, -1], curve(near[0], near[i])(fine), curve(far[0], far[i])(np.minimum(fine, 90))) for i in (1, 2)); z = np.maximum(z, .4)
    for metres in (.16, 2.2): pairs.append([np.interp(y, fine, blur(v, metres)) for v in (x, z)])
    return pairs
