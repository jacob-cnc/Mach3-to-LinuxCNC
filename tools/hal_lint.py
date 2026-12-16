#!/usr/bin/env python3
"""HAL lint for the mill (plan P4.5): check a RUNNING HAL netlist.

    python tools/hal_lint.py            # needs halcmd and a running LinuxCNC
    python tools/hal_lint.py --sig sig.txt --pin pin.txt   # saved output

Reads ``halcmd -s show sig`` and ``halcmd -s show pin`` and reports:

errors
  * a signal with more than one writer;
  * a signal with no writer that is not a declared external input (in SIM the
    panel and status inputs are set with halcmd; on the machine Mesa writes
    them). A writerless signal takes the value of the first pin linked to it,
    which is how the first SIM run lost estop-ok-valid (R12);
  * a mill-gui pin that is unlinked or linked to a signal of another name;
  * a pin that must be linked but is not (E-stop enable, tool change);
  * a pin that must stay unlinked but is linked (coolant, review D);
  * iocontrol.0.tool-changed written straight by the GUI instead of through
    the qualified acknowledgement latch (R15).

warnings
  * a signal with a writer and no reader.

It reads only. Exit status 1 when there are errors.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field

# Signals with no HAL writer by design: field inputs (Mesa on the machine,
# halcmd in SIM). Named by register signal names.
EXTERNAL_INPUTS = frozenset({
    "cycle-start", "cycle-pause", "estop-ok", "estop-ok-valid", "vfd-fault",
    "vfd-fault-valid", "probe-work", "probe-tool", "mpg-x", "mpg-y", "mpg-z",
    "jog-select", "rapid-select", "feed-override", "spindle-override",
    "wheel-data-valid",
})
MUST_LINK = ("iocontrol.0.emc-enable-in", "iocontrol.0.tool-change",
             "iocontrol.0.tool-changed", "iocontrol.0.tool-prep-number")
RAW_PROBE_SIGNALS = ("probe-work", "probe-tool")                    # I12, I13 raw
MUST_NOT_LINK = ("iocontrol.0.coolant-flood", "iocontrol.0.coolant-mist")   # review D
GUI_COMP = "mill-gui"


@dataclass
class Signal:
    name: str
    type: str
    writers: list = field(default_factory=list)
    readers: list = field(default_factory=list)


@dataclass
class Pin:
    comp: str
    name: str
    direction: str
    signal: str = ""


def parse_signals(text: str) -> dict:
    sigs = {}
    for raw in text.splitlines():
        parts = raw.split()
        if len(parts) < 3:
            continue
        s = Signal(parts[2], parts[0])
        for arrow, pin in zip(parts[3::2], parts[4::2]):
            if arrow == "<==":
                s.writers.append(pin)
            elif arrow == "==>":
                s.readers.append(pin)
            elif arrow == "<=>":          # IO pin: may write
                s.writers.append(pin)
        sigs[s.name] = s
    return sigs


def parse_pins(text: str) -> dict:
    pins = {}
    for raw in text.splitlines():
        m = re.match(r"\s*(\S+)\s+(\S+)\s+(IN|OUT|I/O)\s+\S+\s+(\S+)(?:\s+(<==|==>|<=>)\s+(\S+))?",
                     raw)
        if m:
            comp, _typ, direction, name, _arrow, sig = m.groups()
            pins[name] = Pin(comp, name, direction, sig or "")
    return pins


@dataclass
class Report:
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def text(self) -> str:
        out = [f"ERROR   {e}" for e in self.errors] + [f"warning {w}" for w in self.warnings]
        out.append(f"{len(self.errors)} error(s), {len(self.warnings)} warning(s)")
        return "\n".join(out)


def lint(sigs: dict, pins: dict, external: frozenset = EXTERNAL_INPUTS,
         gui_required: bool = True) -> Report:
    r = Report()
    for s in sigs.values():
        if len(s.writers) > 1:
            r.errors.append(f"signal {s.name}: {len(s.writers)} writers ({', '.join(s.writers)})")
        if not s.writers and s.name not in external:
            r.errors.append(f"signal {s.name}: no writer; it takes the value of the first "
                            "pin linked to it (R12)")
        if s.writers and not s.readers:
            r.warnings.append(f"signal {s.name}: written by {s.writers[0]} but read by nothing")
    gui = [p for p in pins.values() if p.comp == GUI_COMP]
    if gui_required and not gui:
        r.errors.append(f"no {GUI_COMP} component: start the GUI first")
    for p in gui:
        short = p.name[len(GUI_COMP) + 1:]
        if not p.signal:
            r.errors.append(f"pin {p.name}: not linked to signal {short}")
        elif p.signal != short:
            r.errors.append(f"pin {p.name}: linked to {p.signal}, expected {short}")
    for name in MUST_LINK:
        p = pins.get(name)
        if p is None or not p.signal:
            r.errors.append(f"pin {name}: must be linked")
    for name in MUST_NOT_LINK:
        p = pins.get(name)
        if p is not None and p.signal:
            r.errors.append(f"pin {name}: linked to {p.signal}; review D keeps it unlinked")
    pi = pins.get("motion.probe-input")
    if pi is not None and pi.signal in RAW_PROBE_SIGNALS:
        r.errors.append(f"motion.probe-input is linked straight to {pi.signal}: only the "
                        "device chosen by probe-select may reach it (R17)")
    tc = pins.get("iocontrol.0.tool-changed")
    if tc is not None and tc.signal:
        writers = sigs.get(tc.signal, Signal(tc.signal, "bit")).writers
        if any(w.startswith(GUI_COMP + ".") for w in writers):
            r.errors.append("iocontrol.0.tool-changed is written by the GUI directly: a level "
                            "left high completes the next M6 (R15)")
    return r


def halcmd(*args: str) -> str:
    return subprocess.run(["halcmd", "-s", *args], capture_output=True, text=True,
                          check=True).stdout


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--sig", help="saved 'halcmd -s show sig' output")
    ap.add_argument("--pin", help="saved 'halcmd -s show pin' output")
    ap.add_argument("--no-gui", action="store_true", help="do not require the mill-gui pins")
    a = ap.parse_args(argv)
    sig_text = open(a.sig).read() if a.sig else halcmd("show", "sig")
    pin_text = open(a.pin).read() if a.pin else halcmd("show", "pin")
    rep = lint(parse_signals(sig_text), parse_pins(pin_text), gui_required=not a.no_gui)
    print(rep.text())
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
