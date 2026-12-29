"""End to end: app window -> menu script -> a click on a pretend Resolve -> log -> app window. Also the single-window hand-over."""
import os, shutil, subprocess, sys, tempfile, time
TMP = tempfile.mkdtemp(prefix="zöth_"); os.environ.update(APPDATA=TMP, ZOTH_LIBRARY_DATA=os.path.join(TMP, "cfg"), QT_QPA_PLATFORM="offscreen")
import app as A, bridge as B
os.makedirs(os.path.dirname(B.LOG)); open(B.LOG, 'w').write('old line\n')
FU = r"C:\Program Files\Blackmagic Design\DaVinci Resolve\fuscript.exe"
bad = 0
def check(what, ok):
    global bad; bad += not ok; print("ok  " if ok else "FAIL", what)
def wait(cond, sec=10):
    end = time.time() + sec
    while time.time() < end and not cond(): q.processEvents(); time.sleep(.01)
    return bool(cond())
def click(): subprocess.run([FU, "resolve/test_link.lua"], cwd=A.ROOT, env={**os.environ, "ZOTH_SCRIPT": B.MENU, "ZOTH_LOG": B.LOG}, stdout=subprocess.DEVNULL, timeout=20)

q = A.QApplication([]); w = A.Window(); w.vol.setValue(0); w.show()
item = lambda n: next(i for i in w.model.items if i.name == n)
def put(i, **k):
    w.do_put(i, **k); ready = w.link.text(); click(); wait(lambda: w.link.text() != ready); return w.link.text()
t = item("ZM Typewriter"); w.show_item(t); check("put button shown", w.put.isVisible())
w.do_put(t); check("tells you what to click", "ready" in w.link.text() and "Scripts > Zoth Library" in w.link.text() and os.path.exists(B.MENU))
r = put(t); check("title: " + r, r == "✓ Placed on V2")
snd = item("ZM Whip Left"); r = put(snd, sound=True); check("sound: " + r, r == "✓ Placed on A1")
odd = os.path.join(TMP, 'é ü "q" 1.mp4'); r = put(A.Item('é ü', odd, "Video")); check("file with accents: " + r, r == "✓ Placed on V2 + A1")
check("path survives the trip", B.lua_string("é1") == '"\\195\\1691"')
r = put(item("ZM Blur In")); check("error reaches the app: " + r, "Install it" in r and "✓" not in r)
open(B.LOG, "w").write("new\n"); w.bridge.at = 9999; click(); check("follows a restarted log", wait(lambda: w.bridge.at < 9999))
srv = A.listen(w); folder = os.path.join(TMP, "more"); os.makedirs(folder); w.hide()
second = subprocess.Popen([sys.executable, os.path.join(A.ROOT, "library", "app.py"), folder], env=os.environ)
check("second launch hands over and quits", wait(lambda: second.poll() is not None and w.isVisible() and w.side.count() == 3) and second.returncode == 0)
w.close(); second.poll() is None and second.kill()
shutil.rmtree(TMP, ignore_errors=True); print(bad, "failed"); sys.exit(bool(bad))
