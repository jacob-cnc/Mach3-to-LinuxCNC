"""Check native QET PDF text against the master. Requires PyMuPDF."""
from pathlib import Path
import xml.etree.ElementTree as ET

import pymupdf
from roundtrip import Label

ROOT = Path(__file__).resolve().parent


def compact(text):
    return "".join(text.split())


def check(master, export):
    diagrams = ET.parse(master).findall("diagram")
    notes = wires = 0
    with pymupdf.open(export) as pdf:
        if len(pdf) != len(diagrams) or not diagrams:
            raise ValueError("folio count mismatch")
        for number, (page, diagram) in enumerate(zip(pdf, diagrams), 1):
            text = compact(page.get_text())
            words = {w[4] for w in page.get_text("words")}
            if page.rect.width <= page.rect.height or compact(diagram.attrib["title"]) not in text:
                raise ValueError(f"page {number} title or orientation")
            for node in diagram.findall("inputs/input"):
                label = compact("".join(Label(node.attrib["text"]).parts))
                if label not in text:
                    raise ValueError(f"page {number} missing annotation {label}")
                notes += 1
            for node in diagram.findall("conductors/conductor"):
                wire = node.attrib["num"]
                if wire not in words:
                    raise ValueError(f"page {number} missing wire {wire}")
                wires += 1
    print(f"Matched {len(diagrams)} landscape folios, {notes} annotations and {wires} conductor IDs")


if __name__ == "__main__":
    check(ROOT / "3040.qet", ROOT / "3040-Review-J.pdf")
