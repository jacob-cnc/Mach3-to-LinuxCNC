"""P2.3 offline cross-check of XYZ limits, observed pitch and a host stress run."""
import argparse
import csv
from fractions import Fraction
import json
import hashlib
import re
from pathlib import Path

import axis_review
import host_review
import scale_review

FIELDS = "axis,run_id,pid_max_output_ips,stepgen_maxvel_ips,decoded_limit_cps,evidence_id".split(",")


def compare(limits, axes, scales, host, period_ns):
    if type(period_ns) is not int or not 0 < host["deadline_ns"] <= period_ns:
        raise ValueError("Expected a positive deadline no longer than the servo period")
    reader = csv.DictReader(limits)
    if reader.fieldnames != FIELDS:
        raise ValueError("Use the capacity worksheet header")
    rows = list(reader)
    if [r["axis"] for r in rows] != list("XYZ") or len(axes) != 3:
        raise ValueError("Expected X Y Z in order")
    result = {}
    holds = []
    if host["margin_ns"] <= 0 or host["findings"]:
        holds.append("Host timing or acquisition requires review")
    for row, motor in zip(rows, axes):
        if None in row or any(not v or v.strip() in ("", "?", "TBD") for v in row.values()):
            raise ValueError("Incomplete capacity worksheet")
        axis = row["axis"]
        if motor["axis"] != axis or row["run_id"] != host["run_id"]:
            raise ValueError(f"{axis} axis or host run mismatch")
        if motor["missing"]:
            raise ValueError(f"{axis} incomplete pulse evidence")
        pid, step, ceiling = (axis_review.positive(k, row[k]) for k in FIELDS[2:5])
        pitch = Fraction(motor["pulses_per_inch"])
        nominal = Fraction(motor["required_hz"])
        feed = nominal / pitch
        if feed >= min(pid, step):
            holds.append(f"{axis} no correction margin at programmed feed")
        if pid > step:
            holds.append(f"{axis} PID can demand more than stepgen permits")
        # Check the full configured hardware ceiling, even if PID is lower.
        peak = step * pitch
        margins = {k: Fraction(v) + nominal - peak for k, v in motor["headroom_hz"].items()}
        if min(margins.values()) <= 0:
            holds.append(f"{axis} pulse ceiling reached or exceeded")
        record = dict(usable_stroke_in=motor["usable_stroke_in"],
                      pulses_per_inch=str(pitch), steplen_ns=motor["steplen_ns"],
                      stepspace_ns=motor["stepspace_ns"], evidence=row["evidence_id"], feed_ips=str(feed),
                      pid_limit_ips=str(pid), stepgen_limit_ips=str(step),
                      correction_margin_ips=str(min(pid, step) - feed),
                      feed_hz=str(nominal), pid_hz=str(pid * pitch), stepgen_hz=str(peak),
                      pulse_margin_hz={k: str(v) for k, v in margins.items()},
                      decoded_limit_cps=str(ceiling), scale_evidence=scales[axis]["evidence"])
        signed = scales[axis]["candidate_counts_per_inch"]
        if scales[axis]["holds"] or not signed:
            holds.append(f"{axis} unresolved F09 observations")
            record["scale_holds"] = scales[axis]["holds"]
        else:
            counts = step * abs(signed)
            record.update(signed_counts_per_inch=signed, decoded_cps=str(counts),
                          count_margin_cps=str(ceiling - counts),
                          counts_per_period=str(counts * period_ns / 10**9))
            if counts >= ceiling:
                holds.append(f"{axis} decoded count ceiling reached or exceeded")
        result[axis] = record
    return dict(servo_period_ns=period_ns, host=host, axes=result, holds=holds)


def literal_reader(raw, holds):
    """Return a literal field checker shared with the pre-install scale survey."""
    values = {}
    section = None
    for n, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        line = line.strip()
        if re.match(r"#\s*include\b", line, re.I) or line.endswith("\\"):
            raise ValueError(f"Unsupported include or continuation at line {n}")
        if not line or line.startswith(("#", ";")):
            continue
        if re.fullmatch(r"\[\w+\]", line):
            section = line[1:-1].upper()
        elif section and "=" in line and not line.startswith("["):
            key, value = line.split("=", 1)
            values.setdefault((section, key.strip().upper()), []).append(value.strip())
        else:
            raise ValueError(f"Unsupported INI syntax at line {n}")

    def check(section, key, expected, mode="exact"):
        items = values.get((section, key), [])
        label = f"[{section}]{key}"
        if len(items) != 1:
            holds.append(f"{label} expected one assignment, found {len(items)}")
            return
        literal = items[0]
        if key == "LINEAR_UNITS":
            ok = literal == expected
        elif not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", literal):
            ok = False
        elif mode == "coordinate":
            return Fraction(literal)
        elif mode == "positive":
            if Fraction(literal) > 0:
                return Fraction(literal)
            ok = False
        elif expected is None:
            ok = False
        else:
            actual, target = Fraction(literal), Fraction(expected)
            if mode == "maximum":
                ok = 0 < actual <= target
            elif mode == "magnitude":
                ok = abs(actual) == target
            else:
                ok = actual == target
        if not ok:
            holds.append(f"{label} found {literal!r}, expected {mode} {expected}")

    return check


def check_ini(report, raw):
    """Compare literal values only. Never expand includes or execute a profile."""
    report["candidate_sha256"] = hashlib.sha256(raw).hexdigest()
    holds = report["holds"]
    check = literal_reader(raw, holds)
    check("TRAJ", "LINEAR_UNITS", "inch")
    check("EMCMOT", "SERVO_PERIOD", report["servo_period_ns"])
    for i, axis in enumerate("XYZ"):
        data = report["axes"][axis]
        joint = f"JOINT_{i}"
        check(joint, "STEP_SCALE", data["pulses_per_inch"], "magnitude")
        check(joint, "ENCODER_SCALE", data.get("signed_counts_per_inch"))
        check(joint, "MAX_OUTPUT", data["pid_limit_ips"])
        check(joint, "STEPGEN_MAXVEL", data["stepgen_limit_ips"])
        check(joint, "STEPLEN", data["steplen_ns"])
        check(joint, "STEPSPACE", data["stepspace_ns"])
        for section in (joint, f"AXIS_{axis}"):
            check(section, "MAX_VELOCITY", data["feed_ips"], "maximum")
        # Project convention: Cartesian XYZ with one joint per axis, inches.
        travel = data["travel_in"] = {}
        stroke = Fraction(data["usable_stroke_in"])
        ranges = {}
        for section in (joint, f"AXIS_{axis}"):
            low, high = (check(section, key, "in inches", "coordinate")
                         for key in ("MIN_LIMIT", "MAX_LIMIT"))
            if low is None or high is None:
                continue
            span = high - low
            travel[section] = dict(low=str(low), high=str(high), span=str(span),
                                   unused_stroke=str(stroke - span))
            if span <= 0:
                holds.append(f"[{section}] limits must increase")
            elif span > stroke:
                holds.append(f"[{section}] span exceeds usable stroke by {span - stroke} in")
            else:
                ranges[section] = (low, high)
        if len(ranges) == 2:
            lo, hi = ranges[joint]
            left, right = ranges[f"AXIS_{axis}"]
            if not lo <= left < right <= hi:
                holds.append(f"{axis} axis limits extend outside joint limits")
        home = check(joint, "HOME", "in inches", "coordinate")
        latch = check(joint, "HOME_OFFSET", "in inches", "coordinate")
        if joint in ranges and home is not None and latch is not None:
            lo, hi = ranges[joint]
            if not lo <= home <= hi:
                holds.append(f"[{joint}] HOME outside joint limits")
            # The latch can lie outside soft limits. Include it once, on either end.
            start, end = min(lo, home, latch), max(hi, home, latch)
            span = end - start
            travel["homing"] = dict(home=str(home), latch=str(latch),
                                    low=str(start), high=str(end), span=str(span),
                                    remaining_stroke=str(stroke - span))
            if span > stroke:
                holds.append(f"[{joint}] homing span exceeds usable stroke by {span - stroke} in")
        planner = check(f"AXIS_{axis}", "MAX_ACCELERATION", "acceleration", "positive")
        motor = check(joint, "MAX_ACCELERATION", "acceleration", "positive")
        step = check(joint, "STEPGEN_MAXACCEL", "finite cap (zero disables it)", "positive")
        if None not in (planner, motor, step):
            margin = step - max(planner, motor)
            data["acceleration_ips2"] = dict(axis=str(planner), joint=str(motor),
                                             stepgen=str(step), margin=str(margin))
            if planner > motor:
                holds.append(f"{axis} axis acceleration exceeds joint acceleration")
            if margin <= 0:
                holds.append(f"{axis} no positive stepgen acceleration margin")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("limits", "axes", "scales", "host"):
        parser.add_argument(name, type=Path)
    for name in ("period-ns", "deadline-ns", "expected-cycles", "count-tolerance"):
        parser.add_argument("--" + name, type=int, required=True)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--candidate-ini", type=Path)
    args = parser.parse_args()
    try:
        with args.axes.open(encoding="utf-8-sig", newline="") as f:
            axes = axis_review.evaluate(f)
        with args.scales.open(encoding="utf-8-sig", newline="") as f:
            scales = scale_review.evaluate(f, args.count_tolerance,
                                           args.log.read_bytes() if args.log else None)
        with args.host.open(encoding="utf-8-sig", newline="") as f:
            host = host_review.review(f, deadline_ns=args.deadline_ns,
                                      expected_cycles=args.expected_cycles)
        with args.limits.open(encoding="utf-8-sig", newline="") as f:
            report = compare(f, axes, scales, host, args.period_ns)
        if args.candidate_ini:
            check_ini(report, args.candidate_ini.read_bytes())
    except (ValueError, OSError, csv.Error, KeyError, TypeError, ZeroDivisionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["holds"])))
