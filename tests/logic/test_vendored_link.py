"""The vendored CAM link package matches its pin (convmill/VENDORED.md)."""

import hashlib
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..", "..", "convmill")


def test_vendored_files_match_the_recorded_hashes():
    table = open(os.path.join(ROOT, "VENDORED.md"), encoding="utf-8").read()
    pins = dict(re.findall(r"\| `(link/[\w.]+)` \| `([0-9a-f]{64})` \|", table))
    on_disk = sorted(f"link/{n}" for n in os.listdir(os.path.join(ROOT, "link"))
                     if n.endswith(".py"))
    assert sorted(pins) == on_disk
    for rel, sha in pins.items():
        with open(os.path.join(ROOT, rel), "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == sha, rel


def test_link_package_imports_nothing_else_from_convmill():
    for name in os.listdir(os.path.join(ROOT, "link")):
        if name.endswith(".py"):
            text = open(os.path.join(ROOT, "link", name), encoding="utf-8").read()
            for mod in re.findall(r"from (convmill\.[\w.]+) import", text):
                assert mod.startswith("convmill.link"), (name, mod)
