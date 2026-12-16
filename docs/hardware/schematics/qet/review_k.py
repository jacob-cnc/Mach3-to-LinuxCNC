"""Refresh E06B text on the archived review J background. No native CAD export."""
from pathlib import Path
import xml.etree.ElementTree as ET

import pymupdf
from roundtrip import Label
from check_pdf import check

root = Path(__file__).resolve().parent
master = root / "3040.qet"
target = root / "3040-Review-K.pdf"
sheet = ET.parse(master).findall("diagram")[10]
assert sheet.get("title").startswith("E06B ") and sheet.get("indexrev") == "K"
notes = {int(n.get("y")): "".join(Label(n.get("text")).parts)
         for n in sheet.findall("inputs/input")}
with pymupdf.open(root / "3040-Review-J.pdf") as doc:
    page = doc[10]
    spans = [s for b in page.get_text("dict")["blocks"]
             for line in b.get("lines", []) for s in line["spans"]]
    changes = []
    for s in spans:
        old = s["text"]
        key = old.split(" ")[0]
        if key in ("I12", "I13", "C13"):
            y = dict(I12=525, I13=595, C13=665)[key]
            changes.append((s["origin"], notes[y], 10, "helv", (0.65, .24, 0)))
            changes.append(((267, s["origin"][1]+14), notes[y+27], 9, "helv", (.1, .22, .32)))
        elif "NOT FOR WIRING" in old:
            changes.append((s["origin"], notes[38], 11, "hebo", (.65, .24, 0)))
        elif "REVIEW J" in old:
            changes.append((s["origin"], old.replace("REVIEW J", "REVIEW K"),
                            9, "hebo", (0, .38, .36)))
        else:
            continue
        page.add_redact_annot(s["bbox"], fill=False)
    assert len(changes) == 8
    page.apply_redactions()
    for origin, text, size, font, color in changes:
        if origin[0] == 267:
            assert pymupdf.get_text_length(text, fontname=font, fontsize=size) < 340
        page.insert_text(origin, text, fontname=font, fontsize=size, color=color)
    doc.save(target, garbage=4, deflate=True, no_new_id=True)
check(master, target)
