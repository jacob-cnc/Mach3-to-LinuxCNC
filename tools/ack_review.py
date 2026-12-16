"""Summarize an existing SIM acknowledgment trace without loading LinuxCNC."""
import argparse
import json
from pathlib import Path


def read(path):
    with path.open(encoding="utf8") as stream:
        return [json.loads(line) for line in stream]


def review(rows, first=None):
    if not rows:
        raise ValueError("Empty trace")
    if first is not None and (not first or rows[:len(first)] != first or
                              first[-1].get("event") != "poll_after_timeout"):
        raise ValueError("First capture is not a matching prefix ending in a poll")
    stacks, modes = {}, {}
    waits, overlaps, errors, connections = [], [], [], set()
    timeout = poll = None
    pending, captures = {}, []
    for line, row in enumerate(rows, 1):
        event, conn, thread = row["event"], row["connection"], row["thread"]
        if any(type(row[key]) is not int or row[key] < 0
               for key in ("ns", "connection", "thread", "waiting")):
            raise ValueError(f"Invalid counters at line {line}")
        if event == "connected":
            if conn in connections:
                raise ValueError(f"Ambiguous connection at line {line}")
            connections.add(conn)
            modes[conn] = []
            continue
        if conn not in connections:
            raise ValueError(f"Unknown connection at line {line}")
        if event == "poll_after_timeout":
            lines = pending.pop(conn, [])
            # A concurrent poll can be logged before the wait records its end.
            # Preserve unmatched observations without guessing a pairing.
            capture = dict(line=line, connection=conn, timeout_end_lines=lines,
                           connected=row["connected"], freshness=row["freshness"],
                           cached=row["cached"], serial=row["serial"])
            captures.append(capture)
            if timeout and timeout["end_line"] in lines:
                poll = capture
            continue
        stack = stacks.setdefault((conn, thread), [])
        method = row["method"]
        if event == "begin":
            call = dict(line=line, connection=conn, thread=thread, method=method,
                        caller=row["caller"], serial=row["serial"], start_ns=row["ns"])
            if method == "mode":
                call["mode"] = row.get("mode")
                modes[conn].append(call)
                if row["waiting"]:
                    overlaps.append(line)
            if method == "wait_complete":
                call.update(test=row["test"], cached=row["cached"],
                            recent_modes=modes[conn][-2:])
            stack.append(call)
            continue
        if event not in ("end", "error") or not stack:
            raise ValueError(f"Unmatched event at line {line}")
        call = stack.pop()
        if (call["method"] != method or call["caller"] != row["caller"]
                or row["ns"] < call["start_ns"]):
            raise ValueError(f"Broken call sequence at line {line}")
        call.update(end_line=line, elapsed_ns=row["ns"] - call["start_ns"],
                    end_serial=row["serial"])
        if event == "error":
            call["exception"] = row["exception"]
            errors.append(call)
        elif method == "wait_complete":
            call["result"] = row["result"]
            waits.append(call)
            if row["result"] == -1:
                pending.setdefault(conn, []).append(line)
                if timeout is None:
                    timeout = call
    if first is not None and (not captures or captures[0]["line"] != len(first)):
        raise ValueError("First capture does not end at first timeout poll")
    return dict(events=len(rows), connections=len(connections), waits=len(waits),
                timeouts=sum(w["result"] == -1 for w in waits), first_timeout=timeout,
                next_poll=poll, mode_during_wait_lines=overlaps, errors=errors,
                timeout_polls=captures, unpolled_timeout_end_lines=sorted(
                    line for lines in pending.values() for line in lines),
                unfinished=[call for stack in stacks.values() for call in stack])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("--first", type=Path)
    args = parser.parse_args()
    try:
        result = review(read(args.trace), read(args.first) if args.first else None)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
