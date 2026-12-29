"""Hands a request to resolve/Zoth Library.lua, the script behind Resolve's Workspace > Scripts > Zoth Library."""
import os, re, sys, uuid

HERE = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUPPORT = os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support")
MENU = os.path.join(SUPPORT, "Fusion", "Scripts", "Utility", "Zoth Library.lua")
LOG = os.path.join(SUPPORT, "logs", "ResolveDebug.txt")


def lua_string(text): return '"' + "".join(chr(b) if chr(b).isalnum() and b < 128 else f"\\{b:03d}" for b in text.encode("utf8")) + '"'


class Bridge:
    id, at = None, 0

    def put(s, kind, name, path):
        """Write the request into the installed menu script; it runs when the user clicks the menu item."""
        rid = uuid.uuid4().hex
        with open(os.path.join(HERE, "resolve", "Zoth Library.lua"), encoding="utf8") as f: script = f.read()
        fields = zip(("id", "kind", "name", "path"), (rid, kind, name, os.path.normpath(path)))
        script = script.replace("nil --@@REQUEST@@", "{ " + ", ".join(f"{k} = {lua_string(v)}" for k, v in fields) + " }")
        os.makedirs(os.path.dirname(MENU), exist_ok=True)
        with open(MENU + ".tmp", "w", encoding="utf8", newline="\n") as f: f.write(script)
        os.replace(MENU + ".tmp", MENU)
        s.id, s.at = rid, os.path.getsize(LOG) if os.path.exists(LOG) else 0

    def poll(s):
        """(ok, message) when the script has reported something new in Resolve's log, else None."""
        try:
            size = os.path.getsize(LOG)
            if size < s.at: s.at = 0                                     # Resolve restarted and began a new log
            if size == s.at: return None
            with open(LOG, "rb") as f: f.seek(s.at); new = f.read()
        except OSError: return None
        new = new[:new.rfind(b"\n") + 1]; s.at += len(new)               # whole lines only
        hits = re.findall(rf"Zoth Library \[{s.id}\] (ok|error): ([^\r\n]*)", new.decode("utf8", "replace"))
        return (hits[-1][0] == "ok", hits[-1][1]) if hits else None
