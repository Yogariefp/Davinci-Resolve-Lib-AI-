"""Model of the documented Anim Curves / stretcher maths: every move must rest and cut where intended."""
import sys
import presets
from fusion import Ref

from sim import Sim

REST = {"Center": (.5, .5), "Size": 1, "Angle": 0, "XSize": 1, "XBlurSize": 0, "Length": 0}
fail = n = 0
def expect(t, what, got, want):
    global fail, n
    n += 1
    g, w = (got if isinstance(got, tuple) else (got,)), (want if isinstance(want, tuple) else (want,))
    if any(abs(a - b) > 1e-3 for a, b in zip(g, w)): fail += 1; print("TIMING", t.name, what, "got", got, "want", want)

for t in presets.ALL:
    names = {x[0]: x for x in t.tools}
    if t.kind == "Transitions":
        a, b, mid = Sim(t, 0), Sim(t, 1), Sim(t, .5)
        for tool, s in (("OutMove", a), ("InMove", b)):          # each clip starts / ends untouched
            for k in REST:
                if tool in names and k in names[tool][2]: expect(t, f"{tool}.{k}", s.get(tool, k), REST[k])
        for tool in ("Streak", "Overscan", "Bend"):
            for k in ("Length", "Angle", "Size", "XRefraction"):
                if tool in names and isinstance(names[tool][2].get(k), Ref):
                    for s in (a, b): expect(t, f"{tool}.{k}", s.get(tool, k), REST.get(k, 0))
        if "Cut" in names:
            for s, w in ((a, 0), (mid, .5), (b, 1)): expect(t, "Cut.Mix", s.get("Cut", "Mix"), w)
        if "Push" in t.name:                                     # clips stay edge to edge
            for p in (.2, .5, .7):
                s = Sim(t, p); o, i = s.get("OutMove", "Center"), s.get("InMove", "Center")
                expect(t, "gap", abs(o[0] - i[0]) + abs(o[1] - i[1]), 1.0)
        if "FrontMask" in names:                                 # panel off, covering, off
            ax = 0 if names["FrontMask"][2]["Width"] != 1.2 else 1
            for m in ("FrontMask", "BackMask"):
                w = names[m][2]["Width" if ax == 0 else "Height"]
                for s, d in ((a, (1 + w) / 2), (mid, 0), (b, (1 + w) / 2)): expect(t, m, abs(s.get(m, "Center")[ax] - .5), d)
    if t.kind == "Effects" and "Travel" in names:
        for L in (60, 200, 900):
            first, last, mid = Sim(t, 0, L), Sim(t, 1, L), Sim(t, .5, L)
            for k in REST:
                if k in names["Move"][2]: expect(t, f"rest {k} @{L}", mid.get("Move", k), REST[k])
            expect(t, f"opacity mid @{L}", mid.get("Fade", "Blend"), 1)
            expect(t, f"opacity start @{L}", first.get("Fade", "Blend"), 1 if t.name.endswith(" Out") else 0)
            expect(t, f"opacity end @{L}", last.get("Fade", "Blend"), 1 if t.name.endswith(" In") else 0)
for t in presets.ALL:
    if t.icon[0] in ("pan", "panzoom"):                          # never expose the frame edge, always travel
        pos = []
        for p in (0, .1, .3, .5, .8, 1):
            s = Sim(t, p); c, z = s.get("Move", "Center"), s.get("Move", "Size"); pos.append(c)
            expect(t, "edge hidden", all(abs(v - .5) <= (z - 1) / 2 + 1e-6 for v in c), True)
        for ax, d in enumerate(t.icon[2:]):
            expect(t, "direction", (pos[-1][ax] - pos[0][ax]) * d < -.1 if d else pos[-1][ax] == pos[0][ax], True)
print(n, "timing checks,", fail, "failed"); sys.exit(bool(fail))
