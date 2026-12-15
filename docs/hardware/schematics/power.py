"""Review G power positions. Each dictionary is indexed by physical landing."""
BUSES = {
    "XAC": ("LN", 5), "XPE": (" ", 9), "X5": ("PR", 6),
    "X24A": ("PR", 10), "X24B": ("PR", 10), "XDRV": ("PR", 4),
}
PSU = {
    "PS1": dict(zip("123456", ("L02", "L06", "L01", "L05", "AC4", "AC4N"))),
    "PS2": dict(zip("123456", ("F02", "F04", "F01", "F03", "AC5", "AC5N"))),
    "PS3": {"TB1.1": "PE6", "TB1.2": "AC2N", "TB1.3": "AC2",
            "TB2.1": "DV1", "TB2.2": None, "TB2.3": "DV2", "TB2.4": None},
}
# Ordered from the feed (00) to the last occupied position.
ALLOCATED = {
    "XAC": ["AC0 AC4 AC5 AC2 AC3", "AC0N AC4N AC5N AC2N AC3N"],
    "XPE": ["PE1 PE2 PE3 PE4 PE5 PE6 PE7 PE8"],
    "X5": ["L05 L03 P00.3 P01.3 P02.3", "L06 L04 P00.4 P01.4 P02.4 O00b"],
    "X24A": ["F01 I00 I01 I02 I03 I04 I05 I06 I07", "F02 C01 C03 C05 C07"],
    "X24B": ["F03 I08 I09 I10 I11 I14 I16 I17", "F04 C09 C11 C15 C17"],
    "XDRV": ["DV1 DVXP DVYP DVZP", "DV2 DVXR DVYR DVZR"],
}


FUSES = {"L01": "F1", "L03": "F2", "L05": "F3", "F01": "F4A", "F03": "F4B"}
BREAKERS = {"AC1": "QF0", "AC4": "QF1", "AC5": "QF2", "AC2": "QF3", "AC3": "QF4"}


def check(rows):
    expected = {(tag, pin): path for tag, pins in PSU.items() for pin, path in pins.items()}
    for tag, (rails, count) in BUSES.items():
        for rail, assignments in zip(rails, ALLOCATED[tag], strict=True):
            paths = assignments.split()
            if len(paths) > count + 1:
                raise ValueError(f"{tag} over capacity")
            for i in range(count + 1):
                pin = f"{rail.strip()}{i:02}"
                expected[tag, pin] = paths[i] if i < len(paths) else None
    for tags, description in ((FUSES, "inline fuse"), (BREAKERS, "DIN")):
        assigned = {row[1]: row[3].split()[0] for row in rows if description in row[3]}
        if assigned != tags:
            raise ValueError(f"Check {description} path assignments")
    seen = {}
    for sheet, path, a, via, b, state in rows:
        if sheet in ("E01", "E01B", "E02B") and state != "HOLD":
            raise ValueError(f"{path} power interface requires review")
        for end in (a, b):
            tag, *parts = end.split()
            if tag not in BUSES and tag not in PSU:
                continue
            pos = tag, parts[0] if parts else ""
            if pos in seen or expected.get(pos) != path:
                raise ValueError(f"Duplicate or incorrect terminal {pos} on {path}")
            seen[pos] = path
    missing = [pos for pos, path in expected.items() if path and pos not in seen]
    if missing:
        raise ValueError(f"Missing power paths {missing}")
    return [pos for pos, path in expected.items() if path is None]
