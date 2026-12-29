"""Build dist/ZothMotion.drfx.  Needs: pip install pillow"""
import math, os, shutil, zipfile
from PIL import Image, ImageDraw, ImageFont
import presets

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST, SRC = os.path.join(ROOT, "dist"), os.path.join(ROOT, "dist", "templates")
rgb = lambda c: tuple(round(v * 255) for v in c)
INK, ACC, SEC, WHT = map(rgb, (presets.INK, presets.ACCENT, presets.SECOND, presets.WHITE))
W, H, S = 104, 58, 4


def font(size):
    for f in ("C:/Windows/Fonts/segoeuib.ttf", "/System/Library/Fonts/Helvetica.ttc", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size * S)
        except OSError:
            pass
    return ImageFont.load_default()


def icon(t):
    im = Image.new("RGB", (W * S, H * S), INK)
    d = ImageDraw.Draw(im)
    R = lambda x0, y0, x1, y1, c, r=0, **k: d.rounded_rectangle([v * S for v in (x0, y0, x1, y1)], r * S, fill=c, **k)
    P = lambda pts, c: d.polygon([(x * S, y * S) for x, y in pts], fill=c)
    O = lambda r, c, w=None: d.ellipse([(52 - r) * S, (29 - r) * S, (52 + r) * S, (29 + r) * S],
                                       **({"outline": c, "width": w * S} if w else {"fill": c}))
    T = lambda s, z, c=WHT, x=52, y=28: d.text((x * S, y * S), s, font=font(z), fill=c, anchor="mm")

    def arrow(dx, dy, c=WHT, cx=52, cy=29):
        a = math.atan2(-dy, dx)
        P([(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a))
           for x, y in ((14, 0), (0, -12), (0, -4), (-14, -4), (-14, 4), (0, 4), (0, 12))], c)

    def turn(sign):
        d.arc([38 * S, 15 * S, 66 * S, 43 * S], 180, 450, fill=WHT, width=4 * S)
        if sign < 0: P([(54, 34), (54, 48), (44, 41)], WHT)
        else: P([(33, 28), (47, 28), (40, 39)], WHT)
    k, a = t.icon[0], t.icon[1:]
    if t.kind == "Transitions":
        R(0, 0, 52, 58, ACC), R(52, 0, 104, 58, SEC)
        if k == "slide":
            if "Whip" in t.name:
                for i in (8, 20, 38, 50):
                    R(*((14, i - 1, 90, i + 1) if a[0] else (i * 104 / 58 - 1, 6, i * 104 / 58 + 1, 52)), WHT)
            arrow(*a)
        elif k == "panel": R(30, 0, 74, 58, INK), arrow(*a)
        elif k == "zoom": [O(r, WHT, 3) for r in ((8, 16, 25) if a[0] else (12, 22))]
        elif k == "spin": O(20, INK), turn(a[0])
        elif k == "flash": P([(52, 2), (58, 23), (84, 29), (58, 35), (52, 56), (46, 35), (20, 29), (46, 23)], WHT)
        elif k == "leak": [O(26 - i * 6, (255, 110 + i * 35, 40 + i * 30)) for i in range(4)]
        elif k == "liquid": P([(x, 29 + 9 * math.sin(x / 8)) for x in range(105)] + [(104, 58), (0, 58)], INK)
        elif k == "iris": O(24, WHT), O(18, SEC)
        elif k == "bars":
            for i in range(6):
                n = 14 - i * 2
                R(*((i * 17.4, 0, i * 17.4 + n, 58) if a[0] else (0, i * 9.7, 104, i * 9.7 + n * .55)), INK)
    elif k == "title":
        s = a[0]
        if s in ("lower", "plate", "under"):
            if s == "plate": R(10, 24, 80, 50, (45, 45, 62))
            if s == "under": R(12, 49, 80, 52, ACC)
            else: R(10, 24, 13, 50, ACC)
            R(18, 29, 66, 35, WHT), R(18, 40, 50, 43, SEC)
        elif s in ("box", "pill"): R(18, 17, 86, 41, ACC, 12 if s == "pill" else 3), T("Text", 13)
        elif s == "lines": T("LINE", 16, y=21), T("second line", 9, SEC, y=42)
        elif s == "type": T("type|", 18)
        elif s == "wide": T("W I D E", 13)
        else:
            for i, c in enumerate("Text"):
                o = {"rise": 6 - i * -4, "drop": -i * 4, "pop": 0, "flip": 0, "fade": 0}[s]
                shade = tuple(int(v * (1 - .22 * i)) for v in WHT) if s != "pop" else WHT
                T(c, 24 - (i * 4 if s == "pop" else 0), ACC if i == 3 and s == "flip" else shade, 28 + i * 16, 28 + (o - 6 if s == "rise" else o))
    elif k == "gen":
        if a[0] == "drift":
            for x in range(W):
                f = .5 + .5 * math.sin(x / 22)
                R(x, 0, x + 1, 58, tuple(int(p + (q - p) * f) for p, q in zip((26, 20, 77), ACC)))
        elif a[0] == "contour": [O(r, SEC, 1) for r in range(6, 70, 8)]
        elif a[0] == "ring": O(21, ACC, 5)
        else: R(18, 27, 86, 31, ACC, 2)
    else:
        mode = a[0]
        R(24, 12, 80, 46, SEC, 9 if k == "card" else 2)
        if k in ("left", "right", "up", "down"): arrow(*{"left": (-1, 0), "right": (1, 0), "up": (0, 1), "down": (0, -1)}[k])
        elif k in ("pan", "panzoom"):
            R(24, 12, 80, 46, INK), R(14, 6, 90, 52, SEC, 2), R(30, 15, 74, 43, (24, 120, 112), 2)
            arrow(*a[1:])
            if k == "panzoom": T("+", 13, ACC, 82, 13)
        elif k == "fade": [R(24 + i * 7, 12, 31 + i * 7, 46, tuple(int(p + (q - p) * i / 8) for p, q in zip(INK, SEC))) for i in range(8)]
        elif k in ("pop", "zoom"): R(38, 20, 66, 38, WHT, 2)
        elif k == "spin": turn(-1)
        elif k == "flip": R(48, 8, 56, 50, WHT)
        elif k == "blur": [O(r, tuple(int(p + (q - p) * (1 - r / 18)) for p, q in zip(SEC, WHT))) for r in (16, 12, 8, 4)]
        elif k == "shake": R(29, 9, 85, 43, WHT, 2), R(24, 14, 78, 47, ACC, 2)
        elif k == "vignette": R(24, 12, 80, 46, INK), O(16, SEC)
        if mode != "Loop":
            R(0, 48, 104, 58, INK), T(mode.upper(), 8, ACC, y=52)
    return im.resize((W, H), Image.LANCZOS)


def main():
    shutil.rmtree(SRC, ignore_errors=True)
    for t in presets.ALL:
        d = os.path.join(SRC, "Edit", t.kind, "Zoth Motion")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, t.name + ".setting"), "w", encoding="utf-8", newline="\n") as f:
            f.write(t.render())
        icon(t).save(os.path.join(d, t.name + ".png"))
    out = os.path.join(DIST, "ZothMotion.drfx")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in sorted(os.walk(SRC)):
            for f in sorted(files):
                p = os.path.join(base, f)
                z.write(p, os.path.relpath(p, SRC).replace(os.sep, "/"))
    print(len(presets.ALL), "templates ->", out)


if __name__ == "__main__":
    main()
