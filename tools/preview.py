"""Render an approximate preview clip of every preset by evaluating its node graph.
Small software stand-in for Fusion: good for browsing and layout checks, not pixel-exact."""
import math, multiprocessing as mp, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import presets
from fusion import Ref, Expr
from sim import Sim

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "previews")
W, H, FPS = 320, 180, 24
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32) + .5
LEN = {"Transitions": 26, "Effects": 60, "Titles": 100, "Generators": 60}


def scene(which):
    """Two simple landscapes standing in for the user's clips."""
    im = Image.new("RGB", (W * 2, H * 2)); d = ImageDraw.Draw(im)
    top, bot, sun, hills = (((38, 28, 84), (255, 140, 92), (255, 214, 130), [(94, 52, 110), (52, 32, 78)]) if which == "A"
                            else ((18, 92, 140), (150, 226, 220), (250, 250, 240), [(34, 130, 120), (14, 74, 84)]))
    for y in range(H * 2):
        f = y / (H * 2); d.line([(0, y), (W * 2, y)], fill=tuple(int(a + (b - a) * f) for a, b in zip(top, bot)))
    cx = 460 if which == "A" else 170
    d.ellipse([cx - 45, 80, cx + 45, 170], fill=sun)
    for i, c in enumerate(hills):
        d.polygon([(x, 230 + i * 50 + 34 * math.sin(x / (70 - i * 18) + i * 2 + (which == "B"))) for x in range(0, W * 2 + 1, 4)] + [(W * 2, H * 2), (0, H * 2)], fill=c)
    return solid4(np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255)


def solid4(rgb):
    return np.dstack([rgb, np.ones((H, W), np.float32)]).astype(np.float32)


def sample(img, x, y, edges=0):
    """Bilinear lookup at pixel coordinates; edges 0 canvas, 3 mirror."""
    x, y = x - .5, y - .5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[..., None], (y - y0)[..., None]

    def at(i, j):
        if edges == 3:
            i, j = i % (2 * W), j % (2 * H)
            return img[np.where(j < H, j, 2 * H - 1 - j), np.where(i < W, i, 2 * W - 1 - i)]
        ok = (i >= 0) & (i < W) & (j >= 0) & (j < H)
        return img[np.clip(j, 0, H - 1), np.clip(i, 0, W - 1)] * ok[..., None]
    return ((at(x0, y0) * (1 - fx) + at(x0 + 1, y0) * fx) * (1 - fy) + (at(x0, y0 + 1) * (1 - fx) + at(x0 + 1, y0 + 1) * fx) * fy).astype(np.float32)


def font(size, style):
    f = {"Bold": "segoeuib.ttf", "Light": "segoeuil.ttf"}.get(style, "segoeui.ttf")
    try: return ImageFont.truetype("C:/Windows/Fonts/" + f, max(int(size), 2))
    except OSError: return ImageFont.load_default(max(int(size), 2))


_lattice = np.random.default_rng(7).random((40, 64, 64)).astype(np.float32)


def fnoise(x, y, z):
    s = lambda v: v * v * (3 - 2 * v)
    xi, yi, zi = np.floor(x).astype(int), np.floor(y).astype(int), int(z)
    fx, fy, fz = s(x - xi), s(y - yi), s(z - zi)
    g = lambda k, j, i: _lattice[k % 40, (yi + j) % 64, (xi + i) % 64]
    p = lambda k: (g(k, 0, 0) * (1 - fx) + g(k, 0, 1) * fx) * (1 - fy) + (g(k, 1, 0) * (1 - fx) + g(k, 1, 1) * fx) * fy
    return p(zi) * (1 - fz) + p(zi + 1) * fz


class Render(Sim):
    def __init__(s, t, p, length, clips):
        super().__init__(t, p, length)
        s.ext = {op_src: c for op_src, c in zip(t.inputs, clips)}

    def g(s, n, k, default=0):
        i = s.t[n][1]
        return s.val(i[k]) if k in i else default

    def img(s, n, k):
        if (n, k) in s.ext: return s.ext[(n, k)]
        v = s.t[n][1].get(k)
        return s.node(v.op) if v else np.zeros((H, W, 4), np.float32)

    def node(s, n):
        ty = s.t[n][0]
        return getattr(s, "n_" + ty)(n)

    def masked(s, n, img, base=None):
        i = s.t[n][1]
        if "EffectMask" not in i: return img
        m = s.node(i["EffectMask"].op)[..., None]
        return img * m if base is None else base + (img - base) * m

    # -- generators
    def n_Background(s, n):
        a = s.g(n, "TopLeftAlpha", 1)
        c = np.array([s.g(n, "TopLeft" + k) * a for k in ("Red", "Green", "Blue")] + [a], np.float32)
        return s.masked(n, np.broadcast_to(c, (H, W, 4)).copy())

    def noise(s, n):
        i = s.t[n][1]; k = s.g(n, "XScale", 2) * 2
        cx, cy = s.g(n, "Center", (.5, .5))
        x, y = ((XX / W - cx) * k + 20), ((YY - H * (1 - cy)) / W * k + 20)
        v = fnoise(x, y, s.f * s.g(n, "SeetheRate") * 1.5)
        if s.g(n, "Discontinuous"): v = 1 - np.clip(np.abs((v * 7) % 1 - .5) * 9, 0, 1) if s.g(n, "Inverted") else (v * 7) % 1
        return np.clip((v - .5) * s.g(n, "Contrast", 1) + .5 + s.g(n, "Brightness"), 0, 1)

    def n_FastNoise(s, n):
        v = s.noise(n)[..., None]
        c = [np.array([s.g(n, f"Color{j}{k}", d) for k in ("Red", "Green", "Blue", "Alpha")], np.float32) for j, d in ((1, 0), (2, 1))]
        return (c[0] * (1 - v) + c[1] * v).astype(np.float32)

    def n_TextPlus(s, n):
        i, size = s.t[n][1], s.g(n, "Size") * W
        st, fol = i["StyledText"], None
        if isinstance(st, Ref): fol = st.op; st = s.t[fol][1]["Text"]
        K = 2; f = font(size * K, i["Style"]); sp = s.g(n, "CharacterSpacingClone", 1)
        adv = [f.getlength(c) * sp for c in st]; total = sum(adv)
        cx, cy = s.g(n, "Center", (.5, .5)); ox, oy = cx * W * K, (1 - cy) * H * K
        x = ox - (0 if i.get("HorizontalLeftCenterRight") == -1 else total / 2)
        layer = Image.new("RGBA", (W * K, H * K)); d = ImageDraw.Draw(layer)
        col = lambda sfx="1": tuple(int(255 * s.g(n, c + sfx, 1)) for c in ("Red", "Green", "Blue"))
        if i.get("Enabled2"):
            h = size * K; px, py = i["ExtendHorizontal2"] * h, i["ExtendVertical2"] * h
            box = [x - px, oy - .45 * h - py, x + total + px, oy + .45 * h + py]
            d.rounded_rectangle(box, i["Round2"] * (box[3] - box[1]) / 2, fill=col("2") + (255,))
        shown = round(len(st) * s.g(n, "End", 1)); N = len(st)
        for j, (c, a) in enumerate(zip(st, adv)):
            op, dx, dy, sx, sy = s.g(n, "Opacity1", 1), 0, 0, 1, 1
            if fol:
                order = {2: abs(j - (N - 1) / 2) * 2, 5: (j * 7919 + 3) % N}.get(s.g(fol, "Order"), j)
                keep = s.f; s.f = keep - s.g(fol, "Delay") * order / max(N - 1, 1)
                op = s.g(fol, "Opacity1", 1); dx, dy = s.g(fol, "CharacterOffset", (0, 0))
                sx, sy = s.g(fol, "CharacterSizeX", 1) * math.cos(math.radians(s.g(fol, "CharacterAngleY"))), s.g(fol, "CharacterSizeY", 1)
                s.f = keep
            if j < shown and op > 0 and c != " " and sx > .02 and sy > .02:
                g = Image.new("L", (int(a + size * K * .4), int(size * K * 1.6)))
                ImageDraw.Draw(g).text((g.width / 2, g.height / 2), c, font=f, fill=int(255 * min(op, 1)), anchor="mm")
                g = g.resize((max(int(g.width * sx), 1), max(int(g.height * sy), 1)))
                ink = Image.new("RGBA", g.size, col() + (0,)); ink.putalpha(g)
                layer.alpha_composite(ink, (max(int(x + a / 2 - g.width / 2 + dx * W * K), 0), max(int(oy - g.height / 2 - dy * W * K), 0))) \
                    if -g.height < oy - g.height / 2 - dy * W * K < H * K and x < W * K else None
            x += a
        r = np.asarray(layer.resize((W, H), Image.BOX), np.float32) / 255
        r = np.dstack([r[..., :3] * r[..., 3:], r[..., 3]])
        return s.masked(n, r)

    # -- masks
    def chain(s, n, m):
        i = s.t[n][1]
        if i.get("Invert"): m = 1 - m
        return np.maximum(m, s.node(i["EffectMask"].op)) if "EffectMask" in i else m

    def edge(s, n, sd):
        soft = max(s.g(n, "SoftEdge") * W, .5)
        if s.t[n][1].get("Solid") == 0: sd = np.abs(sd) - s.g(n, "BorderWidth") * W / 2
        return np.clip(.5 - sd / (2 * soft), 0, 1).astype(np.float32)

    def n_RectangleMask(s, n):
        cx, cy = s.g(n, "Center", (.5, .5)); hw, hh = s.g(n, "Width", .5) * W / 2, s.g(n, "Height", .5) * H / 2
        if hw < .1 or hh < .1: return s.chain(n, np.zeros((H, W), np.float32))
        r = s.g(n, "CornerRadius") * min(hw, hh)
        qx, qy = np.abs(XX - cx * W) - hw + r, np.abs(YY - (1 - cy) * H) - hh + r
        return s.chain(n, s.edge(n, np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r))

    def n_EllipseMask(s, n):
        cx, cy = s.g(n, "Center", (.5, .5)); a, b = s.g(n, "Width", .5) * W / 2, s.g(n, "Height", .5) * W / 2
        if a < .1 or b < .1: return s.chain(n, np.zeros((H, W), np.float32))
        return s.chain(n, s.edge(n, (np.hypot((XX - cx * W) / a, (YY - (1 - cy) * H) / b) - 1) * min(a, b)))

    # -- compositing
    def n_Merge(s, n):
        bg, fg = s.img(n, "Background"), s.img(n, "Foreground")
        r = np.dstack([1 - (1 - bg[..., :3]) * (1 - fg[..., :3]), np.maximum(bg[..., 3], fg[..., 3])]) if s.t[n][1].get("ApplyMode") == "Screen" \
            else fg + bg * (1 - fg[..., 3:])
        return s.masked(n, bg + (r - bg) * s.g(n, "Blend", 1), bg)

    def n_Dissolve(s, n):
        m = s.g(n, "Mix")
        return s.img(n, "Background") if m <= 0 else s.img(n, "Foreground") if m >= 1 else s.img(n, "Background") * (1 - m) + s.img(n, "Foreground") * m

    def n_KeyStretcher(s, n):
        i, keep = s.t[n][1], s.f
        a, b, e, L = i["StretchStart"], i["StretchEnd"], i["SourceEnd"], s.len - 1
        tail = L - (e - b)
        s.f = s.f if s.f < a else e - (L - s.f) if s.f > tail else a + (s.f - a) * (b - a) / (tail - a)
        r = s.img(n, "Keyframes"); s.f = keep
        return r

    # -- movement
    def warp(s, src, c=(.5, .5), sx=1, sy=1, ang=0, piv=(.5, .5), edges=0):
        if abs(sx) < .004 or abs(sy) < .004: return np.zeros((H, W, 4), np.float32)
        px, py = piv[0] * W, (1 - piv[1]) * H
        x, y = XX - px - (c[0] - .5) * W, YY - py + (c[1] - .5) * H
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        return sample(src, (x * ca - y * sa) / sx + px, (x * sa + y * ca) / sy + py, edges)

    def n_Transform(s, n):
        z = s.g(n, "Size", 1); one = s.g(n, "UseSizeAndAspect", 1)
        return s.warp(s.img(n, "Input"), s.g(n, "Center", (.5, .5)), z if one else s.g(n, "XSize", 1), z if one else s.g(n, "YSize", 1),
                      s.g(n, "Angle"), s.g(n, "Pivot", (.5, .5)), s.g(n, "Edges"))

    def n_CameraShake(s, n):
        q, k = s.f * s.g(n, "Speed"), 1
        w = lambda a, b: (math.sin(q * a) + math.sin(q * b + 1)) / 2
        return s.warp(s.img(n, "Input"), (.5 + w(.9, 1.7) * s.g(n, "XDeviation"), .5 + w(1.1, 2.1) * s.g(n, "YDeviation")),
                      ang=w(.7, 1.3) * s.g(n, "RotationDeviation") * 60, edges=3)

    def n_DirectionalBlur(s, n):
        src, ty, ln, ang = s.img(n, "Input"), s.g(n, "Type"), s.g(n, "Length"), s.g(n, "Angle")
        if abs(ln) < .003 and (ty != 1 or abs(ang) < .3): return src
        acc, K = 0, 14
        for q in np.linspace(-.5, .5, K):
            if ty == 2: acc = acc + sample(src, XX + q * ln * W * math.cos(math.radians(ang)), YY - q * ln * W * math.sin(math.radians(ang)), 3)
            elif ty == 3: acc = acc + s.warp(src, sx=1 + q * ln, sy=1 + q * ln, edges=3)
            else: acc = acc + s.warp(src, ang=q * ang, edges=3)
        return acc / K

    def n_Blur(s, n):
        r = s.g(n, "XBlurSize") * W / 1920
        src = s.img(n, "Input")
        if r < .1: return src
        im = Image.fromarray((np.clip(src, 0, 1) * 255).astype(np.uint8), "RGBa")
        return np.asarray(im.filter(ImageFilter.GaussianBlur(r)), np.float32) / 255

    def n_Displace(s, n):
        amt = s.g(n, "XRefraction")
        if amt < 1e-4: return s.img(n, "Input")
        v = s.noise(s.t[n][1]["Foreground"].op)
        return sample(s.img(n, "Input"), XX + (v - .5) * amt * W * 2, YY + (v - .5) * amt * W * 2, 3)


def frames(t):
    """(position, bypass) list: transitions get a little of each clip either side."""
    n = LEN[t.kind]
    body = [(i / (n - 1), None) for i in range(n)]
    return [(0, "A")] * 7 + body + [(1, "B")] * 9 if t.kind == "Transitions" else body


def picture(t, p, bypass, A, B):
    if bypass: return {"A": A, "B": B}[bypass][..., :3]
    r = Render(t, p, LEN[t.kind], (A, B)); img = r.node(t.output.op)
    under = np.array([.13, .13, .19], np.float32)
    if t.kind == "Titles": return np.clip(img[..., :3] + A[..., :3] * .55 * (1 - img[..., 3:]), 0, 1)
    return np.clip(img[..., :3] + under * (1 - img[..., 3:]), 0, 1)


def sound_for(t):
    """The sound pack file that suits a preset, or None."""
    n = t.name[3:]
    for key, s in (("Whip Left", "Whoosh/Whoosh Right To Left"), ("Whip Right", "Whoosh/Whoosh Left To Right"), ("Whip", "Whoosh/Whoosh Fast"),
                   ("Push", "Whoosh/Whoosh Soft"), ("Zoom Through", "Whoosh/Whoosh Deep"), ("Zoom Back", "Whoosh/Whoosh Deep"),
                   ("Pan", None), ("Slow Zoom", None), ("Spin", "Whoosh/Spin Whirr"), ("Colour Flash", "Click/Camera Shutter"),
                   ("Warm Leak", "Texture/Warm Glow"), ("Liquid", "Texture/Liquid"), ("Colour Panels", "Whoosh/Whoosh Double"),
                   ("Ring Reveal", "Whoosh/Whoosh Airy"), ("Blinds", "Interface/Slide"), ("Bounce", "Pop/Bounce"), ("Letter Pop", "Pop/Bubble"),
                   ("Pop", "Pop/Pop Soft"), ("Slide", "Interface/Slide"), ("Scale Down", "Impact/Impact Tight"), ("Typewriter", "Click/Typing Run"),
                   ("Letter Drop", "Pop/Bounce"), ("Letter", "Texture/Shimmer"), ("Label Tag", "Pop/Pop High"), ("Pill", "Pop/Pop High"),
                   ("Lower Third", "Interface/Slide"), ("Two Line", "Whoosh/Whoosh Soft"), ("Ring Burst", "Pop/Pop Deep")):
        if key in n: return s and s + ".wav"


def render(name):
    t = next(x for x in presets.ALL if x.name == name)
    A, B = scene("A"), scene("B"); fr = frames(t)
    os.makedirs(os.path.join(OUT, t.kind), exist_ok=True)
    out, snd = os.path.join(OUT, t.kind, t.name + ".mp4"), sound_for(t)
    if t.name.endswith(" Out"): snd = None
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-"]
    if snd: cmd += ["-itsoffset", "0.25" if t.kind == "Transitions" else "0", "-i", os.path.join(ROOT, "sfx", snd)]
    cmd += ["-threads", "1", "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if snd: cmd += ["-c:a", "aac", "-b:a", "128k"]
    data = b"".join((picture(t, p, by, A, B) * 255).astype(np.uint8).tobytes() for p, by in fr)
    subprocess.run(cmd + ["-t", f"{len(fr) / FPS:.3f}", out], input=data, check=True)
    return name


def main():
    names = [t.name for t in presets.ALL if not sys.argv[1:] or any(a.lower() in t.name.lower() for a in sys.argv[1:])]
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    with mp.Pool(max(1, min(6, (os.cpu_count() or 2) // 2))) as pool:
        for _ in pool.imap_unordered(render, names): pass
    print(len(names), "previews ->", OUT)


if __name__ == "__main__":
    main()
