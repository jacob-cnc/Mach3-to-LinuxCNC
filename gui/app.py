"""Entry point: ``python -m gui.app --mode offline|sim|live``.

The mode is mandatory. There is no default and no automatic fallback.
LIVE additionally requires --confirm-live, because it commands real axes.
"""

from __future__ import annotations

import argparse
import logging
import sys


def parse_args(argv=None):
    p = argparse.ArgumentParser(prog="industry-mill-gui")
    p.add_argument("--mode", required=True, choices=["offline", "sim", "live"],
                   help="offline = Python mock; sim = LinuxCNC simulation profile; "
                        "live = real machine")
    p.add_argument("--confirm-live", action="store_true",
                   help="required with --mode live")
    p.add_argument("--screenshot", metavar="PNG",
                   help="render the window offscreen to PNG and exit (docs/tests)")
    p.add_argument("--demo", action="store_true",
                   help="offline only: home, load a demo program and jog before a screenshot")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if args.mode == "live" and not args.confirm_live:
        print("Refusing LIVE mode without --confirm-live. LIVE commands real axes.",
              file=sys.stderr)
        return 2
    if args.demo and args.mode != "offline":
        print("--demo is offline only", file=sys.stderr)
        return 2

    from PyQt5.QtWidgets import QApplication
    from gui.main_window import MainWindow, apply_theme
    from machine.factory import create_backend

    app = QApplication.instance() or QApplication(sys.argv[:1])
    apply_theme(app)
    backend = create_backend(args.mode)
    win = MainWindow(backend, start_timer=not args.screenshot)
    if args.screenshot:
        from gui.screenshot import capture
        capture(win, args.screenshot, demo=args.demo)
        return 0
    win.showMaximized()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
