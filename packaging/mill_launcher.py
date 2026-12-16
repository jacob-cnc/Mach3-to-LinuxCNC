"""Frozen entry point for the Windows desktop bundle.

No arguments -> mode picker (Offline / LinuxCNC Sim). Arguments are passed
through, so a shortcut can use --mode offline. Live is refused in the bundle.
"""

import sys

from gui.app import main

if __name__ == "__main__":
    argv = sys.argv[1:] or ["--choose-mode"]
    # gui.app checks the parsed mode for the desktop launcher, including --mode=value.
    sys.exit(main(argv, desktop=True))
