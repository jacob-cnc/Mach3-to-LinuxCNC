# PyInstaller spec: self-contained one-folder Windows bundle of the mill GUI.
# Build with packaging/build_windows.bat (isolated .venv, Python 3.13, pinned deps).
# The bundle carries its own Python and Qt, so it cannot disturb the lathe's
# Python installation or site-packages, and the lathe cannot disturb it.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

drawings = "docs/hardware/schematics"
wiring = os.path.join(ROOT, drawings, "diagnostic-wiring.json")
finder = os.path.join(ROOT, drawings, "finder.html")
replay = os.path.join(ROOT, drawings, "scale-replay.html")
a = Analysis(
    [os.path.join(ROOT, "packaging", "mill_launcher.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "examples"), "examples"),
           (os.path.join(ROOT, "gui", "fonts"), os.path.join("gui", "fonts")),
           (os.path.join(ROOT, "gui", "inspect_codes.json"), "gui")]
          + ([(wiring, drawings)] if os.path.isfile(wiring) else [])
          + ([(finder, drawings)] if os.path.isfile(finder) else [])
          + ([(replay, drawings)] if os.path.isfile(replay) else []),
    hiddenimports=["machine.mock_backend", "machine.live_backend", "gui.manual.sim_panel",
                   "gui.mode_picker", "gui.cam_link", "convmill.link.peer"],
    excludes=["tkinter", "matplotlib", "scipy", "IPython", "pytest", "linuxcnc", "hal"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Industry Mill 3040",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Industry Mill 3040", upx=False)
