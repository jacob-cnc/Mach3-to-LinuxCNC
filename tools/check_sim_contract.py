"""P4.5 static audit of the reviewed SIM subset. Never import or launch the GUI."""
from collections import defaultdict
from pathlib import Path
import ast
import re
import argparse

MODULES = set("""trivkins motmod select8 estop_latch logic or2 mux_generic conv_s32_u32 mux2 and2
debounce edge timedelay not updown scale conv_float_s32 sample_hold flipflop comp wcomp""".split())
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


def panel_contract(peer_names):
    """Both new endpoints must be present together. Keep older captures readable."""
    peer_names = set(peer_names)
    extra = {"cycle-start": "start-up.in", "estop-ok-valid": "start-link.in0"}
    recovery = bool({"wheel-ready.out", "wheel-recovery.in", "wheel-recovery.out"} & peer_names)
    if not recovery and not set(extra.values()).intersection(peer_names):
        return GUI_CONTRACT
    updated = GUI_CONTRACT.copy()
    for signal, peer in extra.items():
        kind, direction, pins = updated[signal]
        updated[signal] = kind, direction, pins + " " + peer
    if recovery:
        kind, direction, pins = updated["jog-enable"]
        updated["jog-enable"] = kind, direction, pins.replace("jog-ok-d.out", "wheel-ready.out")
        updated["wheel-data-valid"] = "BIT", "IN", "wheel-recovery.in"
        updated["wheel-data-stable"] = "BIT", "IN", "wheel-recovery.out wheel-ready.in1"
    return updated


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
    contract = panel_contract(pins)
    if declared.keys() != contract.keys():
        raise ValueError(f"unexpected or missing GUI pins {sorted(declared.keys() ^ contract.keys())}")
    for name, (typ, direction, endpoints) in contract.items():
        if declared[name] != (typ, direction):
            raise ValueError(f"wrong type or direction for {name}")
        actual = {pin for pin, net in pins.items() if net == name}
        if actual != set(endpoints.split()):
            raise ValueError(f"unexpected endpoints for {name}: {sorted(actual)}")


def check_shared_limits(ini, commands):
    """Check only the reviewed SIM model. No hardware mapping is inferred."""
    if ini["HAL", "HALFILE"].count("limits-sim.hal") != 1:
        raise ValueError("missing shared limit HAL file")
    nets = defaultdict(set)
    instances = defaultdict(list)
    functions = []
    for words in commands:
        if words[0] == "net":
            nets[words[1]].update(set(words[2:]) - {"=>", "<=", "<=>"})
        elif words[0] == "loadrt":
            for arg in words[2:]:
                if arg.startswith("names="):
                    instances[words[1]].extend(arg[6:].split(","))
        elif words[0] == "addf":
            functions.append(words[1:])
    for j, axis in enumerate("xyz"):
        joint = f"joint.{j}"
        switch = f"sim-sw-{axis}"
        either = switch + "-any"
        if ini[f"JOINT_{j}", "HOME_SEQUENCE"] != ["0" if axis == "z" else "1"]:
            raise ValueError(f"unexpected SIM home sequence for {axis}")
        for module, name in (("wcomp", switch), ("or2", either)):
            calls = [call for call in functions if call[0] == name]
            if instances[module].count(name) != 1 or calls != [[name, "servo-thread"]]:
                raise ValueError(f"missing or repeated SIM function {name}")
        if functions.index([switch, "servo-thread"]) > functions.index([either, "servo-thread"]):
            raise ValueError(f"SIM switch evaluation order for {axis}")
        expected = {
            axis + "-pos-cmd": {joint + ".motor-pos-cmd", joint + ".motor-pos-fb", switch + ".in"},

            switch + "-over": {switch + ".over", either + ".in1"},
            "sim-limit-" + axis: {either + ".out", joint + ".home-sw-in",
                                   joint + ".pos-lim-sw-in"},
        }
        forbidden = {joint + ".neg-lim-sw-in", switch + ".under", either + ".in0"}
        if any(forbidden & endpoints for endpoints in nets.values()):
            raise ValueError(f"Unexpected negative SIM switch for {axis}")
        for signal, pins in expected.items():
            if nets[signal] != pins:
                raise ValueError(f"unexpected SIM endpoints for {signal}")


def check_wheels(commands):
    """Compare startup HAL with the independent offline wheel expectations."""
    from check_wheel_trace import SCALE
    nets, settings = defaultdict(set), defaultdict(list)
    order = []
    for op, name, *args in commands:
        if op == "net":
            nets[name].update(set(args) - {"=>", "<=", "<=>"})
        elif op == "setp":
            settings[name].append(args)
        elif op == "addf":
            if args == ["servo-thread"]:
                order.append(name)
            elif args[:1] == ["servo-thread"]:
                if len(args) != 2 or not 1 <= int(args[1]) <= len(order) + 1:
                    raise ValueError(f"unsupported servo position for {name}")
                order.insert(int(args[1]) - 1, name)
    expected = {
        "jog-select-code": "jog-select-u.out mux-gen.00.sel-int mux-gen.01.sel-int mux-gen.02.sel-int",
        "jog-scale-incr": "mux-gen.00.out-float jog-scale-mux.in0",
        "jog-scale-vel": "mux-gen.01.out-float jog-scale-mux.in1",
        "jog-select-valid": "mux-gen.02.out-bit jog-ok-c.in1",
        "jog-scale": "jog-scale-mux.out axis.x.jog-scale axis.y.jog-scale axis.z.jog-scale",
    }
    for signal, endpoints in expected.items():
        if nets[signal] != set(endpoints.split()):
            raise ValueError(f"wrong wheel routing on {signal}")
    for index, values in enumerate((SCALE["incremental"], SCALE["velocity"], (1, 1, 1, 1))):
        kind = "bit" if index == 2 else "float"
        for code, target in enumerate((0, *values, 0, 0)):
            pin = f"mux-gen.{index:02}.in-{kind}-{code:02}"
            entries = settings[pin]
            if len(entries) != 1 or len(entries[0]) != 1 or float(entries[0][0]) != target:
                raise ValueError(f"wrong wheel lookup at {pin}")
    muxes = ["mux-gen.00", "mux-gen.01", "mux-gen.02"]
    for name in [*muxes, "jog-select-u", "jog-scale-mux", "motion-controller"]:
        if order.count(name) != 1:
            raise ValueError(f"check servo scheduling for {name}")
    late = [name for name in ["jog-scale-mux", "jog-ok-d"]
            if name in order and order.index(name) > order.index("motion-controller")]
    if late:
        print("Timing review needed. Motion reads prior-cycle wheel inputs:", *late)
    return [name for name in muxes if order.index(name) < order.index("jog-select-u")]


def audit(folder, backend=None, *, shared_limits=False, wheels=False):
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
    startup = []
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
                if key == "HALFILE":
                    startup.append(words)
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
    if shared_limits:
        check_shared_limits(ini, startup)
    if wheels:
        early = check_wheels(startup)
        print("Checked SIM wheel scale routing and 21 lookup entries")
        if early:
            print("Timing review needed. These muxes run before jog-select-u:", *early)
    return len(modules), len(pins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--shared-limits", action="store_true")
    parser.add_argument("--wheels", action="store_true")
    args = parser.parse_args()
    root = args.root
    count, pins = audit(root / "config/sim", root / "machine/live_backend.py",
                        shared_limits=args.shared_limits, wheels=args.wheels)
    if args.shared_limits:
        print("Checked shared SIM limit endpoints, evaluation order and home sequence")
    print("Checked GUI pin declarations and SIM endpoint sets")
    print(f"Static SIM profile: {count} modules and {pins} unique net pins")
