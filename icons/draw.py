"""Draws the twenty folder icons and writes them as .ico files.

    python draw.py                 beside this program
    python draw.py --out folder    somewhere else

Needs Blender 4.5 and Python with Pillow and numpy. Blender is looked for in the BLENDER variable, on the PATH and in its usual folder.
It runs eight times without a window: about two minutes in all on a fast graphics card, much longer on the processor alone.
"""
import argparse, io, os, shutil, struct, subprocess, sys, tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); SOURCE = os.path.join(HERE, "source")
sys.dont_write_bytecode = True; sys.path.insert(0, SOURCE)  # no __pycache__ among the sources
import small
from colours import ICONS

SMALL, LARGE = (16, 20, 24, 32, 40, 48), (64, 96, 128, 256)

def blender():
    usual = os.path.join(os.environ.get("ProgramFiles", ""), "Blender Foundation", "Blender 4.5", "blender.exe"); chosen = os.environ.get("BLENDER")
    found = shutil.which(chosen) if chosen else shutil.which("blender") or shutil.which(usual)
    return found or sys.exit("Blender not found. Install Blender 4.5, or point the BLENDER variable at its program file.")

def render(program, what, folder):
    """One run of source/scene.py; see there for what it can draw."""
    png = os.path.join(folder, what + ".png")
    command = [program, "-b", "--factory-startup", "-noaudio", "-P", os.path.join(SOURCE, "scene.py"), "--", what, png]
    r = subprocess.run(command, capture_output=True, text=True, errors="replace")
    if not os.path.exists(png): sys.exit(f"{what} failed:\n{(r.stdout + r.stderr)[-2000:]}")
    print("rendered", what, flush=True); return Image.open(png).convert("RGBA")

def scaled(im, n):
    """Averaged down with the colour weighted by its cover, so that edges get no dark or light fringe."""
    a = np.asarray(im, np.float32) / 255; cover = a[..., 3]; mean = lambda c: np.asarray(Image.fromarray(c).resize((n, n), Image.BOX))
    A = mean(cover); C = np.stack([mean(a[..., i] * cover) for i in range(3)], -1) / np.maximum(A, 1e-5)[..., None]
    return Image.fromarray((np.clip(np.dstack([C, A]), 0, 1) * 255 + .5).astype(np.uint8))

def ico(frames):
    """An .ico file with one PNG for each size."""
    data = []
    for im in frames: b = io.BytesIO(); im.save(b, "PNG", optimize=True); data.append(b.getvalue())
    head = struct.pack("<HHH", 0, 1, len(frames)); at = 6 + 16 * len(frames)
    for im, d in zip(frames, data): head += struct.pack("<BBBBHHII", im.width % 256, im.height % 256, 0, 0, 1, 32, len(d), at); at += len(d)
    return head + b"".join(data)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--out", default=HERE)
    a = p.parse_args()
    program = blender(); os.makedirs(a.out, exist_ok=True); frames = {name: [] for name in ICONS}
    with tempfile.TemporaryDirectory() as t:
        for n in SMALL:
            for name, im in small.icons(render(program, f"small-{n}", t), n): frames[name].append(im)
        for half in (0, 1):  # ten icons to a render, in cells a quarter larger than the icon
            im = render(program, f"large-{half + 1}", t); cell = im.width // 5; n = cell * 4 // 5; edge = (cell - n) // 2
            for i, name in enumerate(list(ICONS)[half * 10:][:10]):
                x, y = i % 5 * cell + edge, i // 5 * cell + edge; one = im.crop((x, y, x + n, y + n)); frames[name] += [scaled(one, s) for s in LARGE]
    for name, f in frames.items():
        path = os.path.join(a.out, name + ".ico")
        with open(path, "wb") as o: o.write(ico(f))
        print(path)
