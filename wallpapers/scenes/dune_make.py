"""Works out the sand for dune.py, once: the wind ripples and the veil that blows off the crest. All of it comes from code and chance, nothing is loaded. numpy only, about a quarter of a minute.

The result is scenes/cache/dune.npz. If it is there already, nothing happens.
"""
import os
import numpy as np
from dune_shape import crest, ease, in_picture

HERE = os.path.dirname(os.path.abspath(__file__)); FILE = os.path.join(HERE, "cache", "dune.npz")
VEIL = (700, 0, 1320, 420)  # the part of the 1280x720 picture that the veil covers: left, top, right, bottom

def ripples(n=1536, cells=96, seed=4):
    """Wind ripples as a square that repeats, 96 ripples wide. They organise themselves: waves of one length grow, waves across the wind heal, and what is left runs long, forks and ends as it does in sand.
    Complex numbers: the angle tells where on a ripple a point lies, the size how strong the ripple is there."""
    r = np.random.default_rng(seed); fft, back = np.fft.fft2, np.fft.ifft2; k = np.fft.fftfreq(n) * n / cells; kx, ky = np.meshgrid(k, k); k2 = kx ** 2 + ky ** 2; turn = np.arctan2(ky, np.abs(kx) + 1e-9)
    u = back(fft(r.normal(size=(n, n))) * np.exp(-((np.sqrt(k2) - 1) / .18) ** 2 / 2 - (turn / .31) ** 2 / 2)).real; u *= .45 / u.std()  # chance, but already of about the right length and direction
    grow = .35 - (1 - k2) ** 2 - .65 * ky ** 2 * np.minimum(k2, 4)
    for _ in range(50): u = np.clip(u, -1.2, 1.2); u = back(fft(u - .5 * u ** 3) / (1 - .5 * grow)).real
    z = back(fft(u) * np.where(kx > 0, 2., 0.) * np.exp(-(np.maximum(np.sqrt(k2) - 1.9, 0) / .4) ** 2)); return (z / np.median(np.abs(z))).astype(np.complex64)

def veil(grains=7_000_000, fine=3, pad=150, seed=5):
    """The blown sand as it stands in the picture, rows from the top: 0 is clear air, 1 is dense, a few spots right at the crest go beyond that. Every grain leaves the crest behind the summit and is carried off level while the crest falls away below it, so the veil always rests on the sand.
    Lengths are points of the 1280x720 picture; the map has fine dots for each of them, and a border of pad dots that is cut off at the end."""
    r = np.random.default_rng(seed); left, top, right, bottom = VEIL; high, wide = (bottom - top) * fine, (right - left) * fine; shape = high + 2 * pad, wide + 2 * pad
    fx, fy = np.fft.rfftfreq(shape[1])[None, :], np.fft.fftfreq(shape[0])[:, None]
    def blur(a, sx, sy): return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * np.pi ** 2 * ((sx * fx) ** 2 + (sy * fy) ** 2)), s=shape).astype(np.float32)
    def clouds(sx, sy): v = blur(r.normal(size=shape).astype(np.float32), sx * fine, sy * fine); return v / v.std()
    # the crest behind the summit, as a line in the picture
    y = np.linspace(24., 75, 4000); (x, z), _ = crest(y); line = in_picture(x, y, z); order = np.argsort(line[0]); height = lambda a: np.interp(a, line[0][order], line[1][order]); summit = line[0].min()
    # gusts of every width along it, unevenly spaced, each with its own strength and reach
    along = np.arange(0, 520, .25); gust, reach = np.zeros_like(along), np.zeros_like(along); c = 0.
    while c < 520: w = np.exp(r.uniform(np.log(2.2), np.log(19))); c += w * r.uniform(.5, 2.6); g = np.exp(-((along - c) / w) ** 2); gust += g * r.uniform(.25, 1.) ** 1.5; reach += g * r.normal(0, .55)
    # where each grain leaves, how far it has got, how much it has climbed, how high above the others it flies
    share = np.cumsum((.5 + gust) * (.25 + .75 * ease(along / 26)) * np.exp(-(along / 165) ** 1.6)); start = np.interp(r.random(grains), share / share[-1], along).astype(np.float32)
    gone = (92 * np.exp(np.interp(start, along, reach)) * r.exponential(1., grains)).astype(np.float32); climb = .085 * gone * np.exp(-gone / 420); spread = (.35 + .15 * gone ** .86) * np.clip(start / 14 + gone / 60, .1, 1)
    x = summit + start + gone; y = height(summit + start) + .85 - climb - spread * (r.gamma(1.5, .7, grains) - .45 * np.clip(gone / 80, 0, 1))
    # eddies, large and small, take hold of it on the way
    row, column = (np.clip(((v - a) * fine).astype(int) + pad, 0, n - 1) for v, a, n in ((y, top, shape[0]), (x, left, shape[1]))); eddy = sum(size * clouds(sx, sy)[row, column] for size, sx, sy in ((5.2, 58, 15), (2.6, 15, 5), (1., 6, 2.2)))
    y = y + (1 - np.exp(-(gone / 75) ** 1.3)) * eddy; del row, column, eddy, climb, spread
    # a grain draws a short line along the wind, longer and softer the further it has gone
    out = np.zeros(shape, np.float32); far = (0, 5, 14, 34, 80, 170, np.inf)
    for a, b, sx, sy in zip(far, far[1:], (2.5, 5, 9, 15, 22, 32), (.9, 1.2, 1.9, 3.4, 6.5, 13.)):
        m = (gone >= a) & (gone < b); dots = np.histogram2d((y[m] - top) * fine, (x[m] - left) * fine + 1.3 * sx, shape, ((-pad, high + pad), (-pad, wide + pad)))[0]; out += blur(dots.astype(np.float32), sx, sy)
    out *= 1 + .06 * (clouds(2.6, .42) + .8 * clouds(1.1, .28)); out = np.maximum(out[pad:-pad, pad:-pad], 0) * np.clip(np.arange(high)[:, None] / 60, 0, 1)  # a little grain; nothing touches the top of the picture
    return (out / np.quantile(out[out > out.max() * .01], .97)).astype(np.float16)

if __name__ == "__main__" and not os.path.exists(FILE):
    print("Working out the sand of the dune, once. This takes about a quarter of a minute.", flush=True); os.makedirs(os.path.dirname(FILE), exist_ok=True)
    part = FILE[:-4] + ".part.npz"; np.savez(part, ripples=ripples(), veil=veil()); os.replace(part, FILE)  # so a run that is stopped leaves no half file
