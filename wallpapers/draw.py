"""Draws the wallpapers. Needs Blender 4.5 and Python with Pillow and numpy.

    python draw.py                        every picture, day and night, 3840x2160
    python draw.py ridge night            one of them
    python draw.py ridge --size 1280x720  a quick look

Blender is looked for in the BLENDER variable, on the PATH and in its usual folder.
A picture takes one to six minutes on a fast graphics card. Some scenes first work out their ground or sand, once; that is kept in scenes/cache, up to 400 MB each. Keep about 12 GB of memory free.
"""
import argparse, os, shutil, subprocess, sys, tempfile
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); SCENES = os.path.join(HERE, "scenes")

def blender():
    usual = os.path.join(os.environ.get("ProgramFiles", ""), "Blender Foundation", "Blender 4.5", "blender.exe"); chosen = os.environ.get("BLENDER")
    found = shutil.which(chosen) if chosen else shutil.which("blender") or shutil.which(usual)
    return found or sys.exit("Blender not found. Install Blender 4.5, or point the BLENDER variable at its program file.")

# a scene is NAME.py; NAME_something.py are its helpers, and NAME_make.py prepares its data before the first picture
names = sorted(f[:-3] for f in os.listdir(SCENES) if f.endswith(".py") and "_" not in f and f != "studio.py")
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("name", nargs="?", choices=names); p.add_argument("hour", nargs="?", choices=["day", "night"]); p.add_argument("--size", default="3840x2160"); p.add_argument("--samples"); p.add_argument("--out", default=HERE)
a = p.parse_args(); os.makedirs(a.out, exist_ok=True); program = blender(); bad = 0
for n in [a.name] if a.name else names:
    make = os.path.join(SCENES, n + "_make.py")
    if os.path.exists(make): subprocess.run([sys.executable, make], check=True)
    for h in [a.hour] if a.hour else ["day", "night"]:
        with tempfile.TemporaryDirectory() as t:
            png = os.path.join(t, "p.png"); c = [program, "-b", "--factory-startup", "-noaudio", "-P", os.path.join(SCENES, n + ".py"), "--", "--size", a.size, "--out", png] + (["--night"] if h == "night" else []) + (["--samples", a.samples] if a.samples else [])
            r = subprocess.run(c, capture_output=True, text=True, errors="replace")
            if not os.path.exists(png): bad = 1; print(f"{n} {h} failed:\n{(r.stdout + r.stderr)[-1500:]}", file=sys.stderr); continue
            f = os.path.join(a.out, f"{n}-{h}.jpg"); Image.open(png).convert("RGB").save(f, quality=93, subsampling=0, optimize=True); print(f, f"{os.path.getsize(f) / 1e6:.1f} MB", flush=True)
sys.exit(bad)
