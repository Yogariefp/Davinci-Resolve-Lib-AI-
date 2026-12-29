"""Tiny writer for Fusion .setting templates."""


class Id(str):
    """A Fusion FuID value, e.g. Id("Easing")."""


class Ref:
    """Connection to another tool's output."""
    def __init__(self, op, out="Output"):
        self.op, self.out = op, out


class Expr:
    def __init__(self, text):
        self.text = text


def num(v):
    return f"{v:.6f}".rstrip("0").rstrip(".") or "0"


def esc(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def value(v):
    if isinstance(v, Ref):
        return f'Input {{ SourceOp = "{v.op}", Source = "{v.out}", }}'
    if isinstance(v, Expr):
        return f"Input {{ Expression = {esc(v.text)}, }}"
    if isinstance(v, Id):
        return f"Input {{ Value = FuID {{ {esc(v)} }}, }}"
    if isinstance(v, str):
        return f"Input {{ Value = {esc(v)}, }}"
    if isinstance(v, tuple):
        return f"Input {{ Value = {{ {', '.join(map(num, v))} }}, }}"
    return f"Input {{ Value = {num(v)}, }}"


def keyframes(keys):
    """Linear keyframes; keys is [(x, y), ...]."""
    rows = []
    for i, (x, y) in enumerate(keys):
        parts = [num(y)]
        if i:
            px, py = keys[i - 1]
            parts.append(f"LH = {{ {num(x + (px - x) / 3)}, {num(y + (py - y) / 3)} }}")
        if i < len(keys) - 1:
            nx, ny = keys[i + 1]
            parts.append(f"RH = {{ {num(x + (nx - x) / 3)}, {num(y + (ny - y) / 3)} }}")
        parts.append("Flags = { Linear = true }")
        rows.append(f"[{num(x)}] = {{ {', '.join(parts)} }}")
    return "{ " + ", ".join(rows) + " }"


MODIFIERS = {"LUTLookup", "LUTBezier", "BezierSpline", "KeyStretcherMod",
             "XYPath", "StyledTextFollower"}


class Template:
    def __init__(self, name, kind):
        self.name, self.kind = name, kind
        self.id = "".join(c for c in name.title() if c.isalnum())
        self.tools, self.controls, self.inputs = [], [], []
        self.output = None

    # ---- nodes -------------------------------------------------------
    def tool(self, name, type_, inputs=None, extra="", **kw):
        assert name not in [t[0] for t in self.tools], name
        merged = {k: v for k, v in {**kw, **(inputs or {})}.items() if v is not None}
        self.tools.append((name, type_, merged, extra))
        self.output = Ref(name)
        return Ref(name, "Mask" if type_.endswith("Mask") else "Output")

    def _mod(self, name, type_, out, inputs, extra=""):
        keep = self.output
        self.tool(name, type_, inputs, extra)
        self.output = keep
        return Ref(name, out)

    # ---- animation ---------------------------------------------------
    def ease(self, name, ein=None, eout=None, scale=1, offset=0, invert=False, source=None):
        """0..1 over the edit's duration (or driven by `source`), eased."""
        i = {"Source": Id("Custom" if source else "Duration"), "Curve": Id("Easing")}
        if source:
            i["Input"] = source
        if ein:
            i["EaseIn"] = Id(ein)
        if eout:
            i["EaseOut"] = Id(eout)
        if invert:
            i["Invert"] = 1
        i.update(Scale=scale, Offset=offset)
        return self._mod(name, "LUTLookup", "Value", i)

    def shape(self, name, keys, scale=1, offset=0):
        """Hand drawn 0..1 curve over the edit's duration."""
        lut = self._mod(name + "Lookup", "LUTBezier", "Value", {},
                        f"KeyColorSplines = {{ [0] = {keyframes(keys)} }},")
        return self._mod(name, "LUTLookup", "Value", {
            "Source": Id("Duration"), "Curve": Id("Custom"), "Lookup": lut,
            "Scale": scale, "Offset": offset})

    def keys(self, name, keys):
        return self._mod(name, "BezierSpline", "Value", {},
                         f"KeyFrames = {keyframes(keys)},")

    def xy(self, name, x, y):
        return self._mod(name, "XYPath", "Value", {"X": x, "Y": y})

    # ---- inspector ---------------------------------------------------
    def image(self, op, source):
        self.inputs.append((op, source))

    def ctl(self, label, op, source, default=None, lo=None, hi=None, group=None):
        self.controls.append((label, op, source, default, lo, hi, group))

    def color(self, label, op, prefix, rgb, group, suffix=""):
        for i, (ch, v) in enumerate(zip(("Red", "Green", "Blue"), rgb)):
            self.ctl(label if i == 0 else None, op, f"{prefix}{ch}{suffix}", v, group=group)

    # ---- output ------------------------------------------------------
    def render(self):
        o = ["{", "\tTools = ordered() {", f"\t\t{self.id} = GroupOperator {{",
             "\t\t\tCtrlWZoom = false,", "\t\t\tInputs = ordered() {"]
        for n, (op, src) in enumerate(self.inputs, 1):
            o.append(f'\t\t\t\tMainInput{n} = InstanceInput {{ SourceOp = "{op}", Source = "{src}", }},')
        for n, (label, op, src, default, lo, hi, group) in enumerate(self.controls, 1):
            p = [f'SourceOp = "{op}"', f'Source = "{src}"']
            if label:
                p.append(f"Name = {esc(label)}")
            if lo is not None:
                p += [f"MinScale = {num(lo)}", f"MaxScale = {num(hi)}"]
            if group:
                p.append(f"ControlGroup = {group}")
            if default is not None:
                p.append(f"Default = {num(default)}")
            o.append(f"\t\t\t\tInput{n} = InstanceInput {{ {', '.join(p)}, }},")
        o += ["\t\t\t},", "\t\t\tOutputs = {",
              f'\t\t\t\tMainOutput1 = InstanceOutput {{ SourceOp = "{self.output.op}", Source = "{self.output.out}", }},',
              "\t\t\t},", "\t\t\tViewInfo = GroupInfo { Pos = { 0, 0 } },", "\t\t\tTools = ordered() {"]
        x = 0
        for name, type_, inputs, extra in self.tools:
            o.append(f"\t\t\t\t{name} = {type_} {{")
            if extra:
                o.append("\t\t\t\t\t" + extra)
            o.append("\t\t\t\t\tCtrlWZoom = false,")
            o.append("\t\t\t\t\tInputs = {")
            for k, v in inputs.items():
                key = k if k.isidentifier() else f'["{k}"]'
                o.append(f"\t\t\t\t\t\t{key} = {value(v)},")
            o.append("\t\t\t\t\t},")
            if type_ not in MODIFIERS:
                o.append(f"\t\t\t\t\tViewInfo = OperatorInfo {{ Pos = {{ {x}, 0 }} }},")
                x += 110
            o.append("\t\t\t\t},")
        o += ["\t\t\t},", "\t\t},", "\t},", f'\tActiveTool = "{self.id}",', "}", ""]
        return "\n".join(o)
