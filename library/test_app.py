"""Headless test of the library app, using a temporary folder and temporary settings."""
import os, shutil, subprocess, sys, tempfile, time
TMP = tempfile.mkdtemp(prefix="zoth_"); os.environ.update(APPDATA=TMP, ZOTH_LIBRARY_DATA=os.path.join(TMP, "cfg"), QT_QPA_PLATFORM="offscreen")
import app as A
from PySide6.QtCore import Qt
bad = 0
def check(what, ok):
    global bad; bad += not ok; print("ok  " if ok else "FAIL", what)
def wait(cond, sec=12):
    end = time.time() + sec
    while time.time() < end and not cond(): q.processEvents(); time.sleep(.01)
    return bool(cond())

media = os.path.join(TMP, "My média"); sub = os.path.join(media, "clips"); os.makedirs(sub)
ff = lambda *a: subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
ff("-f", "lavfi", "-i", "testsrc=d=2:s=640x360", "-pix_fmt", "yuv420p", os.path.join(sub, "Clip één.mp4"))
ff("-f", "lavfi", "-i", "sine=d=1", os.path.join(media, "beep.wav")); ff("-f", "lavfi", "-i", "testsrc=s=800x450", "-frames:v", "1", os.path.join(media, "still.png"))
open(os.path.join(media, "broken.mp4"), "wb").write(b"not a video"); open(os.path.join(media, "notes.txt"), "w").write("x")
for k, n in (("Transitions", "ZM Push Left"), ("Effects", "ZM Pop In"), ("Titles", "ZM Typewriter"), ("Generators", "ZM Ring Burst")):
    for e in (".setting", ".png"): shutil.copy(os.path.join(A.ROOT, "dist", "templates", "Edit", k, "Zoth Motion", n + e), media)

q = A.QApplication([]); q.setStyle("Fusion"); q.setStyleSheet(A.STYLE)
w = A.Window(); w.vol.setValue(0); w.show()
check("presets are not draggable", not w.model.flags(w.model.index(0)) & Qt.ItemIsDragEnabled)
check("90 presets listed", w.proxy.rowCount() == 90)
check("every preset has a preview and its sound exists", all(os.path.exists(i.preview) and (not i.sound or os.path.exists(i.sound)) for i in w.model.items))
w.search.setText("pan right"); check("search 'pan right' -> 5", w.proxy.rowCount() == 5); w.search.clear()
w.kind.setCurrentText("Transitions"); check("type filter -> 22 transitions", w.proxy.rowCount() == 22); w.kind.setCurrentIndex(0)
i = next(x for x in w.model.items if x.name == "ZM Whip Left"); got = []
w.player.videoSink().videoFrameChanged.connect(lambda f: got.append(f.size())); w.show_item(i)
check("preset preview plays video", wait(lambda: len(got) > 5) and w.player.hasAudio())
P = A.QMediaPlayer; playing = lambda: w.player.playbackState() == P.PlayingState
w.activateWindow(); wait(w.isActiveWindow, 3); other = A.QWidget(); other.show(); other.activateWindow()
check("losing focus stops the preview", wait(lambda: not w.isActiveWindow() and not playing(), 3))
w.hover.setChecked(True); w.grid.hovered.emit(w.model.items[0]); check("hover does nothing without focus", w.current is i and not playing())
other.close(); w.activateWindow(); wait(w.isActiveWindow, 3); w.hover.setChecked(False)
w.grid.hovered.emit(w.model.items[0]); check("no autoplay on hover when it is off", w.current is i and not playing())
w.grid.setCurrentIndex(w.proxy.index(1, 0)); check("selecting shows the item without playing", w.current is w.model.items[1] and not playing())
w.grid.clicked.emit(w.proxy.index(1, 0)); check("clicking plays", wait(playing, 3)); w.show_item(i)
w.do_action(); check("copy name", q.clipboard().text() == "ZM Whip Left")
check("visible preset thumbnails load", wait(lambda: any(not t.isNull() for t in w.model.thumbs.values())))
wait(lambda: len(w.model.thumbs) >= 8, 6); w.grab().save(os.path.join(sys.argv[1], "app1.png")) if sys.argv[1:] else None
w.side.setCurrentRow(1); check("33 sounds listed", wait(lambda: w.proxy.rowCount() == 33))
s = w.model.items[0]; w.show_item(s); check("sound plays", wait(lambda: w.player.position() > 0 or w.player.mediaStatus() == A.QMediaPlayer.EndOfMedia))
check("waveform shown", wait(lambda: not w.still.pixmap().isNull())); wait(lambda: len(w.model.thumbs) > 20, 6)
w.grab().save(os.path.join(sys.argv[1], "app2.png")) if sys.argv[1:] else None
w.add_folder(media); check("custom folder scanned (8 files, .txt and icons left out)", wait(lambda: w.proxy.rowCount() == 8))
by = {x.name: x for x in w.model.items}; got.clear(); w.show_item(by["Clip één"]); check("own video plays", wait(lambda: len(got) > 5))
w.show_item(by["still"]); check("own image shows", not w.still.pixmap().isNull())
w.show_item(by["broken"]); check("broken video gives a message, no crash", wait(lambda: "Can't preview" in w.still.text()))
wait(lambda: len(w.model.thumbs) > 40, 3); w.grab().save(os.path.join(sys.argv[1], "app3.png")) if sys.argv[1:] else None
check("own files are draggable", bool(w.proxy.flags(w.proxy.index(0, 0)) & Qt.ItemIsDragEnabled))
check("drag carries the file path", A.file_mime([by["beep"].path]).urls()[0].toLocalFile().endswith("beep.wav"))
for n, k in (("ZM Push Left", "Transitions"), ("ZM Pop In", "Effects"), ("ZM Typewriter", "Titles"), ("ZM Ring Burst", "Generators")):
    check(f"{n} installs to {k}", A.template_target(by[n].path) == os.path.join(A.TEMPLATES, "Edit", k, n + ".setting"))
w.show_item(by["ZM Pop In"]); w.do_action(); check("template installed (temporary folder)", os.path.exists(A.template_target(by["ZM Pop In"].path)))
shutil.copy(by["beep"].path, os.path.join(media, "new.wav")); check("new file appears by itself", wait(lambda: w.proxy.rowCount() == 9))
srv = A.listen(w); more = os.path.join(TMP, "more"); os.makedirs(more); w.hide()
second = subprocess.Popen([sys.executable, os.path.join(A.ROOT, "library", "app.py"), more], env=os.environ)
check("second launch hands over and quits", wait(lambda: second.poll() is not None and w.isVisible() and w.side.count() == 4) and second.returncode == 0)
second.poll() is None and second.kill(); srv.close(); w.remove_folder()
w.close(); w2 = A.Window(); check("folder remembered after restart", w2.side.count() == 3)
w2.side.setCurrentRow(2); w2.remove_folder(); check("remove only delists; files stay", w2.side.count() == 2 and os.path.exists(by["beep"].path)); w2.close()
shutil.rmtree(TMP, ignore_errors=True); print(bad, "failed"); sys.exit(bool(bad))
