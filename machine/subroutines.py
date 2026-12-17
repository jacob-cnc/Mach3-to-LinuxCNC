"""CAM pattern subroutines: the one O-word form the mill accepts.

Conversational Mill posts a linear or grid pattern as one parameter
subroutine (Jacob 2026-12-17, "parameter subroutine is okay"; exact rules in
Conversational-Mill agent-sync/claude-cam.md Q8)::

    o100 sub
    G0 Z0.5
    X[#1+1.625] Y[#2+1.5]
    G3 X[#1+1.6875] Y[#2+1.5] Z-0.01 I-0.0625 J0
    ...
    o100 endsub
    o100 call [0] [0]
    o100 call [0] [-3]

Accepted, and nothing else:

* ``oN sub`` / ``oN endsub`` at the top level, N >= 100, each N defined
  once, no nesting, defined before its first call;
* ``oN call [dx] [dy]`` with exactly two literal bracketed numbers, at the
  top level (LinuxCNC keeps the caller's #1/#2 for an omitted argument, so
  a short call could run elsewhere than it previews: Codex R23 review);
* inside a sub, X and Y may be written ``X[#1+n]``, ``X[#1-n]``,
  ``Y[#2+n]``, ``Y[#2-n]`` (n a plain decimal). I, J and every other word
  stay literal. No other parameter, expression or O-word anywhere.

``flatten`` turns such a program into plain literal lines, each mapped back to
its source line: the definition is skipped where it stands (LinuxCNC does not
run it there) and each call is replaced by the body with #1/#2 substituted.
The subset scan, the preview, the offline mock and Run from line all read
the flattened program, so they see exactly the motion LinuxCNC runs. Values
are added in decimal, so ``X[#1+1.625]`` with ``[0.1]`` reads as X1.725.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

SUB_MIN = 100
_PAREN = re.compile(r"\([^)]*\)")
_NUM = r"(?:\d+\.?\d*|\.\d+)"
_SUB = re.compile(r"(?i)^o\s*(\d+)\s*(sub|endsub)$")
_CALL = re.compile(rf"(?i)^o\s*(\d+)\s*call((?:\s*\[\s*[-+]?{_NUM}\s*\])*)$")
_ARG = re.compile(rf"\[\s*([-+]?{_NUM})\s*\]")
_EXPR = re.compile(rf"(?i)([XY])\s*\[\s*#\s*([12])\s*([-+])\s*({_NUM})\s*\]")
_OWORD = re.compile(r"(?i)^(?:N\s*\d+\s*)?O")


def _code(raw: str) -> str:
    return _PAREN.sub(" ", raw).split(";", 1)[0].strip()


def _dec(v: Decimal) -> str:
    s = format(v, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


@dataclass
class Flat:
    """A program with its pattern calls expanded."""
    lines: list                       # literal lines, in run order
    source: list                      # 1-based source line of each entry
    in_call: list                     # call line where the line runs inside a call, else None
    problems: list = field(default_factory=list)   # (source line, reason)
    subs: dict = field(default_factory=dict)       # N -> (sub line, endsub line)
    calls: list = field(default_factory=list)      # source lines of calls
    call_index: dict = field(default_factory=dict)  # call line -> first flattened index

    @property
    def text(self) -> str:
        return "\n".join(self.lines) + ("\n" if self.lines else "")

    def first_index(self, source_line: int) -> Optional[int]:
        """0-based index of the first flattened line from ``source_line``
        (a call line: the first line of its expansion)."""
        if source_line in self.call_index:
            return self.call_index[source_line]
        return next((i for i, s in enumerate(self.source) if s == source_line), None)


def has_owords(text: str) -> bool:
    return any(_OWORD.match(_code(raw)) for raw in text.splitlines())


def _substitute(code_line: str, args: tuple) -> str:
    def rep(m):
        val = args[int(m.group(2)) - 1] + (Decimal(m.group(4)) if m.group(3) == "+"
                                           else -Decimal(m.group(4)))
        return f"{m.group(1)}{_dec(val)}"
    return _EXPR.sub(rep, code_line)


def flatten(text: str) -> Flat:
    raw_lines = text.splitlines()
    flat = Flat([], [], [])
    bodies: dict = {}                 # N -> [(source line, text)]
    current: Optional[int] = None     # N of the sub being defined
    for n, raw in enumerate(raw_lines, 1):
        code = _code(raw)
        if current is not None:
            m = _SUB.match(code)
            if m and m.group(2).lower() == "endsub":
                if int(m.group(1)) != current:
                    flat.problems.append((n, f"o{m.group(1)} endsub does not close o{current} sub"))
                flat.subs[current] = (flat.subs[current][0], n)
                current = None
                continue
            if _OWORD.match(code):
                flat.problems.append((n, "O-word inside a subroutine (no nesting or flow)"))
                continue
            masked = _EXPR.sub("", code)
            if re.search(r"[#\[\]<>]", masked):
                flat.problems.append((n, "inside a subroutine only X[#1+n] and Y[#2+n] "
                                         "(or -n) are allowed"))
                continue
            if any(m.group(1).upper() == "X" and m.group(2) != "1"
                   or m.group(1).upper() == "Y" and m.group(2) != "2"
                   for m in _EXPR.finditer(code)):
                flat.problems.append((n, "X uses #1 and Y uses #2"))
                continue
            bodies[current].append((n, raw))
            continue
        if not _OWORD.match(code):
            flat.lines.append(raw)
            flat.source.append(n)
            flat.in_call.append(None)
            continue
        m = _SUB.match(code)
        if m:
            num = int(m.group(1))
            if m.group(2).lower() == "endsub":
                flat.problems.append((n, f"o{num} endsub without o{num} sub"))
            elif num < SUB_MIN:
                flat.problems.append((n, f"subroutine numbers start at o{SUB_MIN}"))
            elif num in flat.subs:
                flat.problems.append((n, f"o{num} is defined twice"))
            else:
                flat.subs[num] = (n, None)
                bodies[num] = []
                current = num
            continue
        m = _CALL.match(code)
        if m:
            num = int(m.group(1))
            args = [Decimal(a) for a in _ARG.findall(m.group(2))]
            if len(args) != 2:
                flat.problems.append((n, "a pattern call needs exactly two arguments [dx] [dy]"))
            elif num not in flat.subs or flat.subs[num][1] is None:
                flat.problems.append((n, f"o{num} call before o{num} sub ... endsub"))
            else:
                flat.calls.append(n)
                flat.call_index[n] = len(flat.lines)
                for src, body_raw in bodies[num]:
                    flat.lines.append(_substitute(body_raw, tuple(args)))
                    flat.source.append(src)
                    flat.in_call.append(n)
            continue
        flat.problems.append((n, "O-word other than a pattern subroutine sub/endsub/call"))
    if current is not None:
        flat.problems.append((flat.subs[current][0], f"o{current} sub has no endsub"))
    return flat


def sub_definitions(text: str, before_line: int) -> list:
    """(first line, lines) of every sub defined before ``before_line``,
    verbatim, for a resume file to define them again."""
    flat = flatten(text)
    raw = text.splitlines()
    return [(a, raw[a - 1:b]) for a, b in sorted(flat.subs.values())
            if b is not None and b < before_line]
