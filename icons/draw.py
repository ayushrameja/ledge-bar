"""Draws the Ledge folder icons: every shape is made here.   python draw.py      needs pillow"""
import os, math
from PIL import Image, ImageDraw, ImageFilter
S = 1024; HERE = os.path.dirname(os.path.abspath(__file__))
def rgb(h): return tuple(int(h[i:i+2], 16) for i in (1, 3, 5))
def mix(a, b, t): return tuple(round(x * (1 - t) + y * t) for x, y in zip(a, b))
def fade(mask, top, bottom, y0, y1):
    g = Image.new("RGBA", (S, S)); d = ImageDraw.Draw(g)
    for y in range(S): d.line([(0, y), (S, y)], fill=mix(top, bottom, min(1, max(0, (y - y0) / (y1 - y0)))) + (255,))
    g.putalpha(mask); return g
def mask(f): m = Image.new("L", (S, S)); f(ImageDraw.Draw(m)); return m
def arch(d, x0, y0, x1, y1, f): # the pointed arch from the wallpapers
    w = x1 - x0; r = w * .72; cx = (x0 + x1) / 2; spring = y0 + math.sqrt(r * r - (r - w / 2) ** 2); p = []
    for i in range(41): a = i / 40 * math.acos((r - w / 2) / r); p.append((x0 + r - r * math.cos(a), spring - r * math.sin(a)))
    p += [(2 * cx - x, y) for x, y in reversed(p)]; d.polygon([(x0, y1)] + p + [(x1, y1)], fill=f)

def folder(col, glyph=None):
    c = rgb(col); light, dark = mix(c, (255, 255, 255), .32), mix(c, (20, 14, 40), .30); img = Image.new("RGBA", (S, S))
    back = mask(lambda d: (d.rounded_rectangle((72, 176, 952, 840), 84, 255), d.rounded_rectangle((72, 128, 470, 420), 84, 255), d.polygon([(400, 128), (452, 140), (520, 200), (520, 300), (400, 300)], 255)))
    img.alpha_composite(fade(back, dark, mix(dark, (0, 0, 0), .12), 128, 700)); paper = mask(lambda d: d.rounded_rectangle((140, 236, 884, 700), 52, 255)); img.alpha_composite(fade(paper, (255, 255, 255), mix(c, (255, 255, 255), .80), 236, 420))
    def front(d): d.rounded_rectangle((72, 330, 952, 896), 92, 255); arch(d, 392, 268, 632, 420, 0) if False else None
    m = mask(front); sh = Image.new("RGBA", (S, S), (10, 6, 30, 0)); sh.putalpha(m.filter(ImageFilter.GaussianBlur(26)).point(lambda v: int(v * .42))); clip = Image.new("RGBA", (S, S)); clip.paste(sh, (0, -14), back); img.alpha_composite(clip)
    img.alpha_composite(fade(m, light, c, 330, 860)); rim = mask(front); inner = Image.new("L", (S, S)); inner.paste(m, (0, 12)); rim.paste(0, (0, 0), inner); img.alpha_composite(fade(rim, mix(light, (255, 255, 255), .6), light, 330, 420))
    if glyph:
        g = mask(glyph); ink = mix(c, (16, 10, 34), .66); hi = Image.new("RGBA", (S, S), mix(light, (255, 255, 255), .45) + (0,)); hi.putalpha(Image.composite(g, Image.new("L", (S, S)), g).point(lambda v: int(v * .55))); img.alpha_composite(hi, (0, 8)); img.alpha_composite(fade(g, ink, ink, 0, 1))
    return img

L = lambda d, p, w=46: (d.line(p, 255, w, "curve"), [d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), 255) for x, y in (p[0], p[-1])])
def code(d): L(d, [(420, 510), (310, 615), (420, 720)]); L(d, [(604, 510), (714, 615), (604, 720)]); L(d, [(548, 490), (476, 740)], 40)
def music(d): d.ellipse((350, 660, 480, 770), 255); d.ellipse((570, 620, 700, 730), 255); L(d, [(458, 710), (458, 500), (678, 460), (678, 670)], 42); d.polygon([(458, 480), (678, 440), (678, 530), (458, 570)], 255)
def pictures(d): d.ellipse((330, 470, 430, 570), 255); d.polygon([(290, 770), (470, 580), (570, 690), (640, 620), (740, 770)], 255)
def videos(d): d.rounded_rectangle((300, 490, 620, 750), 56, 255); d.polygon([(645, 610), (750, 520), (750, 720), (645, 640)], 255)
def documents(d): [d.rounded_rectangle((330, y, x, y + 46), 23, 255) for y, x in ((490, 694), (580, 694), (670, 560), )]
def downloads(d): L(d, [(512, 470), (512, 680)]); L(d, [(410, 590), (512, 690), (614, 590)]); d.rounded_rectangle((360, 742, 664, 788), 23, 255)
def games(d): d.rounded_rectangle((290, 510, 734, 740), 110, 255); [d.rounded_rectangle(b, 12, 0) for b in ((372, 606, 472, 640), (405, 573, 439, 673))]; d.ellipse((560, 625, 612, 677), 0); d.ellipse((632, 570, 684, 622), 0)
def work(d): d.rounded_rectangle((420, 455, 604, 560), 40, 255); d.rounded_rectangle((458, 493, 566, 560), 16, 0); d.rounded_rectangle((290, 530, 734, 780), 48, 255); d.rectangle((290, 638, 734, 656), 0); d.rounded_rectangle((482, 612, 542, 688), 16, 255)
def study(d): d.polygon([(512, 470), (760, 580), (512, 690), (264, 580)], 255); d.polygon([(380, 660), (512, 720), (644, 660), (644, 740), (512, 800), (380, 740)], 255)
def home(d): arch(d, 370, 450, 654, 790, 255); arch(d, 450, 590, 574, 790, 0)
def ideas(d): d.ellipse((400, 450, 624, 674), 255); d.polygon([(440, 630), (584, 630), (560, 716), (464, 716)], 255); d.rounded_rectangle((458, 738, 566, 780), 20, 255)
def locked(d): d.rounded_rectangle((430, 450, 594, 640), 82, 255); d.rounded_rectangle((474, 494, 550, 640), 38, 0); d.rounded_rectangle((370, 580, 654, 790), 48, 255); d.ellipse((484, 650, 540, 706), 0)
PLAIN = dict(saffron="#f2a93b", coral="#f0694a", rose="#dc4f7d", plum="#8a4bb0", indigo="#4a63d3", teal="#1f9c98", leaf="#5da548", stone="#7d8798")
MARKED = dict(code=("#4a63d3", code), music=("#dc4f7d", music), pictures=("#1f9c98", pictures), videos=("#8a4bb0", videos), documents=("#f2a93b", documents), downloads=("#5da548", downloads), games=("#f0694a", games), work=("#7d8798", work), study=("#4a63d3", study), home=("#f0694a", home), ideas=("#f2a93b", ideas), private=("#7d8798", locked))
if __name__ == "__main__":
    all_ = {k: folder(v) for k, v in PLAIN.items()} | {k: folder(c, g) for k, (c, g) in MARKED.items()}
    for k, i in all_.items(): i.resize((256, 256), Image.LANCZOS).save(os.path.join(HERE, k + ".ico"), sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)], append_images=[i.resize((n, n), Image.LANCZOS) for n in (16, 20, 24, 32, 40, 48, 64, 128)])
    sheet = Image.new("RGB", (1240, 1020), (244, 246, 249)); sheet.paste((28, 28, 34), (0, 520, 1240, 1020))
    for j, i in enumerate(all_.values()): t = i.resize((180, 180), Image.LANCZOS); sheet.paste(t, (30 + j % 6 * 200, 20 + j // 6 * 250 if j < 12 else 540 + (j - 12) // 6 * 250), t); s = i.resize((32, 32), Image.LANCZOS); sheet.paste(s, (100 + j % 6 * 200, 205 + j // 6 * 250 if j < 12 else 725 + (j - 12) // 6 * 250), s)
    sheet.save(os.path.join(HERE, "..", "docs", "icons.png"))
