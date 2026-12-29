"""Static checks against the Resolve install on this PC (never launches or touches Resolve)."""
import collections, glob, os, re, subprocess, sys, tempfile, zipfile
import presets
from fusion import Ref, Expr, Id

APP = r"C:\Program Files\Blackmagic Design\DaVinci Resolve"
DOC = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Fusion\FusionToolReference.md"
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist", "templates")

known, enums = collections.defaultdict(set), collections.defaultdict(set)
cur, doc = None, open(DOC, encoding="utf8").read()
for line in doc.splitlines():
    if line.startswith("## "):
        m = re.search(r"\(`([\w.*]+)`\)", line); cur = m and m[1]
    elif cur and line.startswith("|"):
        known[cur] |= set(re.findall(r"`([\w.]+)`", line))
z = zipfile.ZipFile(APP + r"\Fusion\Templates\Templates.drfx")
outs = collections.defaultdict(set)
for n in z.namelist():
    if not n.endswith(".setting"): continue
    s = z.read(n).decode("utf8", "replace")
    stack, types = [], {}
    for line in s.splitlines():
        ind = len(line) - len(line.lstrip("\t"))
        m = re.match(r'\t*(?:\["([\w.]+)"\]|(\w+)) = (\w+) \{', line)
        while stack and stack[-1][0] >= ind: stack.pop()
        if not m: continue
        key, ty = m[1] or m[2], m[3]
        if ty == "Input":
            if stack:
                known[stack[-1][1]].add(key)
                v = re.search(r'FuID \{ "([^"]+)"', line)
                if v: enums[key].add(v[1])
        else:
            types[key] = ty; stack.append((ind, ty))
    for a, b in re.findall(r'SourceOp = "(\w+)",\s*Source = "([\w.]+)"', s):
        if a in types: outs[types[a]].add(b)

GENERIC = {"UseFrameFormatSettings", "Blend", "EffectMask", "Input"}
MASK = {"SoftEdge", "BorderWidth", "Invert", "Solid"}
bad = []
for t in presets.ALL:
    types = {n: ty for n, ty, _, _ in t.tools}
    ok = lambda ty, k: k in known[ty] or k in GENERIC or (ty.endswith("Mask") and k in MASK) \
        or re.sub(r"\d$", "", k) in {re.sub(r"\d$", "", x) for x in known[ty] if x[-1:].isdigit() or x + "1" == k or x in known[ty]} 
    for n, ty, inp, _ in t.tools:
        if ty not in known and ty not in outs: bad.append((t.name, "unknown tool", ty))
        for k, v in inp.items():
            if not ok(ty, k): bad.append((t.name, ty, "input", k))
            if isinstance(v, Ref) and (v.op not in types or v.out not in outs[types[v.op]] | {"Output"} and v.out != "Mask"):
                bad.append((t.name, n, "bad link", v.op, v.out))
            if isinstance(v, Expr):
                for op, i in re.findall(r"([A-Za-z]\w*)\.(\w+)", v.text):
                    if op not in types or not ok(types[op], i): bad.append((t.name, "expression", v.text))
            if isinstance(v, Id) and v not in enums[k] and v not in doc:
                bad.append((t.name, k, "unseen option", str(v)))
    for label, op, src, *_ in t.controls:
        if op not in types or not ok(types[op], src): bad.append((t.name, "control", op, src))
        elif types[op] and src not in dict((a, c) for a, _, c, _ in t.tools)[op] and src not in known[types[op]]:
            bad.append((t.name, "control not set", op, src))
    want = {"Transitions": 2, "Effects": 1}.get(t.kind, 0)
    if len(t.inputs) != want: bad.append((t.name, "image inputs", len(t.inputs)))
    used = {v.op for _, _, i, _ in t.tools for v in i.values() if isinstance(v, Ref)} | {t.output.op}
    for n in types:
        if n not in used: bad.append((t.name, "unused node", n))
for b in sorted(set(bad), key=str): print("PROBLEM", *b)

files = glob.glob(SRC + "/**/*.setting", recursive=True)
lua = "local bad=0\n" + "".join(
    f"do local s=bmd.readfile([[{f}]]); if type(s)~='table' or not s.Tools then print('PARSE FAIL',[[{f}]]); bad=bad+1 end end\n" for f in files) + f"print('parsed by Resolve Lua: {len(files)} files, failures: '..bad)\n"
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "parse.lua"); open(p, "w").write(lua)
    print(subprocess.run([APP + r"\fuscript.exe", p], capture_output=True, text=True, timeout=60).stdout.strip().splitlines()[-1])
print(len(presets.ALL), "templates,", len(set(bad)), "problems")
sys.exit(bool(bad))
