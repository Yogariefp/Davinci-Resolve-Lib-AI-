"""Zoth Library: browse the Zoth Motion pack and your own folders, preview, and drag into Resolve."""
import ctypes, hashlib, json, os, shutil, subprocess, sys
from PySide6.QtCore import (QAbstractListModel, QEvent, QFileSystemWatcher, QMimeData, QModelIndex, QObject, QRunnable, QSize,
                            QSortFilterProxyModel, Qt, QThread, QThreadPool, QTimer, QUrl, Signal)
from PySide6.QtGui import QColor, QDesktopServices, QDrag, QFont, QIcon, QImage, QImageReader, QPainter, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListView, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QSlider, QSplitter, QStackedWidget, QStyle,
                               QStyledItemDelegate, QVBoxLayout, QWidget)

ROOT = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from bridge import Bridge
DATA = os.environ.get("ZOTH_LIBRARY_DATA") or os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "ZothLibrary")
CONFIG, CACHE = os.path.join(DATA, "library.json"), os.path.join(DATA, "thumbs")
TEMPLATES = os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support", "Fusion", "Templates")
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FFMPEG = shutil.which("ffmpeg")
TYPES = {"Video": ".mp4 .mov .mkv .avi .webm .m4v .mxf .mts .gif", "Audio": ".wav .mp3 .aac .m4a .flac .ogg .aif .aiff",
         "Image": ".png .jpg .jpeg .webp .bmp .tif .tiff .svg", "Template": ".setting .drfx"}
KIND = {e: k for k, v in TYPES.items() for e in v.split()}
THUMB = QSize(176, 99)
INSTANCE = "ZothLibrary-" + hashlib.sha1(DATA.lower().encode("utf8")).hexdigest()[:12]
ACCENT, TEAL = "#ff5440", "#2ed9c7"
PUT_HELP = {"Transitions": "Goes on the cut nearest the playhead.", "Effects": "Goes on the clip under the playhead.",
            "Titles": "Goes on a free track at the playhead.", "Generators": "Goes on a free track at the playhead."}


class Item:
    __slots__ = ("name", "path", "kind", "group", "preview", "sound", "preset")

    def __init__(s, name, path, kind, group="", preview=None, sound=None, preset=False):
        s.name, s.path, s.kind, s.group, s.preview, s.sound, s.preset = name, path, kind, group, preview or path, sound, preset


def pack_presets():
    import presets, sounds
    out = []
    for t in presets.ALL:
        snd = sounds.sound_for(t)
        out.append(Item(t.name, os.path.join(ROOT, "dist", "templates", "Edit", t.kind, "Zoth Motion", t.name + ".setting"), "Preset", t.kind,
                        os.path.join(ROOT, "previews", t.kind, t.name + ".mp4"), snd and os.path.join(ROOT, "sfx", *snd.split("/")), True))
    return out


def scan(folder, stop=lambda: False):
    """Every supported file under folder; hidden folders are skipped."""
    out = []
    for base, dirs, files in os.walk(folder):
        if stop(): return out
        dirs[:] = sorted((d for d in dirs if not d.startswith((".", "$"))), key=str.lower)
        rel = os.path.relpath(base, folder)
        names = {f.lower() for f in files}
        for f in sorted(files, key=str.lower):
            stem, ext = os.path.splitext(f); kind = KIND.get(ext.lower())
            # a picture beside a template of the same name is that template's icon
            if kind and not f.startswith("._") and not (kind == "Image" and stem.lower() + ".setting" in names):
                out.append(Item(stem, os.path.join(base, f), kind, "" if rel == "." else rel))
    return out


class Scanner(QThread):
    found = Signal(str, list)

    def __init__(s, folder): super().__init__(); s.folder = folder
    def run(s): s.found.emit(s.folder, scan(s.folder, s.isInterruptionRequested))


# ------------------------------------------------------------------ thumbnails
def make_thumb(path, kind):
    """Cached thumbnail as a QImage (null when none can be made). Runs on a worker thread."""
    try: st = os.stat(path)
    except OSError: return QImage()
    if kind == "Template":
        png = os.path.splitext(path)[0] + ".png"
        return QImage(png) if os.path.exists(png) else QImage()
    key = os.path.join(CACHE, hashlib.sha1(f"{path}|{st.st_mtime_ns}|{st.st_size}".encode("utf8", "replace")).hexdigest() + ".png")
    if os.path.exists(key): return QImage(key)
    w, h = THUMB.width() * 2, THUMB.height() * 2
    if kind == "Image":
        r = QImageReader(path); r.setAutoTransform(True)
        if r.size().isValid(): r.setScaledSize(r.size().scaled(w, h, Qt.KeepAspectRatio))
        img = r.read()
        if not img.isNull(): img.save(key); return img
    if not FFMPEG: return QImage()
    fit = f"scale={w}:{h}:force_original_aspect_ratio=decrease"
    vf = f"aformat=channel_layouts=mono,showwavespic=s={w}x{h}:colors=0x2ed9c7" if kind == "Audio" else f"thumbnail=24,{fit}"
    args = [FFMPEG, "-y", "-v", "error", "-threads", "1", "-i", path, "-filter_complex" if kind == "Audio" else "-vf", vf, "-frames:v", "1", key]
    try: subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, timeout=25, creationflags=NOWIN)
    except (OSError, subprocess.TimeoutExpired): return QImage()
    return QImage(key)


class ThumbJob(QRunnable):
    class Sig(QObject): done = Signal(str, QImage)
    def __init__(s, item, sig): super().__init__(); s.i, s.sig = item, sig
    def run(s):
        i = s.i; img = make_thumb(i.preview, "Video" if i.preset else i.kind)
        try: s.sig.done.emit(i.path, img)
        except RuntimeError: pass                                        # window already closed


# ------------------------------------------------------------------ list
class Model(QAbstractListModel):
    def __init__(s):
        super().__init__(); s.items, s.thumbs, s.asked, s.rows = [], {}, set(), {}
        s.pool = QThreadPool(); s.pool.setMaxThreadCount(3)
        s.sig = ThumbJob.Sig(); s.sig.done.connect(s.thumb_ready)

    def set_items(s, items):
        s.pool.clear(); s.beginResetModel()
        s.items, s.rows = items, {i.path: n for n, i in enumerate(items)}
        s.asked = set(s.thumbs); s.endResetModel()

    def thumb_ready(s, path, img):
        s.thumbs[path] = QPixmap.fromImage(img)
        if path in s.rows: ix = s.index(s.rows[path]); s.dataChanged.emit(ix, ix)

    def rowCount(s, parent=QModelIndex()): return 0 if parent.isValid() else len(s.items)

    def data(s, ix, role=Qt.DisplayRole):
        i = s.items[ix.row()]
        if role == Qt.DisplayRole: return i.name
        if role == Qt.UserRole: return i
        if role == Qt.ToolTipRole: return i.path
        if role == Qt.DecorationRole:                                    # only asked for visible rows
            if i.path not in s.asked: s.asked.add(i.path); s.pool.start(ThumbJob(i, s.sig))
            return s.thumbs.get(i.path)

    def flags(s, ix):
        f = Qt.ItemIsEnabled | Qt.ItemIsSelectable
        return f | Qt.ItemIsDragEnabled if ix.isValid() and not s.items[ix.row()].preset else f


class Filter(QSortFilterProxyModel):
    words, kind = [], "All types"

    def update(s, text, kind): s.words, s.kind = text.lower().split(), kind; s.invalidate()

    def filterAcceptsRow(s, row, parent):
        i = s.sourceModel().items[row]
        if s.kind != "All types" and s.kind not in (i.kind, i.group.split(os.sep)[0]): return False
        hay = f"{i.name} {i.group} {i.kind}".lower()
        return all(w in hay for w in s.words)


class Tile(QStyledItemDelegate):
    def sizeHint(s, o, ix): return QSize(THUMB.width() + 14, THUMB.height() + 32)

    def paint(s, p, o, ix):
        i = ix.data(Qt.UserRole); r = o.rect.adjusted(5, 5, -5, -5); on = o.state & (QStyle.State_Selected | QStyle.State_MouseOver)
        p.save(); p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.setPen(QColor(ACCENT) if o.state & QStyle.State_Selected else QColor("#3a3a4c") if on else Qt.NoPen); p.setBrush(QColor("#1d1d29"))
        p.drawRoundedRect(r, 6, 6)
        pic = r.adjusted(2, 2, -2, -24); t = ix.data(Qt.DecorationRole)
        if t and not t.isNull():
            z = t.size().scaled(pic.size(), Qt.KeepAspectRatio)
            p.drawPixmap(pic.x() + (pic.width() - z.width()) // 2, pic.y() + (pic.height() - z.height()) // 2, z.width(), z.height(), t)
        else:
            p.setPen(QColor("#6b6b80")); p.drawText(pic, Qt.AlignCenter, i.kind if t is not None else "…")
        p.setPen(QColor("#e8e8f0")); f = QFont(o.font); f.setPointSize(8); p.setFont(f)
        p.drawText(r.adjusted(7, r.height() - 21, -7, -3), Qt.AlignVCenter | Qt.AlignLeft, p.fontMetrics().elidedText(i.name, Qt.ElideMiddle, r.width() - 14))
        p.restore()


def file_mime(paths):
    m = QMimeData(); m.setUrls([QUrl.fromLocalFile(p) for p in paths]); return m


class Grid(QListView):
    hovered, played = Signal(object), Signal(object)

    def __init__(s):
        super().__init__(); s.setViewMode(QListView.IconMode); s.setResizeMode(QListView.Adjust); s.setUniformItemSizes(True)
        s.setMouseTracking(True); s.setSelectionMode(QListView.ExtendedSelection); s.setDragEnabled(True); s.setDragDropMode(QListView.DragOnly)
        s.setItemDelegate(Tile()); s.setVerticalScrollMode(QListView.ScrollPerPixel); s.setLayoutMode(QListView.Batched)
        s.wait = QTimer(singleShot=True, interval=220); s.wait.timeout.connect(s.fire); s.over = None
        s.entered.connect(s.enter)

    def enter(s, ix): s.over = ix.data(Qt.UserRole); s.wait.start()
    def fire(s):
        if s.over and not QApplication.mouseButtons(): s.hovered.emit(s.over)
    def leaveEvent(s, e): s.wait.stop(); super().leaveEvent(e)

    def startDrag(s, actions):
        paths = [i.path for i in (ix.data(Qt.UserRole) for ix in s.selectedIndexes()) if not i.preset]
        if paths: d = QDrag(s); d.setMimeData(file_mime(paths)); d.exec(Qt.CopyAction)


class DragButton(QPushButton):
    """Button that drags a file out; a plain click plays it."""
    path = None
    def mousePressEvent(s, e): s.at = e.position().toPoint(); super().mousePressEvent(e)
    def mouseMoveEvent(s, e):
        if s.path and e.buttons() & Qt.LeftButton and (e.position().toPoint() - s.at).manhattanLength() > QApplication.startDragDistance():
            s.setDown(False); d = QDrag(s); d.setMimeData(file_mime([s.path])); d.exec(Qt.CopyAction)


# ------------------------------------------------------------------ window
class Window(QMainWindow):
    quiet = True                                                         # pause when another window has the focus
    def __init__(s):
        super().__init__(); s.setWindowTitle("Zoth Library"); s.resize(1180, 720)
        os.makedirs(CACHE, exist_ok=True)
        try: s.cfg = json.load(open(CONFIG, encoding="utf8"))
        except (OSError, ValueError): s.cfg = {}
        s.cfg = {"folders": [], "volume": 70, "autoplay": False, "top": False, **s.cfg}
        s.scans, s.current, s.source = {}, None, None
        s.bridge = Bridge()

        # left: sources
        s.side = QListWidget(); s.side.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.side.currentItemChanged.connect(lambda *_: s.load())
        add, rem = QPushButton("+ Add folder…"), QPushButton("Remove from list")
        add.clicked.connect(s.pick_folder); rem.clicked.connect(s.remove_folder); s.rem = rem
        left = s.column(QLabel("LIBRARY"), s.side, add, rem); left.setMinimumWidth(180)

        # middle: search + grid
        s.search = QLineEdit(placeholderText="Search names and folders…", clearButtonEnabled=True)
        s.kind = QComboBox(); s.kind.setMinimumWidth(110)
        s.model, s.proxy, s.grid = Model(), Filter(), Grid(); s.proxy.setSourceModel(s.model); s.grid.setModel(s.proxy)
        s.search.textChanged.connect(s.refilter); s.kind.currentTextChanged.connect(s.refilter)
        s.count = QLabel()
        bar = QHBoxLayout(); bar.addWidget(s.search, 1); bar.addWidget(s.kind)
        mid = s.column(bar, s.grid, s.count)

        # right: preview
        s.video, s.still, s.stack = QVideoWidget(), QLabel(alignment=Qt.AlignCenter), QStackedWidget()
        s.still.setWordWrap(True); s.stack.addWidget(s.still); s.stack.addWidget(s.video); s.stack.setFixedHeight(214)
        s.audio = QAudioOutput(); s.player = QMediaPlayer(); s.player.setAudioOutput(s.audio); s.player.setVideoOutput(s.video)
        s.player.errorOccurred.connect(lambda _, m: s.show_text("Can't preview this file here.\n" + m))
        s.title = QLabel(wordWrap=True, objectName="title"); s.info = QLabel(wordWrap=True, textInteractionFlags=Qt.TextSelectableByMouse)
        s.play = QPushButton("Play / Pause"); s.play.clicked.connect(s.toggle)
        s.seek = QSlider(Qt.Horizontal); s.seek.sliderMoved.connect(s.player.setPosition)
        s.player.durationChanged.connect(s.seek.setMaximum); s.player.positionChanged.connect(lambda v: s.seek.isSliderDown() or s.seek.setValue(v))
        s.vol = QSlider(Qt.Horizontal, maximum=100); s.vol.valueChanged.connect(lambda v: (s.audio.setVolume((v / 100) ** 2), s.save(volume=v))); s.vol.setValue(s.cfg["volume"])
        s.sfx = DragButton(); s.sfx.clicked.connect(lambda: s.start(s.sfx.path, loop=False))
        s.put, s.put_sfx, s.link = QPushButton("Put in Resolve", objectName="main"), QPushButton("Put sound in Resolve"), QLabel(wordWrap=True)
        s.put.clicked.connect(lambda: s.do_put(s.current)); s.put_sfx.clicked.connect(lambda: s.do_put(s.current, sound=True))
        s.action, s.reveal = QPushButton(), QPushButton("Show in Explorer")
        s.action.clicked.connect(s.do_action); s.reveal.clicked.connect(s.do_reveal)
        s.hover = QCheckBox("Autoplay on hover", checked=s.cfg["autoplay"]); s.hover.toggled.connect(lambda v: s.save(autoplay=v))
        s.top = QCheckBox("Stay on top of Resolve", checked=s.cfg["top"]); s.top.toggled.connect(s.set_top)
        vol = QHBoxLayout(); vol.addWidget(QLabel("Volume")); vol.addWidget(s.vol)
        right = s.column(s.stack, s.seek, s.title, s.info, s.put, s.link, s.play, s.sfx, s.put_sfx, s.action, s.reveal, None, vol, s.hover, s.top); right.setFixedWidth(400)

        split = QSplitter(); [split.addWidget(w) for w in (left, mid, right)]; split.setStretchFactor(1, 1); split.setSizes([200, 580, 400]); s.setCentralWidget(split)
        s.grid.hovered.connect(lambda i: s.hover.isChecked() and s.isActiveWindow() and s.show_item(i))
        s.grid.clicked.connect(lambda ix: s.show_item(ix.data(Qt.UserRole), force=True))
        s.grid.selectionModel().currentChanged.connect(lambda ix, _: ix.isValid() and s.show_item(ix.data(Qt.UserRole), play=s.hover.isChecked() and s.isActiveWindow()))
        s.grid.doubleClicked.connect(lambda ix: s.do_put(ix.data(Qt.UserRole)))
        s.model.sig.done.connect(s.thumb_arrived)
        s.answer = QTimer(interval=300); s.answer.timeout.connect(s.check_answer)
        s.watch = QFileSystemWatcher(); s.settle = QTimer(singleShot=True, interval=1200); s.settle.timeout.connect(s.load)
        s.watch.directoryChanged.connect(lambda _: s.settle.start())
        s.setWindowFlag(Qt.WindowStaysOnTopHint, s.cfg["top"]); s.fill_side(); s.empty()

    @staticmethod
    def column(*parts):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(10, 10, 10, 10)
        for p in parts: v.addStretch(1) if p is None else v.addLayout(p) if isinstance(p, QHBoxLayout) else v.addWidget(p)
        return w

    def save(s, **kw):
        s.cfg.update(kw); os.makedirs(DATA, exist_ok=True); tmp = CONFIG + ".tmp"
        with open(tmp, "w", encoding="utf8") as f: json.dump(s.cfg, f, indent=1)
        os.replace(tmp, CONFIG)

    # sources
    def fill_side(s, select=0):
        s.side.blockSignals(True); s.side.clear()
        for name, key in [("Motion presets", "@presets"), ("Sound effects", os.path.join(ROOT, "sfx"))] + [(os.path.basename(f.rstrip("/\\")) or f, f) for f in s.cfg["folders"]]:
            it = QListWidgetItem(name); it.setData(Qt.UserRole, key); it.setToolTip("" if key[0] == "@" else key); s.side.addItem(it)
        s.side.blockSignals(False); s.side.setCurrentRow(select)

    def add_folder(s, path):
        path = os.path.normpath(path)
        same = [n for n, f in enumerate(s.cfg["folders"]) if os.path.normcase(f) == os.path.normcase(path)]
        if not same: s.save(folders=s.cfg["folders"] + [path])
        s.fill_side(2 + (same[0] if same else len(s.cfg["folders"]) - 1))

    def pick_folder(s):
        p = QFileDialog.getExistingDirectory(s, "Choose a folder to add to the library")
        if p: s.add_folder(p)

    def remove_folder(s):
        n = s.side.currentRow() - 2
        if n >= 0: s.save(folders=[f for i, f in enumerate(s.cfg["folders"]) if i != n]); s.fill_side(0)

    def load(s):
        it = s.side.currentItem()
        if not it: return
        key = it.data(Qt.UserRole); s.rem.setEnabled(s.side.currentRow() >= 2)
        fresh = key != s.source; s.source = key
        if s.watch.directories(): s.watch.removePaths(s.watch.directories())
        if key == "@presets": return s.fill(pack_presets(), fresh)
        if not os.path.isdir(key): s.fill([], fresh); s.count.setText("Folder not found. Is the drive connected?"); return
        s.watch.addPath(key)
        if fresh: s.fill([], True)
        s.count.setText("Scanning…")
        if key not in s.scans:
            t = Scanner(key); s.scans[key] = t; t.found.connect(s.scanned); t.finished.connect(lambda k=key: s.scans.pop(k, None)); t.start()

    def scanned(s, folder, items):
        if folder == s.source: s.fill(items, False)

    def fill(s, items, reset):
        s.model.set_items(items)
        kinds = sorted({i.group if i.preset else i.kind for i in items}) if s.source != os.path.join(ROOT, "sfx") else sorted({i.group for i in items})
        old = s.kind.currentText(); s.kind.blockSignals(True); s.kind.clear(); s.kind.addItems(["All types"] + kinds)
        if not reset and old in kinds: s.kind.setCurrentText(old)
        s.kind.blockSignals(False); s.refilter()

    def refilter(s, *_):
        s.proxy.update(s.search.text(), s.kind.currentText() or "All types"); n, t = s.proxy.rowCount(), len(s.model.items)
        s.count.setText(f"{n} of {t} items" + ("" if s.source == "@presets" else "   •   drag any item into Resolve") if t else "No supported media in this folder")

    # preview
    def empty(s):
        s.show_text("Click an item to preview it"); s.title.setText(""); s.info.setText("")
        for w in (s.put, s.put_sfx, s.action, s.sfx, s.reveal, s.play): w.hide()

    def show_text(s, text): s.still.setPixmap(QPixmap()); s.still.setText(text); s.stack.setCurrentWidget(s.still)

    def changeEvent(s, e):
        if e.type() == QEvent.ActivationChange and s.quiet and not s.isActiveWindow(): s.player.pause()      # silent while you work in Resolve
        super().changeEvent(e)

    def start(s, path, loop, play=True):
        s.player.stop(); s.player.setSource(QUrl.fromLocalFile(path)); s.player.setLoops(QMediaPlayer.Infinite if loop else 1)
        s.player.play() if play else s.player.pause()                    # paused still shows the first frame

    def toggle(s): s.player.pause() if s.player.playbackState() == QMediaPlayer.PlayingState else s.player.play()

    def show_item(s, i, force=False, play=True):
        if i is None or (s.current is i and not force): return
        s.current = i; s.player.stop(); s.title.setText(i.name); s.reveal.show()
        s.put.setVisible(s.put_kind(i) is not None); s.put_sfx.setVisible(bool(i.sound))
        moving = i.kind in ("Video", "Audio", "Preset"); s.play.setVisible(moving); s.seek.setEnabled(moving)
        s.action.setVisible(i.kind in ("Preset", "Template")); s.sfx.setVisible(bool(i.sound))
        size = os.path.getsize(i.path) / 1024 if os.path.exists(i.path) else 0
        s.info.setText({"Preset": PUT_HELP.get(i.group, ""),
                        "Template": "Fusion template. Install it and restart Resolve once before using it."}.get(i.kind, f"{i.kind}  •  {size / 1024:.1f} MB" if size > 1024 else f"{i.kind}  •  {size:.0f} KB"))
        s.action.setText("Copy name for Resolve search" if i.preset else "Install in Resolve")
        if i.sound: s.sfx.path = i.sound; s.sfx.setText("♪ " + os.path.basename(i.sound)[:-4] + "   (click to hear, drag to timeline)")
        if i.kind in ("Video", "Preset"):
            s.stack.setCurrentWidget(s.video); s.start(i.preview, loop=True, play=play)
        else:
            pm = s.model.thumbs.get(i.path) or QPixmap()                  # drawn by the workers, never on this thread
            if i.kind == "Image":
                r = QImageReader(i.path); r.setAutoTransform(True)
                if r.size().isValid(): r.setScaledSize(r.size().scaled(760, 428, Qt.KeepAspectRatio))
                pm = QPixmap.fromImage(r.read())
            s.show_text("" if not pm.isNull() else "No picture for this file" if i.path in s.model.thumbs else "Drawing…")
            s.set_still(pm)
            if i.kind == "Audio": s.start(i.path, loop=False, play=play)

    def set_still(s, pm):
        if not pm.isNull(): s.still.setPixmap(pm.scaled(s.stack.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def thumb_arrived(s, path, img):
        if s.current and s.current.path == path and s.current.kind in ("Audio", "Template"):
            s.show_text("" if not img.isNull() else "No picture for this file"); s.set_still(QPixmap.fromImage(img))

    # put in Resolve
    @staticmethod
    def put_kind(i):
        """What the script in Resolve should do with this item; None when it can't be placed."""
        if i.preset: return i.group
        if i.kind != "Template": return i.kind
        if i.path.lower().endswith(".drfx"): return None
        try: return os.path.basename(os.path.dirname(template_target(i.path)))
        except OSError: return None

    def do_put(s, i, sound=False):
        if i is None: return
        kind, name, path = ("Audio", i.sound, i.sound) if sound else (s.put_kind(i), i.name, i.path)
        if kind is None: return
        try: s.bridge.put(kind, os.path.basename(name), path)
        except OSError as e: s.say(f"Couldn't hand it to Resolve: {e}", ACCENT); return
        s.say(f"{os.path.basename(name)} is ready. In Resolve, set the playhead and click Workspace > Scripts > Zoth Library.")
        s.answer.start(); show_resolve()

    def check_answer(s):
        got = s.bridge.poll()                                            # keeps looking: the same item can be placed again
        if got: s.say(("✓ " if got[0] else "") + got[1], TEAL if got[0] else ACCENT)

    def say(s, text, color="#9a9ab0"): s.link.setStyleSheet(f"color: {color}"); s.link.setText(text)

    def come_forward(s):
        s.setWindowState(s.windowState() & ~Qt.WindowMinimized); s.show(); s.raise_(); s.activateWindow()

    # actions
    def do_reveal(s):
        if s.current: subprocess.Popen(f'explorer /select,"{os.path.normpath(s.current.path)}"')

    def do_action(s):
        i = s.current
        if i.preset: QApplication.clipboard().setText(i.name); s.action.setText("Copied ✓"); return
        try: dest = template_target(i.path)
        except OSError as e: QMessageBox.warning(s, "Zoth Library", str(e)); return
        if os.path.exists(dest) and QMessageBox.question(s, "Zoth Library", f"{os.path.basename(dest)} is already installed. Replace it?") != QMessageBox.Yes: return
        try: install(i.path, dest)
        except OSError as e: QMessageBox.warning(s, "Zoth Library", f"Couldn't install it: {e}"); return
        s.action.setText("Installed ✓  Restart Resolve")

    def set_top(s, on): s.save(top=on); s.setWindowFlag(Qt.WindowStaysOnTopHint, on); s.show()

    def closeEvent(s, e):
        s.player.stop(); s.model.pool.clear()
        for t in list(s.scans.values()): t.requestInterruption(); t.wait(3000)
        s.model.pool.waitForDone(3000); super().closeEvent(e)


def show_resolve():
    """Bring Resolve's window to the front, ready for the menu click."""
    if sys.platform != "win32" or QApplication.platformName() == "offscreen": return
    u = ctypes.windll.user32; u.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
    for f in (u.IsWindowVisible, u.IsIconic, u.SetForegroundWindow): f.argtypes = [ctypes.c_void_p]
    u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
    def each(h, _):
        t = ctypes.create_unicode_buffer(64); u.GetWindowTextW(h, t, 64)
        if not u.IsWindowVisible(h) or not t.value.startswith("DaVinci Resolve - "): return True
        if u.IsIconic(h): u.ShowWindow(h, 9)
        u.SetForegroundWindow(h); return False
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)(each), None)


def template_target(path):
    """Where Resolve expects this template; the number of image inputs tells the type."""
    if path.lower().endswith(".drfx"): return os.path.join(TEMPLATES, os.path.basename(path))
    text = open(path, encoding="utf8", errors="replace").read()
    kind = "Transitions" if "MainInput2 = InstanceInput" in text else "Effects" if "MainInput1 = InstanceInput" in text \
        else "Titles" if "= TextPlus {" in text or "= Text3D {" in text else "Generators"
    return os.path.join(TEMPLATES, "Edit", kind, os.path.basename(path))


def install(path, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True); shutil.copy2(path, dest)
    png = os.path.splitext(path)[0] + ".png"
    if path.lower().endswith(".setting") and os.path.exists(png): shutil.copy2(png, os.path.splitext(dest)[0] + ".png")


STYLE = f"""
* {{ font-family: 'Segoe UI'; font-size: 10pt; color: #e8e8f0; }}
QMainWindow, QWidget {{ background: #14141c; }}
QListWidget, QListView, QLineEdit, QComboBox {{ background: #191923; border: 1px solid #2a2a38; border-radius: 6px; padding: 4px; }}
QListWidget::item {{ padding: 8px; border-radius: 4px; }} QListWidget::item:selected {{ background: #2b2b3b; color: {TEAL}; }}
QPushButton {{ background: #252533; border: 1px solid #33334a; border-radius: 6px; padding: 8px; }} QPushButton:hover {{ border-color: {TEAL}; }}
QPushButton:disabled {{ color: #5c5c70; }} QPushButton#main {{ background: {ACCENT}; border: none; color: #14141c; font-weight: 600; }}
QLabel#title {{ font-size: 14pt; font-weight: 600; }}
"""


def hand_over(folders):
    """If the app is already open, bring that window forward instead of opening a second one."""
    sock = QLocalSocket(); sock.connectToServer(INSTANCE)
    if not sock.waitForConnected(300): return False
    if sys.platform == "win32": ctypes.windll.user32.AllowSetForegroundWindow(-1)
    sock.write(json.dumps(folders).encode()); sock.waitForBytesWritten(1000); sock.disconnectFromServer(); return True


def listen(w):
    QLocalServer.removeServer(INSTANCE); server = QLocalServer(w); server.setSocketOptions(QLocalServer.UserAccessOption)
    def visitor():
        c = server.nextPendingConnection()
        def leave():
            try: folders = json.loads(bytes(c.readAll()).decode() or "[]")
            except ValueError: folders = []
            for p in folders: w.add_folder(p)
            w.come_forward(); c.deleteLater()
        c.disconnected.connect(leave) if c.state() == QLocalSocket.ConnectedState else leave()
    server.newConnection.connect(visitor); server.listen(INSTANCE); return server


def self_check():
    """Used by tools/make_exe.py: exit code 0 when presets, sounds and video playback work in this build."""
    app = QApplication(sys.argv[:1]); w = Window(); w.quiet = False; w.audio.setMuted(True); w.show(); frames = []; items = w.model.items
    w.player.videoSink().videoFrameChanged.connect(lambda f: frames.append(1)); w.show_item(items[0])
    whole = len(items) == 90 and all(os.path.exists(p) for i in items for p in (i.path, i.preview, i.sound) if p) and os.path.exists(os.path.join(ROOT, "resolve", "Zoth Library.lua"))
    QTimer.singleShot(5000, app.quit); app.exec()
    with open(os.path.join(DATA, "self-check.txt"), "w", encoding="utf8") as f:
        f.write(f"items {len(items)}, all files {whole}, frames {len(frames)}, player {w.player.error()} {w.player.errorString()} {w.player.mediaStatus()} {w.player.playbackState()}")
    w.close(); return 0 if whole and len(frames) > 5 else 1


def main():
    if "--self-check" in sys.argv: return self_check()
    app = QApplication(sys.argv); folders = [os.path.abspath(p) for p in sys.argv[1:] if os.path.isdir(p)]
    if hand_over(folders): return 0
    app.setStyle("Fusion"); app.setStyleSheet(STYLE); app.setWindowIcon(QIcon(os.path.join(ROOT, "dist", "templates", "Edit", "Generators", "Zoth Motion", "ZM Ring Burst.png")))
    w = Window(); w.show(); listen(w)
    for p in folders: w.add_folder(p)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
