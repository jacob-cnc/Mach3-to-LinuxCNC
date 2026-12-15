"""The logical signal table must match the master I/O register (Codex-owned).

If Codex revises docs/hardware/io-register.md, this test fails until
machine/signals.py is updated, which makes drift visible in the sync check.
"""

import os
import re

from machine.signals import BY_ID, READ_ONLY_DIAGNOSTICS, REGISTER_REVISION, SIGNALS

REGISTER = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "hardware",
                        "io-register.md")


def register_rows():
    rows = {}
    with open(REGISTER, encoding="utf-8") as f:
        text = f.read()
    m = re.search(r"revision (\w+)", text)
    rev = m.group(1) if m else None
    section = text.split("## Signal register", 1)[1].split("## Verification", 1)[0]
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 7 and re.fullmatch(r"[A-Z]\d\d", cells[0]):
            rows[cells[0]] = cells
    return rev, rows


def test_revision_matches():
    rev, _ = register_rows()
    assert rev == REGISTER_REVISION


def test_ids_functions_directions_names_match():
    _, rows = register_rows()
    assert set(rows) == set(BY_ID)
    for s in SIGNALS:
        _id, _sheet, function, direction, _res, name, _check = rows[s.id]
        assert function == s.function, s.id
        assert direction == s.direction.value, s.id
        assert name == s.name, s.id


def test_no_physical_pin_names_in_signal_table():
    for s in SIGNALS:
        assert not re.search(r"TB\d|IN\d|OUT\d|SG\d|PWM\d|hm2", s.name)


def test_outputs_are_read_only():
    # software-interface.md (review D): M01-M06, S01-S02, O00-O03.
    for sid in ("O00", "O03", "M01", "M06", "S01", "S02"):
        assert sid in READ_ONLY_DIAGNOSTICS
    for sid in ("O04", "O05"):                 # spare: not even displayed as outputs
        assert sid not in READ_ONLY_DIAGNOSTICS
