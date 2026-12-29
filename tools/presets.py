"""Zoth Motion preset definitions. Edit here, then run build.py."""
from fusion import Template, Id, Ref, Expr, keyframes

INK, ACCENT, SECOND, WHITE = (.07, .07, .11), (1, .33, .24), (.18, .85, .78), (1, 1, 1)
ALL = []


def new(name, kind, icon):
    t = Template(name, kind)
    t.icon = icon
    ALL.append(t)
    return t


def solid(t, name, rgb=(0, 0, 0), a=1, **kw):
    return t.tool(name, "Background", {"UseFrameFormatSettings": 1, "TopLeftRed": rgb[0], "TopLeftGreen": rgb[1],
                                       "TopLeftBlue": rgb[2], "TopLeftAlpha": a}, **kw)


def over(t, name, bg, fg, **kw):
    return t.tool(name, "Merge", {"Background": bg, "Foreground": fg}, **kw)


# ===================================================================== transitions
PEAK = [(0, 0), (.5, 1), (1, 0)]
CUT = [(0, 0), (.495, 0), (.505, 1), (1, 1)]


def cut(t, a, b):
    return t.tool("Cut", "Dissolve", Operation=Id("DFTDissolve"), Background=a, Foreground=b, Mix=t.shape("CutTime", CUT))


def slide(name, dx, dy, dist, blur, ease):
    """Both clips travel dist frames in one move; the cut hides at peak speed."""
    t = new(name, "Transitions", ("slide", dx, dy))
    sign = dx or dy
    out = t.ease("MoveOut", ease, ease, scale=sign * dist, offset=.5)
    inn = t.ease("MoveIn", ease, ease, scale=Expr("-MoveOut.Scale"), offset=.5, invert=True)
    pos = lambda n, v: t.xy(n, v if dx else .5, v if dy else .5)
    # whole-frame pushes keep both clips on screen; whips mirror the edges and cut
    whip = dist > 1
    a = t.tool("OutMove", "Transform", Center=pos("OutPath", out), Edges=3 if whip else 0)
    b = t.tool("InMove", "Transform", Center=pos("InPath", inn), Edges=3 if whip else 0)
    j = cut(t, a, b) if whip else over(t, "Join", a, b)
    t.tool("Streak", "DirectionalBlur", Input=j, Type=2, Angle=0 if dx else 90,
           Length=t.shape("StreakAmount", PEAK, scale=blur))
    t.image("OutMove", "Input"), t.image("InMove", "Input")
    if whip:
        t.ctl("Distance", "MoveOut", "Scale", sign * dist, -4, 4)
    t.ctl("Motion Blur", "StreakAmount", "Scale", blur, 0, .5)
    t.ctl("Ease In", "MoveOut", "EaseIn")
    t.ctl("Ease Out", "MoveOut", "EaseOut")


for d, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, 1), ("Down", 0, -1)):
    slide(f"ZM Push {d}", dx, dy, 1, .04, "Quint")
for d, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, 1), ("Down", 0, -1)):
    slide(f"ZM Whip {d}", dx, dy, 2, .25, "Quart")


def zoom(name, into):
    t = new(name, "Transitions", ("zoom", into))
    grow, shrink = 2, -.6
    a = t.tool("OutMove", "Transform", Edges=3, Size=t.ease("ZoomOut", "Quart", "Quart", scale=grow if into else shrink, offset=1))
    b = t.tool("InMove", "Transform", Edges=3, Size=t.ease("ZoomIn", "Quart", "Quart", scale=shrink if into else grow, offset=1, invert=True))
    t.tool("Streak", "DirectionalBlur", Input=cut(t, a, b), Type=3, Length=t.shape("StreakAmount", PEAK, scale=.15))
    t.image("OutMove", "Input"), t.image("InMove", "Input")
    t.ctl("First Clip Zoom", "ZoomOut", "Scale", grow if into else shrink, -.8, 4)
    t.ctl("Second Clip Zoom", "ZoomIn", "Scale", shrink if into else grow, -.8, 4)
    t.ctl("Zoom Blur", "StreakAmount", "Scale", .15, 0, .5)


zoom("ZM Zoom Through", True)
zoom("ZM Zoom Back", False)


def spin(name, sign):
    t = new(name, "Transitions", ("spin", sign))
    size = t.shape("Punch", PEAK, scale=.4, offset=1)
    a = t.tool("OutMove", "Transform", Edges=3, Size=size, Angle=t.ease("Turn", "Quart", "Quart", scale=180 * sign))
    b = t.tool("InMove", "Transform", Edges=3, Size=size,
               Angle=t.ease("TurnIn", "Quart", "Quart", scale=Expr("-Turn.Scale"), invert=True))
    t.tool("Streak", "DirectionalBlur", Input=cut(t, a, b), Type=1, Length=0, Angle=t.shape("StreakAmount", PEAK, scale=18))
    t.image("OutMove", "Input"), t.image("InMove", "Input")
    t.ctl("Rotation", "Turn", "Scale", 180 * sign, -360, 360)
    t.ctl("Zoom Punch", "Punch", "Scale", .4, 0, 2)
    t.ctl("Spin Blur", "StreakAmount", "Scale", 18, 0, 60)


spin("ZM Spin Clockwise", -1)
spin("ZM Spin Counter", 1)


def flash():
    t = new("ZM Colour Flash", "Transitions", ("flash",))
    c = t.tool("Cut", "Dissolve", Operation=Id("DFTDissolve"), Mix=t.shape("CutTime", [(0, 0), (.4, 0), (.6, 1), (1, 1)]))
    f = solid(t, "Flash", WHITE)
    over(t, "Join", c, f, Blend=t.shape("Pulse", [(0, 0), (.35, .55), (.5, 1), (.65, .55), (1, 0)]))
    t.image("Cut", "Background"), t.image("Cut", "Foreground")
    t.ctl("Strength", "Pulse", "Scale", 1, 0, 1)
    t.color("Colour", "Flash", "TopLeft", WHITE, 1)


def leak():
    t = new("ZM Warm Leak", "Transitions", ("leak",))
    c = t.tool("Cut", "Dissolve", Operation=Id("DFTDissolve"), Mix=t.shape("CutTime", [(0, 0), (.35, 0), (.65, 1), (1, 1)]))
    n = t.tool("Leak", "FastNoise", UseFrameFormatSettings=1, XScale=1.2, Detail=1, Contrast=1.6, Brightness=.25,
               Center=t.xy("LeakPath", t.ease("LeakMove", scale=1.2, offset=-.1), .5), SeetheRate=.05,
               Color1Red=.35, Color1Green=.03, Color1Blue=.02, Color1Alpha=1,
               Color2Red=1, Color2Green=.62, Color2Blue=.2, Color2Alpha=1)
    over(t, "Join", c, n, ApplyMode=Id("Screen"), Blend=t.shape("Pulse", [(0, 0), (.4, 1), (.6, 1), (1, 0)]))
    t.image("Cut", "Background"), t.image("Cut", "Foreground")
    t.ctl("Strength", "Pulse", "Scale", 1, 0, 1)
    t.color("Glow Colour", "Leak", "Color2", (1, .62, .2), 1)


def liquid():
    t = new("ZM Liquid Warp", "Transitions", ("liquid",))
    c = t.tool("Cut", "Dissolve", Operation=Id("DFTDissolve"), Mix=t.shape("CutTime", [(0, 0), (.3, 0), (.7, 1), (1, 1)]))
    # the extra scale keeps the displaced frame edges out of shot
    s = t.tool("Overscan", "Transform", Input=c, Edges=3, Size=t.shape("OverscanAmount", PEAK, scale=.3, offset=1))
    n = t.tool("Waves", "FastNoise", UseFrameFormatSettings=1, XScale=3, Detail=0, SeetheRate=.08, Color1Alpha=1)
    amt = t.shape("Warp", PEAK, scale=.08)
    t.tool("Bend", "Displace", Input=s, Foreground=n, Type=1, XRefraction=amt, YRefraction=amt)
    t.image("Cut", "Background"), t.image("Cut", "Foreground")
    t.ctl("Warp Amount", "Warp", "Scale", .08, 0, .12)
    t.ctl("Wave Scale", "Waves", "XScale", 3, .5, 12)


flash(), leak(), liquid()


def panel(name, dx, dy):
    """Two brand-colour panels cross the frame, swapping clips underneath."""
    t = new(name, "Transitions", ("panel", dx, dy))
    s = dx or dy
    c = cut(t, None, None)

    def layer(n, bg, rgb, size):
        travel = (1 + size) * s
        v = t.ease(n + "Move", "Cubic", "Cubic", scale=travel, offset=.5 - travel / 2)
        m = t.tool(n + "Mask", "RectangleMask", Center=t.xy(n + "Path", v if dx else .5, v if dy else .5),
                   Width=size if dx else 1.2, Height=size if dy else 1.2)
        return over(t, n + "Join", bg, solid(t, n, rgb, EffectMask=m))
    layer("Front", layer("Back", c, SECOND, 1.9), ACCENT, 1.4)
    t.image("Cut", "Background"), t.image("Cut", "Foreground")
    t.color("Main Colour", "Front", "TopLeft", ACCENT, 1)
    t.color("Second Colour", "Back", "TopLeft", SECOND, 2)


for d, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, 1), ("Down", 0, -1)):
    panel(f"ZM Colour Panels {d}", dx, dy)


def iris():
    t = new("ZM Ring Reveal", "Transitions", ("iris",))
    ring = t.ease("RingSize", "Quad", "Cubic", scale=1.7)
    hole = t.shape("HoleSize", [(0, 0), (.2, 0), (.5, .3), (.8, .9), (1, 1)], scale=1.4)
    m1 = t.tool("RingMask", "EllipseMask", Width=ring, Height=ring)
    r = over(t, "RingJoin", None, solid(t, "Ring", ACCENT, EffectMask=m1))
    m2 = t.tool("HoleMask", "EllipseMask", Width=hole, Height=hole)
    over(t, "Join", r, None, EffectMask=m2)
    t.image("RingJoin", "Background"), t.image("Join", "Foreground")
    t.color("Ring Colour", "Ring", "TopLeft", ACCENT, 1)


def bars(name, vertical):
    t = new(name, "Transitions", ("bars", vertical))
    n, m = 6, None
    for i in range(n):
        start = i * .1
        grow = t.shape(f"Grow{i+1}", [(0, 0)] * (i > 0) + [(start, 0), (start + .2, .55), (start + .35, .88), (start + .5, 1)]
                       + [(1, 1)] * (i < n - 1), scale=1.02 / n)
        p = (i + .5) / n
        kw = {"EffectMask": m} if m else {}
        m = t.tool(f"Bar{i+1}", "RectangleMask", Center=(p, .5) if vertical else (.5, 1 - p),
                   Width=grow if vertical else 1.1, Height=1.1 if vertical else grow, **kw)
    over(t, "Join", None, None, EffectMask=m)
    t.image("Join", "Background"), t.image("Join", "Foreground")


iris(), bars("ZM Blinds Vertical", True), bars("ZM Blinds Horizontal", False)


# ===================================================================== clip effects
# r runs 1 -> 0 on the way in and 0 -> 1 on the way out, so one ease shape lands
# softly and leaves quickly. The stretcher keeps both ends at a fixed length.
IN, LAST = 15, 119


def travel(t, mode):
    k = []
    if mode != "Out":
        k += [(0, 1), (IN, 0)]
    if mode != "In":
        k += [(LAST - IN, 0), (LAST, 1)]
    return t._mod("Travel", "KeyStretcherMod", "Result", {
        "Keyframes": t.keys("TravelKeys", k), "SourceEnd": LAST, "StretchStart": 20, "StretchEnd": 99})


def move(label, icon, build):
    for mode in ("In", "Out", "In+Out"):
        t = new(f"ZM {label} {mode}", "Effects", (icon, mode))
        r = travel(t, mode)
        img = build(t, r)
        solid(t, "Clear", a=0)
        over(t, "Fade", Ref("Clear"), img, Blend=t.shape_from("Opacity", r))
        t.image("Move", "Input")


def shape_from(self, name, r):
    """Opacity: invisible at r=1, solid once the move is 40% done."""
    lut = self._mod(name + "Lookup", "LUTBezier", "Value", {},
                    "KeyColorSplines = { [0] = " + keyframes([(0, 1), (.6, 1), (1, 0)]) + " },")
    return self._mod(name, "LUTLookup", "Value", {"Source": Id("Custom"), "Input": r, "Curve": Id("Custom"), "Lookup": lut})


Template.shape_from = shape_from


def m_slide(dx, dy):
    def f(t, r):
        s = dx or dy
        v = t.ease("Amount", "Quart", scale=s * .5, offset=.5, source=r)
        t.ctl("Distance", "Amount", "Scale", s * .5, -1.5, 1.5), t.ctl("Easing", "Amount", "EaseIn")
        return t.tool("Move", "Transform", Center=t.xy("Path", v if dx else .5, v if dy else .5))
    return f


def m_size(scale, ease, lo, hi, angle=0):
    def f(t, r):
        kw = {}
        if angle:
            kw["Angle"] = t.ease("Turn", ease, scale=angle, source=r)
            t.ctl("Rotation", "Turn", "Scale", angle, -360, 360)
        t.ctl("Scale Change", "Amount", "Scale", scale, lo, hi), t.ctl("Easing", "Amount", "EaseIn")
        return t.tool("Move", "Transform", Size=t.ease("Amount", ease, scale=scale, offset=1, source=r), **kw)
    return f


def m_blur(t, r):
    t.ctl("Blur", "Amount", "Scale", 60, 0, 200)
    return t.tool("Move", "Blur", Filter=Id("Fast Gaussian"), XBlurSize=t.ease("Amount", "Quad", scale=60, source=r))


def m_flip(t, r):
    t.ctl("Easing", "Amount", "EaseIn")
    return t.tool("Move", "Transform", UseSizeAndAspect=0, YSize=1, XSize=t.ease("Amount", "Back", scale=-1, offset=1, source=r))


def m_fade(t, r):
    return t.tool("Move", "Transform")


for args in (("Fade", "fade", m_fade), ("Slide Left", "left", m_slide(1, 0)), ("Slide Right", "right", m_slide(-1, 0)),
             ("Slide Up", "up", m_slide(0, -1)), ("Slide Down", "down", m_slide(0, 1)),
             ("Pop", "pop", m_size(-1, "Back", -1, 0)), ("Bounce", "pop", m_size(-1, "Bounce", -1, 0)),
             ("Scale Down", "zoom", m_size(.6, "Quart", 0, 3)), ("Spin", "spin", m_size(-1, "Quart", -1, 0, 120)),
             ("Blur", "blur", m_blur), ("Flip", "flip", m_flip)):
    move(*args)


def pans():
    """Named for the camera: Pan Right looks right, so the picture slides left.
    Travel is tied to Zoom, so the frame edge never shows."""
    dirs = (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, 1), ("Down", 0, -1),
            ("Up Left", -1, 1), ("Up Right", 1, 1), ("Down Left", -1, -1), ("Down Right", 1, -1))
    for d, dx, dy in dirs:
        t = new(f"ZM Pan {d}", "Effects", ("pan", "Loop", dx, dy))
        ax = {}
        for n, s in (("X", dx), ("Y", dy)):
            ax[n] = .5 if not s else t.ease("Pan" + n, "Sine", "Sine", scale=Expr(f"{-s} * (Move.Size - 1)"),
                                            offset=Expr(f"0.5 + {s} * (Move.Size - 1) / 2"))
        t.tool("Move", "Transform", Center=t.xy("Path", ax["X"], ax["Y"]), Size=1.25, Edges=3)
        t.image("Move", "Input"), t.ctl("Zoom / Travel", "Move", "Size", 1.25, 1, 2)
        for n, s in (("X", dx), ("Y", dy)):
            if s:
                tag = f" {n}" if dx and dy else ""
                t.ctl("Ease In" + tag, "Pan" + n, "EaseIn"), t.ctl("Ease Out" + tag, "Pan" + n, "EaseOut")
    for d, dx, dy in dirs[:4]:
        t = new(f"ZM Pan Zoom {d}", "Effects", ("panzoom", "Loop", dx, dy))
        size = t.ease("Zoom", "Sine", "Sine", scale=.3, offset=1.05)
        v = t.ease("Pan", "Sine", "Sine", scale=Expr(f"{-(dx or dy)} * Zoom.Scale / 2"), offset=.5)
        t.tool("Move", "Transform", Center=t.xy("Path", v if dx else .5, v if dy else .5), Size=size, Edges=3)
        t.image("Move", "Input"), t.ctl("Zoom / Travel", "Zoom", "Scale", .3, 0, 1)


pans()


def steady():
    for name, sc, off in (("ZM Slow Zoom In", .12, 1), ("ZM Slow Zoom Out", -.12, 1.12)):
        t = new(name, "Effects", ("zoom", "Loop"))
        t.tool("Move", "Transform", Edges=3, Size=t.ease("Amount", scale=sc, offset=off))
        t.image("Move", "Input"), t.ctl("Zoom", "Amount", "Scale", sc, -.5, .5), t.ctl("Start Size", "Amount", "Offset", off, 1, 2)
    t = new("ZM Handheld", "Effects", ("shake", "Loop"))
    s = t.tool("Overscan", "Transform", Size=1.06)
    t.tool("Shake", "CameraShake", Input=s, XDeviation=.02, YDeviation=.02, RotationDeviation=.01, Randomness=.8, Speed=.25, Edges=3)
    t.image("Overscan", "Input"), t.ctl("Strength", "Shake", "OverallStrength", 1, 0, 1), t.ctl("Speed", "Shake", "Speed", .25, 0, 1)
    t.ctl("Overscan", "Overscan", "Size", 1.06, 1, 1.5)
    t = new("ZM Rounded Card", "Effects", ("card", "Loop"))
    m = t.tool("Corners", "RectangleMask", Width=1, Height=1, CornerRadius=.12)
    clear = solid(t, "Clear", a=0)
    c = over(t, "Card", clear, None, EffectMask=m)
    t.tool("Place", "Transform", Input=c, Size=.8)
    t.image("Card", "Foreground"), t.ctl("Corner Radius", "Corners", "CornerRadius", .12, 0, 1)
    t.ctl("Size", "Place", "Size", .8, 0, 2), t.ctl("Position", "Place", "Center")
    t = new("ZM Vignette", "Effects", ("vignette", "Loop"))
    m = t.tool("Shape", "EllipseMask", Width=1.05, Height=.8, SoftEdge=.2, Invert=1)
    over(t, "Darken", None, solid(t, "Shade"), EffectMask=m, Blend=.6)
    t.image("Darken", "Background"), t.ctl("Strength", "Darken", "Blend", .6, 0, 1), t.ctl("Softness", "Shape", "SoftEdge", .2, 0, .5)
    t.color("Colour", "Shade", "TopLeft", (0, 0, 0), 1)


steady()

# ===================================================================== titles
# Authored on frames 0-119; the final stretcher holds the ends and stretches the middle.


def title(name, icon):
    return new(name, "Titles", ("title", icon))


def ramp(t, name, a, b, c=None, d=None, ein="Quart", **kw):
    """1->0 across frames a..b, back to 1 across c..d, eased like the clip effects."""
    k = ([(0, 1)] if a else []) + [(a, 1), (b, 0)] + ([(c, 0), (d, 1)] if c else [])
    return t.ease(name, ein, source=t.keys(name + "Keys", k), **kw)


def text(t, name, words, size=.08, style="Bold", rgb=WHITE, styled=None, **kw):
    return t.tool(name, "TextPlus", {"UseFrameFormatSettings": 1, "StyledText": styled or words, "Font": "Open Sans",
                                     "Style": style, "Size": size, "Red1": rgb[0], "Green1": rgb[1], "Blue1": rgb[2], **kw})


def text_ctl(t, op, label, size, rgb, group, source=None):
    t.ctl(label, source or op, "Text" if source else "StyledText")
    t.ctl(label + " Font", op, "Font", group=group), t.ctl("Style", op, "Style", group=group)
    t.ctl(label + " Size", op, "Size", size, 0, .3)
    t.color(label + " Colour", source or op, "", rgb, group + 20, "1")


def finish(t, img):
    s = t.tool("Hold", "KeyStretcher", Keyframes=img, SourceEnd=119, StretchStart=50, StretchEnd=85)
    t.tool("Layout", "Transform", Input=Ref(s.op, "Result"))
    t.ctl("Position", "Layout", "Center"), t.ctl("Scale", "Layout", "Size", 1, 0, 3), t.ctl("Rotation", "Layout", "Angle", 0, -180, 180)


def letters(name, icon, words, build, order=0, delay=16, size=.08, style="Bold", **kw):
    t = title(name, icon)
    f = {"Text": words, "Order": order, "DelayType": 2, "Delay": delay, "Red1": 1, "Green1": 1, "Blue1": 1}
    f["Opacity1"] = t.keys("LetterOpacity", [(0, 0), (8, 1), (92, 1), (100, 0)])
    f.update(build(t))
    fol = t._mod("Letters", "StyledTextFollower", "StyledText", f)
    text_ctl(t, "Words", "Text", size, WHITE, 1, "Letters")
    t.ctl("Letter Order", "Letters", "Order"), t.ctl("Letter Spread", "Letters", "Delay", delay, 0, 25)
    finish(t, text(t, "Words", words, size, style, styled=fol, **kw))


letters("ZM Letter Rise", "rise", "Letter Rise", lambda t: {
    "CharacterOffset": t.xy("Rise", 0, ramp(t, "RiseAmount", 0, 16, 90, 102, scale=-.08))})
letters("ZM Letter Drop", "drop", "Letter Drop", lambda t: {
    "CharacterOffset": t.xy("Drop", 0, ramp(t, "DropAmount", 0, 20, 90, 102, "Bounce", scale=.15))})
letters("ZM Letter Pop", "pop", "Letter Pop", lambda t: {
    "CharacterSizeX": ramp(t, "PopX", 0, 14, 90, 102, "Back", scale=-1, offset=1),
    "CharacterSizeY": ramp(t, "PopY", 0, 14, 90, 102, "Back", scale=-1, offset=1)}, order=2)
letters("ZM Letter Flip", "flip", "Letter Flip", lambda t: {
    "CharacterAngleY": ramp(t, "FlipAngle", 0, 16, 90, 102, scale=-90)})
letters("ZM Letter Scatter Fade", "fade", "Scatter Fade", lambda t: {}, order=5, delay=22)


def typewriter():
    t = title("ZM Typewriter", "type")
    w = text(t, "Words", "Typed out, one key at a time", .05, "Regular", End=t.keys("Typing", [(0, 0), (42, 1), (95, 1), (115, 0)]))
    text_ctl(t, "Words", "Text", .05, WHITE, 1)
    finish(t, w)


def tracking():
    t = title("ZM Wide Tracking", "wide")
    w = text(t, "Words", "WIDE TRACKING", .06, "Light", CharacterSpacingClone=t.ease("Drift", None, "Cubic", scale=.5, offset=1.1,
             source=t.keys("DriftKeys", [(0, 0), (119, 1)])), Opacity1=t.keys("FadeKeys", [(0, 0), (22, 1), (98, 1), (118, 0)]))
    text_ctl(t, "Words", "Text", .06, WHITE, 1), t.ctl("Spacing Drift", "Drift", "Scale", .5, 0, 2)
    finish(t, w)


def masked():
    t = title("ZM Two Line Reveal", "lines")
    clear = solid(t, "Clear", a=0)
    img = clear
    for n, words, y, size, style, d in (("Top", "FIRST LINE", .56, .085, "Bold", 0), ("Bottom", "second line goes here", .43, .04, "Regular", 6)):
        m = t.tool(n + "Window", "RectangleMask", Center=(.5, y), Width=1, Height=.15 if n == "Top" else .09)
        w = text(t, n, words, size, style, WHITE if n == "Top" else SECOND, EffectMask=m,
                 Center=t.xy(n + "Path", .5, ramp(t, n + "Move", d, d + 22, 95 - d, 112 - d, scale=-.16, offset=y)))
        img = over(t, n + "Join", img, w)
    text_ctl(t, "Top", "Line 1", .085, WHITE, 1), text_ctl(t, "Bottom", "Line 2", .04, SECOND, 2)
    finish(t, img)


def boxed(name, icon, words, round_, ext, ease, y=.5, size=.055, box=ACCENT, ink=WHITE):
    """Box is a Text+ border, so it always fits whatever is typed."""
    t = title(name, icon)
    w = text(t, "Words", words, size, rgb=ink, Center=(.5, y), Enabled2=1, ElementShape2=2, Level2=0, PriorityBack2=9,
             ExtendHorizontal2=ext, ExtendVertical2=ext * .6, Round2=round_, Red2=box[0], Green2=box[1], Blue2=box[2])
    p = t.tool("Pop", "Transform", Input=w, Pivot=(.5, y), Size=ramp(t, "PopAmount", 0, 16, 100, 114, ease, scale=-1, offset=1))
    text_ctl(t, "Words", "Text", size, ink, 1), t.color("Box Colour", "Words", "", box, 3, "2")
    t.ctl("Padding", "Words", "ExtendHorizontal2", ext, 0, 2), t.ctl("Roundness", "Words", "Round2", round_, 0, 1)
    finish(t, p)


typewriter(), tracking(), masked()
boxed("ZM Caption Pop", "box", "Caption goes here", .15, .25, "Back", y=.18, size=.045, box=INK)
boxed("ZM Label Tag", "box", "NEW", .05, .3, "Quart")
boxed("ZM Pill Button", "pill", "Subscribe", 1, .5, "Back")


def lower(name, icon, bar, plate):
    t = title(name, icon)
    img = solid(t, "Clear", a=0)
    left, y = .08, .17

    def block(n, img, rgb, w, h, cy, x0, timing):
        # width and centre move together so the left edge stays put
        width = ramp(t, n + "Wipe", *timing, scale=-w, offset=w)
        centre = t.xy(n + "Path", Expr(f"{x0} + {n}Mask.Width / 2"), cy)
        m = t.tool(n + "Mask", "RectangleMask", Width=width, Height=h, Center=centre)
        t.color({"Bar": "Accent Colour", "Plate": "Plate Colour"}[n], n, "TopLeft", rgb, 10 if n == "Bar" else 11)
        return over(t, n + "Join", img, solid(t, n, rgb, EffectMask=m))
    if plate:
        img = block("Plate", img, INK, .38, .15, y, left, (4, 26, 98, 114))
    img = block("Bar", img, ACCENT, *bar, left, (0, 18, 102, 118))
    tx = left + (.025 if plate else .02 if bar[0] < .05 else 0)
    for n, words, ty, size, style, rgb, d in (("Name", "Your Name", y + .03, .04, "Bold", WHITE, 10),
                                              ("Role", "Role or company", y - .035, .022, "Regular", SECOND, 15)):
        w = text(t, n, words, size, style, rgb, HorizontalLeftCenterRight=-1,
                 Opacity1=t.keys(n + "Fade", [(0, 0), (d, 0), (d + 12, 1), (92, 1), (102, 0)]),
                 Center=t.xy(n + "Path", ramp(t, n + "Move", d, d + 20, scale=-.03, offset=tx), ty))
        img = over(t, n + "Join", img, w)
    text_ctl(t, "Name", "Name", .04, WHITE, 1), text_ctl(t, "Role", "Role", .022, SECOND, 2)
    finish(t, img)


lower("ZM Lower Third Side Bar", "lower", (.006, .15, .17), False)
lower("ZM Lower Third Plate", "plate", (.008, .15, .17), True)
lower("ZM Lower Third Underline", "under", (.3, .006, .095), False)

# ===================================================================== generators


def generators():
    t = new("ZM Soft Colour Drift", "Generators", ("gen", "drift"))
    t.tool("Drift", "FastNoise", UseFrameFormatSettings=1, XScale=.8, Detail=0, SeetheRate=.03, Contrast=1.4,
           Color1Red=.10, Color1Green=.08, Color1Blue=.30, Color1Alpha=1, Color2Red=1, Color2Green=.33, Color2Blue=.24, Color2Alpha=1)
    t.color("Colour 1", "Drift", "Color1", (.10, .08, .30), 1), t.color("Colour 2", "Drift", "Color2", ACCENT, 2)
    t.ctl("Scale", "Drift", "XScale", .8, 0, 5), t.ctl("Speed", "Drift", "SeetheRate", .03, 0, .3)

    t = new("ZM Contour Lines", "Generators", ("gen", "contour"))
    t.tool("Lines", "FastNoise", UseFrameFormatSettings=1, XScale=2, Detail=0, SeetheRate=.02, Discontinuous=1, Inverted=1,
           Color1Red=INK[0], Color1Green=INK[1], Color1Blue=INK[2], Color1Alpha=1,
           Color2Red=SECOND[0], Color2Green=SECOND[1], Color2Blue=SECOND[2], Color2Alpha=1)
    t.color("Background", "Lines", "Color1", INK, 1), t.color("Line Colour", "Lines", "Color2", SECOND, 2)
    t.ctl("Scale", "Lines", "XScale", 2, 0, 10), t.ctl("Speed", "Lines", "SeetheRate", .02, 0, .3)

    t = new("ZM Ring Burst", "Generators", ("gen", "ring"))
    size = t.ease("Grow", None, "Quint", scale=.6)
    m = t.tool("RingMask", "EllipseMask", Width=size, Height=size, Solid=0,
               BorderWidth=t.shape("Thin", [(0, 1), (1, 0)], scale=.05))
    solid(t, "Ring", ACCENT, EffectMask=m)
    t.color("Colour", "Ring", "TopLeft", ACCENT, 1), t.ctl("Size", "Grow", "Scale", .6, 0, 1.5)
    t.ctl("Thickness", "Thin", "Scale", .05, 0, .2), t.ctl("Position", "RingMask", "Center")

    t = new("ZM Accent Line", "Generators", ("gen", "line"))
    w = t.shape("Draw", [(0, 0), (.1, .7), (.25, 1), (.8, 1), (.92, .3), (1, 0)], scale=.4)
    m = t.tool("LineMask", "RectangleMask", Width=w, Height=.016, CornerRadius=1)
    solid(t, "Line", ACCENT, EffectMask=m)
    t.color("Colour", "Line", "TopLeft", ACCENT, 1), t.ctl("Length", "Draw", "Scale", .4, 0, 1)
    t.ctl("Thickness", "LineMask", "Height", .016, 0, .1), t.ctl("Position", "LineMask", "Center"), t.ctl("Angle", "LineMask", "Angle", 0, -180, 180)


generators()
