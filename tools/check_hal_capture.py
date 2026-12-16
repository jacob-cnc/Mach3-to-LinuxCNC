"""Compare paired saved halcmd -s reports with the reviewed SIM GUI contract."""
import argparse
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path

from check_sim_contract import panel_contract


PREFIX = "mill-gui."

# Non-GUI output pins in the reviewed SIM profile. The flipflop latch
# has a separate I/O declaration in the LinuxCNC 2.9.4 pin report.
PEER_WRITERS = {
    "probe-work": "sim-work-any.or",
    "probe-tool": "sim-tool-setter.out",
    "jog-enable": "jog-ok-d.out",
    "mill-start-request": "start-requests.count",
    "tool-change-request": "iocontrol.0.tool-change",
    "tool-change-number": "iocontrol.0.tool-prep-number",
    "probe-fault": "probe-fault-or.out",
}


def audit_capture(pin_text, signal_text):
    """Check topology only. Consecutive reports can legitimately differ in value."""
    pins = {}
    peers = {}
    contract = panel_contract(parts[4] for line in pin_text.splitlines()
                              if len(parts := line.split()) >= 5)
    writers = PEER_WRITERS.copy()
    if "wheel-data-stable" in contract:
        writers.update({"wheel-data-stable": "wheel-recovery.out", "jog-enable": "wheel-ready.out"})
    required = {p for _, _, group in contract.values() for p in group.split()}
    for line in pin_text.splitlines():
        fields = line.split()
        if len(fields) >= 5 and fields[4] in required:
            name = fields[4]
            if name in peers or len(fields) != 7:
                raise ValueError(f"duplicate or unlinked peer: {name}")
            _, kind, direction, _, _, arrow, signal = fields
            if {"IN": "<==", "OUT": "==>", "I/O": "<=>"}.get(direction) != arrow:
                raise ValueError(f"invalid peer direction: {name}")
            peers[name] = (kind.upper(), signal, arrow)
            continue
        if (len(fields) >= 7 and fields[6] in contract
                and not fields[4].startswith(PREFIX)):
            raise ValueError(f"unexpected peer on GUI signal: {line}")
        if not fields or (fields[0] != "mill-gui" and PREFIX not in line):
            continue
        if len(fields) != 7:
            raise ValueError(f"unlinked or malformed GUI pin: {line}")
        owner, kind, direction, _, name, arrow, signal = fields
        if owner != "mill-gui" or name != PREFIX + signal or signal not in contract:
            raise ValueError(f"unexpected GUI pin or link: {line}")
        if signal in pins:
            raise ValueError(f"duplicate GUI pin: {name}")
        typ, expected, _ = contract[signal]
        if (kind.upper(), direction, arrow) != (typ, expected, "<==" if expected == "IN" else "==>"):
            raise ValueError(f"GUI pin type or direction mismatch: {name}")
        pins[signal] = name
    if contract.keys() != pins.keys():
        raise ValueError(f"missing GUI pins: {sorted(contract.keys() - pins.keys())}")

    seen = set()
    for line in signal_text.splitlines():
        fields = line.split()
        if len(fields) < 3 or fields[2] not in contract:
            if PREFIX in line or required.intersection(fields[3:]):
                raise ValueError(f"unexpected GUI signal: {line}")
            continue
        kind, _, signal, *links = fields
        if signal in seen:
            raise ValueError(f"duplicate signal: {signal}")
        seen.add(signal)
        typ, direction, endpoints = contract[signal]
        if kind.upper() != typ or len(links) % 2:
            raise ValueError(f"malformed or mistyped signal: {signal}")
        arrows = {}
        for arrow, pin in zip(links[::2], links[1::2]):
            if arrow not in ("<==", "==>", "<=>") or pin in arrows:
                raise ValueError(f"invalid or duplicate endpoint: {signal} {pin}")
            arrows[pin] = arrow
        if arrows.get(pins[signal]) != ("==>" if direction == "IN" else "<=="):
            raise ValueError(f"missing or reversed GUI endpoint: {signal}")
        if set(arrows) != set(endpoints.split()) | {pins[signal]}:
            raise ValueError(f"unexpected signal endpoints: {signal}")
        for name in endpoints.split():
            reverse = {"==>": "<==", "<==": "==>", "<=>": "<=>"}[arrows[name]]
            if peers.get(name) != (typ, signal, reverse):
                raise ValueError(f"missing or inconsistent peer: {name}")
            expected = "==>" if writers.get(signal) == name else "<=="
            if (signal, name) == ("tool-change-acked", "tc-ack-latch.out"):
                expected = "<=>"
            if reverse != expected:
                raise ValueError(f"unexpected peer direction: {name} on {signal}")
    if seen != contract.keys():
        raise ValueError(f"missing signals: {sorted(contract.keys() - seen)}")
    return len(seen)


def audit_pair(folder):
    def unique_fields(pairs):
        fields = {}
        for key, value in pairs:
            if key in fields:
                raise ValueError(f"duplicate capture metadata field: {key}")
            fields[key] = value
        return fields

    metadata = json.loads((folder / "pair.json").read_text(encoding="utf8"),
                          object_pairs_hook=unique_fields)
    if not isinstance(metadata, dict) or set(metadata) != {"signals.txt", "pins.txt"}:
        raise ValueError("Incomplete capture metadata")
    reports = {}
    previous = None
    for name in ("signals.txt", "pins.txt"):
        entry = metadata[name]
        if not isinstance(entry, dict):
            raise ValueError(f"Invalid metadata for {name}")
        for key in ("start", "finish"):
            value = entry.get(key)
            if not isinstance(value, str):
                raise ValueError(f"Missing {key} for {name}")
            stamp = datetime.fromisoformat(value)
            if stamp.utcoffset() != timedelta(0) or (previous and stamp < previous):
                raise ValueError(f"Expected ordered UTC timestamps for {name}")
            previous = stamp
        data = (folder / name).read_bytes()
        if sha256(data).hexdigest() != entry.get("sha256"):
            raise ValueError(f"Capture digest mismatch for {name}")
        reports[name] = data.decode("utf-8-sig")
    return audit_capture(reports["pins.txt"], reports["signals.txt"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pin", type=Path)
    parser.add_argument("--sig", type=Path)
    parser.add_argument("--pair", type=Path, help="Test 29 directory with pair.json")
    args = parser.parse_args()
    if args.pair and (args.pin or args.sig) or not args.pair and not (args.pin and args.sig):
        parser.error("Supply --pair DIR or both --pin and --sig")
    try:
        if args.pair:
            count = audit_pair(args.pair)
        else:
            count = audit_capture(args.pin.read_text(encoding="utf-8-sig"),
                                  args.sig.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Matched {count} GUI pins and signal endpoint sets in saved SIM reports")
