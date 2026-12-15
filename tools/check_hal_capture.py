"""Compare paired saved halcmd -s reports with the reviewed SIM GUI contract."""
import argparse
from pathlib import Path

from check_sim_contract import GUI_CONTRACT


PREFIX = "mill-gui."

# Non-GUI writers in the reviewed 3bc1e62 SIM profile. Other peer pins
# consume the signal. Some SIM inputs are set directly and have no writer.
PEER_WRITERS = {
    "probe-work": "sim-work-any.or",
    "probe-tool": "sim-tool-setter.out",
    "jog-enable": "jog-ok-d.out",
    "mill-start-request": "start-requests.count",
    "tool-change-request": "iocontrol.0.tool-change",
    "tool-change-number": "iocontrol.0.tool-prep-number",
    "tool-change-acked": "tc-ack-latch.out",
    "probe-fault": "probe-fault-or.out",
}


def audit_capture(pin_text, signal_text):
    """Check topology only. Consecutive reports can legitimately differ in value."""
    pins = {}
    peers = {}
    required = {p for _, _, group in GUI_CONTRACT.values() for p in group.split()}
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
        if (len(fields) >= 7 and fields[6] in GUI_CONTRACT
                and not fields[4].startswith(PREFIX)):
            raise ValueError(f"unexpected peer on GUI signal: {line}")
        if not fields or (fields[0] != "mill-gui" and PREFIX not in line):
            continue
        if len(fields) != 7:
            raise ValueError(f"unlinked or malformed GUI pin: {line}")
        owner, kind, direction, _, name, arrow, signal = fields
        if owner != "mill-gui" or name != PREFIX + signal or signal not in GUI_CONTRACT:
            raise ValueError(f"unexpected GUI pin or link: {line}")
        if signal in pins:
            raise ValueError(f"duplicate GUI pin: {name}")
        typ, expected, _ = GUI_CONTRACT[signal]
        if (kind.upper(), direction, arrow) != (typ, expected, "<==" if expected == "IN" else "==>"):
            raise ValueError(f"GUI pin type or direction mismatch: {name}")
        pins[signal] = name
    if GUI_CONTRACT.keys() != pins.keys():
        raise ValueError(f"missing GUI pins: {sorted(GUI_CONTRACT.keys() - pins.keys())}")

    seen = set()
    for line in signal_text.splitlines():
        fields = line.split()
        if len(fields) < 3 or fields[2] not in GUI_CONTRACT:
            if PREFIX in line or required.intersection(fields[3:]):
                raise ValueError(f"unexpected GUI signal: {line}")
            continue
        kind, _, signal, *links = fields
        if signal in seen:
            raise ValueError(f"duplicate signal: {signal}")
        seen.add(signal)
        typ, direction, endpoints = GUI_CONTRACT[signal]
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
            expected = "==>" if PEER_WRITERS.get(signal) == name else "<=="
            if reverse != expected:
                raise ValueError(f"unexpected peer direction: {name} on {signal}")
    if seen != GUI_CONTRACT.keys():
        raise ValueError(f"missing signals: {sorted(GUI_CONTRACT.keys() - seen)}")
    return len(seen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pin", type=Path, required=True)
    parser.add_argument("--sig", type=Path, required=True)
    args = parser.parse_args()
    try:
        count = audit_capture(args.pin.read_text(encoding="utf-8-sig"),
                              args.sig.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"Matched {count} GUI pins and signal endpoint sets in saved SIM reports")
