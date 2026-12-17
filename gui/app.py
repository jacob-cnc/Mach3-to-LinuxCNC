"""Entry point: ``python -m gui.app --mode offline|sim|live``.

The mode is mandatory. There is no default and no automatic fallback.
LIVE additionally requires --confirm-live, because it commands real axes.
``--choose-mode`` (used by the Windows desktop bundle) asks the operator to
pick Offline or LinuxCNC Sim in a dialog; Live is never offered there.
"""

from __future__ import annotations

import argparse
import logging
import sys


def parse_args(argv=None, *, desktop=False):
    p = argparse.ArgumentParser(prog="industry-mill-gui", allow_abbrev=False)
    p.add_argument("--mode", action="append", choices=["offline", "sim", "live"],
                   help="offline = Python mock; sim = LinuxCNC simulation profile; "
                        "live = real machine")
    p.add_argument("--confirm-live", action="store_true",
                   help="required with --mode live")
    p.add_argument("--screenshot", metavar="PNG",
                   help="render the window offscreen to PNG and exit (docs/tests)")
    p.add_argument("--inspect-sheet", metavar="DIR",
                   help="save every tab at 1920x1080 with element names on, plus names.txt, "
                        "then exit")
    p.add_argument("--demo", action="store_true",
                   help="offline only: home, load a demo program and jog before a screenshot")
    p.add_argument("--choose-mode", action="store_true",
                   help="pick offline or sim in a dialog (desktop launcher; never live)")
    args = p.parse_args(argv)
    # The shell launcher supplies the first mode. Never let later arguments override it.
    if args.mode:
        if len(args.mode) != 1:
            p.error("supply --mode only once")
        args.mode = args.mode[0]
    if (desktop or getattr(sys, "frozen", False)) and args.mode == "live":
        p.error("Live mode is not available in the desktop bundle")
    if args.confirm_live and args.mode != "live":
        p.error("--confirm-live requires --mode live")
    if not args.mode and not args.choose_mode:
        p.error("--mode is required (offline, sim or live)")
    if args.mode and args.choose_mode:
        p.error("use either --mode or --choose-mode")
    return args


def main(argv=None, *, desktop=False) -> int:
    args = parse_args(argv, desktop=desktop)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if args.mode == "live" and not args.confirm_live:
        print("Refusing LIVE mode without --confirm-live. LIVE commands real axes.",
              file=sys.stderr)
        return 2
    if args.demo and args.mode != "offline":
        print("--demo is offline only", file=sys.stderr)
        return 2

    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow, apply_theme, enable_lathe_dpi, show_at_lathe_size
    from machine.factory import create_backend

    if not (args.screenshot or args.inspect_sheet):
        from gui import true_size
        true_size.apply(args.mode or "offline")   # picker offers offline/SIM only
    enable_lathe_dpi()                       # before QApplication, as on the lathe
    app = QApplication.instance() or QApplication(sys.argv[:1])
    apply_theme(app)
    if args.choose_mode:
        from gui.mode_picker import pick_mode
        args.mode = pick_mode()
        if args.mode is None:
            return 0
    backend = create_backend(args.mode)
    quiet = bool(args.screenshot or args.inspect_sheet)
    win = MainWindow(backend, start_timer=not quiet, cam_link=not quiet)
    if args.inspect_sheet:
        from gui.inspect_overlay import capture_sheet
        from gui.screenshot import run_demo, settle
        win.resize(1920, 1080)
        win.show()
        if args.demo:
            run_demo(win)
        files = capture_sheet(win, args.inspect_sheet, settle=lambda: settle(win, 0.1))
        if sys.stdout:                        # windowed exe has no console
            print("\n".join(files))
        return 0
    if args.screenshot:
        from gui.screenshot import capture
        capture(win, args.screenshot, demo=args.demo)
        return 0
    show_at_lathe_size(win)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
