"""P4.5 static audit of the reviewed SIM subset. Never import or launch the GUI."""
from collections import defaultdict
from pathlib import Path
import ast
import re
import sys

MODULES = set("""trivkins motmod select8 logic or2 mux_generic conv_s32_u32 mux2 and2
debounce edge not updown scale conv_float_s32 sample_hold flipflop comp wcomp""".split())
PINS = {"debounce.0.0.in": "cycle-start", "debounce.0.1.in": "cycle-pause",
        "motion.probe-input": "probe-input", "motion.digital-in-00": "probe-input"}


# R17 signal assignments reviewed against the SIM panel in d688771.
PINS.update({
    "probe-sel.sel": "probe-select",
    "probe-sel.out0": "probe-sel-none",
    "probe-sel-ok-a.in0": "probe-sel-none",
    "probe-sel.out1": "probe-sel-work",
    "probe-work-sel.in0": "probe-sel-work",
    "probe-sel-ok-a.in1": "probe-sel-work",
    "probe-wrong-a.in0": "probe-sel-work",
    "probe-sel.out2": "probe-sel-tool",
    "probe-tool-sel.in0": "probe-sel-tool",
    "probe-sel-ok-b.in1": "probe-sel-tool",
    "probe-wrong-b.in0": "probe-sel-tool",
    "probe-work-sel.in1": "probe-work",
    "probe-wrong-b.in1": "probe-work",
    "probe-tool-sel.in1": "probe-tool",
    "probe-wrong-a.in1": "probe-tool",
    "probe-work-sel.out": "probe-work-selected",
    "probe-any.in0": "probe-work-selected",
    "probe-tool-sel.out": "probe-tool-selected",
    "probe-any.in1": "probe-tool-selected",
    "probe-any.out": "probe-input",
    "probe-sel-ok-a.out": "probe-sel-ok-1",
    "probe-sel-ok-b.in0": "probe-sel-ok-1",
    "probe-sel-ok-b.out": "probe-sel-valid",
    "probe-sel-invalid.in": "probe-sel-valid",
    "probe-wrong-a.out": "probe-wrong-work",
    "probe-wrong.in0": "probe-wrong-work",
    "probe-wrong-b.out": "probe-wrong-tool",
    "probe-wrong.in1": "probe-wrong-tool",
    "probe-wrong.out": "probe-wrong-device",
    "probe-fault-or.in0": "probe-wrong-device",
    "probe-sel-invalid.out": "probe-sel-bad",
    "probe-fault-or.in1": "probe-sel-bad",
    "probe-fault-or.out": "probe-fault",
    "halui.abort": "probe-fault",
})


# Reviewed SIM signal endpoints at 6f14f21. Directions are relative to the GUI.
GUI_CONTRACT = {
    "estop-ok": ("BIT", "IN", "estop-chain.in-00 jog-ok-d.in1"),
    "estop-ok-valid": ("BIT", "IN", "estop-valid-sink.in0"),
    "vfd-fault": ("BIT", "IN", "status-sink.in0"),
    "vfd-fault-valid": ("BIT", "IN", "status-sink.in1"),
    "cycle-start": ("BIT", "IN", "debounce.0.0.in"),
    "cycle-pause": ("BIT", "IN", "debounce.0.1.in"),
    "probe-work": ("BIT", "IN", "probe-work-sel.in1 probe-wrong-b.in1 sim-work-any.or"),
    "probe-tool": ("BIT", "IN", "probe-tool-sel.in1 probe-wrong-a.in1 sim-tool-setter.out"),
    "mpg-x": ("S32", "IN", "axis.x.jog-counts"),
    "mpg-y": ("S32", "IN", "axis.y.jog-counts"),
    "mpg-z": ("S32", "IN", "axis.z.jog-counts"),
    "jog-select": ("S32", "IN", "jog-select-u.in"),
    "rapid-select": ("S32", "IN", "rapid-hold.in rapid-select-raw-u.in"),
    "feed-override": ("FLOAT", "IN", "feed-pct.in"),
    "spindle-override": ("FLOAT", "IN", "spindle-pct.in"),
    "jog-enable": ("BIT", "IN", "axis.x.jog-enable axis.y.jog-enable axis.z.jog-enable jog-ok-d.out"),
    "mill-start-request": ("S32", "IN", "start-requests.count"),
    "mill-jog-vel-mode": ("BIT", "OUT", "axis.x.jog-vel-mode axis.y.jog-vel-mode axis.z.jog-vel-mode jog-scale-mux.sel"),
    "mill-single-block": ("BIT", "OUT", "single-block-n.in start-step-b.in1"),
    "tool-change-request": ("BIT", "IN", "iocontrol.0.tool-change tc-request-n.in"),
    "tool-change-number": ("S32", "IN", "iocontrol.0.tool-prep-number"),
    "tool-changed": ("BIT", "OUT", "tc-ack-edge.in"),
    "tool-change-acked": ("BIT", "IN", "iocontrol.0.tool-changed tc-ack-latch.out"),
    "probe-select": ("S32", "OUT", "probe-sel.sel"),
    "probe-fault": ("BIT", "IN", "halui.abort probe-fault-or.out"),
}


def check_gui(source, pins):
    tree = ast.parse(source)
    values = [node.value for node in tree.body if isinstance(node, ast.Assign)
              and any(isinstance(t, ast.Name) and t.id == "GUI_PINS" for t in node.targets)]
    if len(values) != 1:
        raise ValueError("expected one literal GUI_PINS assignment")
    declared = {}
    for name, typ, direction in ast.literal_eval(values[0]):
        if name in declared:
            raise ValueError(f"duplicate GUI pin {name}")
        declared[name] = (typ, direction)
    if declared.keys() != GUI_CONTRACT.keys():
        raise ValueError(f"unexpected or missing GUI pins {sorted(declared.keys() ^ GUI_CONTRACT.keys())}")
    for name, (typ, direction, endpoints) in GUI_CONTRACT.items():
        if declared[name] != (typ, direction):
            raise ValueError(f"wrong type or direction for {name}")
        actual = {pin for pin, net in pins.items() if net == name}
        if actual != set(endpoints.split()):
            raise ValueError(f"unexpected endpoints for {name}: {sorted(actual)}")


def audit(folder, backend=None):
    folder = Path(folder).resolve()
    ini = defaultdict(list)
    section = ""
    for raw in (folder / "industry-mill-sim.ini").read_text(encoding="utf-8-sig").splitlines():
        if raw.strip().upper().startswith("#INCLUDE"):
            raise ValueError("INI include needs review")
        line = raw.partition("#")[0].strip()
        if line.startswith("["):
            section = line.strip("[]").upper()
        elif "=" in line:
            key, value = line.split("=", 1)
            ini[section, key.strip().upper()].append(value.strip())

    for section, key, value in [("MILL_GUI", "PROFILE", "sim"), ("TRAJ", "LINEAR_UNITS", "inch")]:
        if ini[section, key] != [value]:
            raise ValueError(f"missing or conflicting {key}")
    modules, pins = set(), {}
    if not ini["HAL", "HALFILE"] or ini["HAL", "HALCMD"]:
        raise ValueError("review HAL entry points")
    for key in ("HALFILE", "POSTGUI_HALFILE", "SHUTDOWN"):
        for name in ini["HAL", key]:
            path = (folder / name).resolve()
            if not path.is_relative_to(folder) or path.suffix != ".hal":
                raise ValueError("unreviewed HAL path " + name)
            for n, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
                words = raw.partition("#")[0].split()
                if not words:
                    continue
                where = f"{name}:{n}"
                if words[0] not in {"loadrt", "net", "setp", "sets", "addf"} or len(words) < 2:
                    raise ValueError(f"{where} unreviewed command")
                if any("iocontrol.0.coolant-" in w.lower() for w in words):
                    raise ValueError(f"{where} manual coolant must stay unlinked")
                if words[0] == "loadrt":
                    module = words[1]
                    ref = re.fullmatch(r"\[(\w+)\](\w+)", module)
                    if ref:
                        values = ini[ref.groups()]
                        if len(values) != 1 or not values[0]:
                            raise ValueError(f"{where} ambiguous module")
                        module = values[0].split()[0]
                    if module not in MODULES or module in modules:
                        raise ValueError(f"{where} unexpected or duplicate module {module}")
                    modules.add(module)
                if words[0] == "net":
                    for pin in words[2:]:
                        if pin in ("=>", "<=", "<=>"):
                            continue
                        if pin in pins:
                            raise ValueError(f"{where} duplicate net pin {pin}")
                        pins[pin] = words[1]
    if not {"trivkins", "motmod", "select8"} <= modules:
        raise ValueError("missing motion or probe selector modules")
    for pin, signal in PINS.items():
        if pins.get(pin) != signal:
            raise ValueError(f"missing or misassigned {signal} on {pin}")
    if backend is not None:
        check_gui(backend.read_bytes(), pins)
    return len(modules), len(pins)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    count, pins = audit(root / "config/sim", root / "machine/live_backend.py")
    print(f"Checked {len(GUI_CONTRACT)} GUI pin declarations and SIM endpoint sets")
    print(f"Static SIM profile: {count} modules and {pins} unique net pins")
