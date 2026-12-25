"""Draws every Ledge wallpaper from maths alone: no photos, no AI images, nothing borrowed.
   python draw.py [name] [--size 3840x2160] [--out folder]      needs numpy and pillow"""
import argparse, os
import numpy as np
from PIL import Image

def rgb(h): return np.array([int(h[i:i+2], 16) for i in (1, 3, 5)], np.float32) / 255
def mix(a, b, t): t = np.clip(t, 0, 1)[..., None]; return a * (1 - t) + b * t
def over(img, col, mask): return mix(img, col, mask.astype(np.float32) if mask.dtype == bool else mask)
def ramp(t, *cols):
    t = np.clip(t, 0, 1) * (len(cols) - 1); i = np.minimum(t.astype(int), len(cols) - 2); c = np.stack(cols); f = (t - i)[..., None]; return c[i] * (1 - f) + c[i + 1] * f
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def rnd(n, salt=0): v = np.sin(n * 127.1 + salt * 311.7) * 43758.5453; return v - np.floor(v)

# x runs 0 to the picture's width over its height, y runs 0 (top) to 1 (bottom).
def stepwell(x, y, w, night):
    """Flights of steps going down to water, as in the stepwells of Rajasthan."""
    lit, shade, wall, deep, water = [rgb(c) for c in (("#5f86b8", "#1d3158", "#101d3b", "#070d1f", "#ffb347") if night else ("#ffd9a0", "#c2552d", "#7a2a22", "#3a1320", "#1fa39a"))]
    img = np.broadcast_to(deep, x.shape + (3,)).copy(); top, h, cx = -.03, .205, w / 2; k = 0
    while h > .05:
        t = (y - top) / h; on = (t >= 0) & (t < 1); scale = h / .205; s = (x - cx) / (.34 * scale) + (.5 if k % 2 else 0); s = s - np.floor(s); N = 9
        step = np.floor(t * N); f = t * N - step; half = .5 * (step + 1) / N; d = np.abs(s - .5); flight = d < half; left = s < .5; depth = k / 7
        base = mix(np.broadcast_to(wall, x.shape + (3,)), deep, .25 + .55 * t + 0 * x)
        base = base * (1 - .35 * smooth(.16, 0, d - half)[..., None] * (s > .5)[..., None])
        face = np.where(left[..., None], lit, shade); tread = f < .34
        face = np.where(tread[..., None], mix(face, np.ones(3, np.float32), np.full(x.shape, .10 if night else .28)), face * (1 - .16 * f[..., None]))
        c = np.where(flight[..., None], face, base); c = np.where((t < .045)[..., None], mix(np.broadcast_to(lit, c.shape), shade, np.full(x.shape, .25)), c)
        c = mix(c, deep, np.full(x.shape, depth * .55)); img = np.where(on[..., None], c, img); top += h; h *= .80; k += 1
    pool = smooth(top - .002, top + .002, y); glow = np.exp(-((x - cx) / .62) ** 2) * np.exp(-np.clip(y - top, 0, 1) * 5)
    img = over(img, mix(np.broadcast_to(deep, img.shape), water, .12 + .88 * glow), pool); return over(img, lit, smooth(.0022, .0012, np.abs(y - top - .002)) * .9)

def saltpans(x, y, w, night):
    """Salt ponds from the air, each at a different stage of drying."""
    cols = np.stack([rgb(c) for c in (("#071022", "#0c2040", "#123a62", "#1c6484", "#2a3f86", "#4a2f78", "#8a3f84", "#f0a08c") if night else ("#0f5f6b", "#2b929a", "#8ed0c6", "#e4efe6", "#fbe6d8", "#f5b3a6", "#df5d72", "#7b2450"))])
    a = .22; u = (x - w / 2) * np.cos(a) + (y - .5) * np.sin(a) + 3; v = -(x - w / 2) * np.sin(a) + (y - .5) * np.cos(a) + 3
    u = u + .004 * np.sin(v * 9) ; cw = .40; col = np.floor(u / cw); edge = np.minimum(u - col * cw, (col + 1) * cw - u)
    hgt = .20 + .34 * rnd(col, 1); vv = v + rnd(col, 2); row = np.floor(vv / hgt); edge = np.minimum(edge, np.minimum(vv - row * hgt, (row + 1) * hgt - vv))
    split = rnd(col * 7 + row, 3) > .74; mid = np.abs(u - (col + .5) * cw); edge = np.where(split, np.minimum(edge, mid), edge); half = np.where(split, u > (col + .5) * cw, 0)
    drift = (u + v - 6) * .33 + .5 + .30 * (rnd(col * 13 + row * 3 + half * 5, 4) - .5) # neighbours share a colour family
    c = cols[np.clip(np.round(drift * 7), 0, 7).astype(int)]
    c = c * (1 + .10 * (rnd(col + row * 5 + half, 5) - .5)[..., None]); c = mix(c, np.ones(3, np.float32) * (.35 if night else 1), .22 * smooth(.05, .008, edge)); c = c * (.93 + .12 * (x / w))[..., None]
    ridge = rgb("#9fb4cc" if night else "#ffffff"); return over(over(c, rgb("#050b18" if night else "#5d2740"), .45 * smooth(.0095, .0045, edge)), ridge, smooth(.0046, .0036, edge))

def jaali(x, y, w, night):
    """A carved stone screen and one arch, with the light behind."""
    cx = w * .5; g = .092; px, py = (x - cx) / g, (y - .5) / g; fx, fy = px - np.round(px), py - np.round(py); a, b = np.abs(fx), np.abs(fy)
    star = np.minimum(np.maximum(a, b) - .27, (a + b) / np.sqrt(2) - .27); hx, hy = .5 - a, .5 - b; dia = (hx + hy) / np.sqrt(2) - .13; hole = np.minimum(star, dia) * g
    if night: sky = ramp(y * .9 + .05, rgb("#0c1440"), rgb("#2b2a78"), rgb("#8a4a9c"), rgb("#ff9a76")); stone, edgec, disc = rgb("#0a0c1c"), rgb("#6d63b8"), rgb("#fff3d6")
    else: sky = ramp(y * .95, rgb("#1c7fb0"), rgb("#7cc7cf"), rgb("#ffe0a3"), rgb("#ff9f5a")); stone, edgec, disc = rgb("#5a1f2b"), rgb("#ffc38a"), rgb("#fff8e6")
    r = np.hypot(x - cx, y - .55); sky = over(sky, disc, smooth(.1045, .1035, r)); sky = sky + (disc - sky) * (.42 * np.exp(-np.clip(r - .104, 0, 9) * 7))[..., None]
    hw, base = .30, .93; ax = np.abs(x - cx); spring = .57; R = .44
    arch = np.where(y > spring, ax - hw, np.hypot(ax + (R - hw), y - spring) - R); arch = np.maximum(arch, y - base)
    img = over(np.broadcast_to(stone, x.shape + (3,)).copy(), sky * .92, smooth(.0006, -.0006, hole)); bevel = smooth(.0052, .0008, hole) * (hole > 0); img = over(img, edgec, bevel * (.55 if night else .5) * np.exp(-r * 1.1))
    img = img * (1 - .45 * smooth(.35, 1.0, r))[..., None]; frame = smooth(.036, .0355, arch); img = over(img, stone * 1.25, frame); img = over(img, edgec, smooth(.0375, .0365, arch) * smooth(.0335, .0345, arch) * .8)
    img = over(img, sky, smooth(.0005, -.0005, arch)); return over(img, edgec, smooth(.0045, .0035, arch) * smooth(-.0002, .0008, arch))

def monsoon(x, y, w, night):
    """A low sun over the sea, seen through wet ribbed glass."""
    rib = w / 46; i = np.floor(x / rib); f = x / rib - i - .5; sx = (i + .5) * rib - f * rib * 3.4; sy = y + .010 * np.sin(i * 2.3) + .05 * f * f
    if night: a, b, c, sun, sea, foam = [rgb(k) for k in ("#04121c", "#0a3a48", "#13707a", "#ffd58a", "#031018", "#1b8f93")]
    else: a, b, c, sun, sea, foam = [rgb(k) for k in ("#0e5a58", "#4fae9d", "#f4d9a4", "#ff5b2e", "#0b3f45", "#f7b267")]
    hz = .66; img = ramp(sy / hz, a, b, c); d = np.hypot(sx - w * .62, sy - .47); img = img + (sun - img) * (.55 * np.exp(-np.clip(d - .2, 0, 9) * 6))[..., None]; img = over(img, sun, smooth(.202, .198, d))
    t = np.clip((sy - hz) / (1 - hz), 0, 1); water = mix(np.broadcast_to(foam, img.shape), sea, t ** .55); path = np.exp(-((sx - w * .62) / (.13 + .32 * t)) ** 2) * (.5 + .5 * np.sin(64 * t ** .6 + 5 * np.sin(sx * 13))) * (1 - .6 * t); water = water + (sun - water) * (.85 * path)[..., None]
    img = over(img, water, smooth(hz - .0015, hz + .0015, sy)); shade = 1 - .42 * smooth(.18, .5, f) + .16 * smooth(-.30, -.44, f); return img * shade[..., None]

def hills(x, y, w, night):
    """Folded ledges of land, each catching the light along its rim."""
    cols = [rgb(c) for c in (("#141033", "#251a5c", "#46278a", "#8a2f8f", "#d9486f", "#ff8a5c", "#1a0f2e") if night else ("#cfe9ee", "#8fd0cf", "#3fa7a3", "#157a7e", "#0d5560", "#f2b544", "#0a2f3c"))]
    img = ramp(y * 1.6, cols[0] * (.75 if night else 1), cols[0] * (1.6 if night else 1)); rim = rgb("#ffd9b0" if night else "#fffdf2")
    for i in range(6):
        c = cols[i + 1]; p = i * 1.7; line = .26 + i * .125 + .085 * np.sin(x * (1.9 + .23 * i) + p * 2.1) + .035 * np.sin(x * (4.1 - .3 * i) + p) - .10 * np.exp(-((x - w * (.18 + .15 * i)) / .30) ** 2); d = y - line
        img = img * (1 - (.16 if i == 0 and not night else .50) * np.exp(-np.clip(-d, 0, 9) * 26) * (d < 0))[..., None]; body = mix(np.broadcast_to(c * 1.12, img.shape), c * .52, smooth(0, .42, d)); img = over(img, body, smooth(-.0004, .0004, d)); img = over(img, rim, smooth(-.0004, .0004, d) * smooth(.0036, .0020, d) * (.35 + .65 * np.exp(-((x - w * (.18 + .15 * i)) / .38) ** 2)))
    return img

ALL = dict(stepwell=stepwell, saltpans=saltpans, jaali=jaali, monsoon=monsoon, hills=hills)
def draw(name, night, W, H, ss=2):
    out = np.empty((H, W, 3), np.uint8); w = W / H; g = np.random.default_rng(7); xs = (np.arange(W * ss, dtype=np.float32) + .5) / (H * ss)
    for r in range(0, H, 120): # in strips, so 4K needs little memory
        n = min(120, H - r); ys = (np.arange(r * ss, (r + n) * ss, dtype=np.float32) + .5) / (H * ss); x, y = np.meshgrid(xs, ys); c = np.clip(ALL[name](x, y, w, night), 0, 1).astype(np.float32)
        c = np.sqrt((c ** 2).reshape(n, ss, W, ss, 3).mean((1, 3))); out[r:r + n] = np.clip(c * 255 + g.uniform(-.8, .8, (n, W, 1)) + .5, 0, 255) # a breath of noise stops banding
    return Image.fromarray(out)

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("name", nargs="?"); p.add_argument("--size", default="3840x2160"); p.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__))); a = p.parse_args(); W, H = map(int, a.size.split("x")); os.makedirs(a.out, exist_ok=True)
    for n in [a.name] if a.name else ALL:
        for night in (False, True): draw(n, night, W, H).save(os.path.join(a.out, f"{n}-{'night' if night else 'day'}.jpg"), quality=93, subsampling=0)
