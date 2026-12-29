"""Model of the documented Fusion animation maths, shared by the checks and the previews."""
import math, re
from fusion import Ref, Expr

def lin(keys, x):
    if x <= keys[0][0]: return keys[0][1]
    for (a, b), (c, d) in zip(keys, keys[1:]):
        if x <= c: return b + (d - b) * (x - a) / (c - a)
    return keys[-1][1]

def bounce_out(t):
    for a, b, c in ((1/2.75, 0, 0), (2/2.75, 1.5, .75), (2.5/2.75, 2.25, .9375), (9, 2.625, .984375)):
        if t < a: return 7.5625 * (t - b / 2.75) ** 2 + c
POW = {"Quad": 2, "Cubic": 3, "Quart": 4, "Quint": 5}
def ein(k, t):
    if k == "Sine": return 1 - math.cos(t * math.pi / 2)
    if k == "Back": return t * t * (2.70158 * t - 1.70158)
    if k == "Bounce": return 1 - bounce_out(1 - t)
    return t ** POW[k]
def ease(i, o, t):
    if i and o: return ein(i, 2 * t) / 2 if t < .5 else 1 - ein(o, 2 - 2 * t) / 2
    return ein(i, t) if i else 1 - ein(o, 1 - t) if o else t

class Sim:
    """p = position in the edit 0..1, length = edit length in frames."""
    def __init__(s, t, p, length=200):
        s.t, s.p, s.f, s.len = {n: (ty, i, x) for n, ty, i, x in t.tools}, p, p * (length - 1), length
    def keys(s, x): return [(float(a), float(b)) for a, b in re.findall(r"\[([\d.]+)\] = \{ (-?[\d.]+)", x)]
    def val(s, v):
        if isinstance(v, Expr):
            return eval(re.sub(r"([A-Za-z]\w*)\.(\w+)", lambda m: f"({s.get(m[1], m[2])!r})", v.text), {})
        return s.out(v.op) if isinstance(v, Ref) else v
    def out(s, n):
        ty, i, x = s.t[n]
        if ty == "BezierSpline": return lin(s.keys(x), s.f)
        if ty == "KeyStretcherMod":
            a, b, e, L = i["StretchStart"], i["StretchEnd"], i["SourceEnd"], s.len - 1
            tail = L - (e - b)
            keep, s.f = s.f, s.f if s.f < a else e - (L - s.f) if s.f > tail else a + (s.f - a) * (b - a) / (tail - a)
            r = s.val(i["Keyframes"]); s.f = keep; return r
        if ty == "XYPath": return s.val(i["X"]), s.val(i["Y"])
        t = s.val(i["Input"]) if "Input" in i else s.p
        t = lin(s.keys(s.t[i["Lookup"].op][2]), t) if "Lookup" in i else ease(i.get("EaseIn"), i.get("EaseOut"), t)
        return s.val(i.get("Scale", 1)) * (1 - t if i.get("Invert") else t) + s.val(i.get("Offset", 0))
    def get(s, n, k): return s.val(s.t[n][1][k])
