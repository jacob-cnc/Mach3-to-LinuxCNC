"""Compare the Review G master with a separate native Save As copy."""
import argparse
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET


class Label(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.parts = []
        self.head = False
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self.head = True

    def handle_endtag(self, tag):
        if tag == "head":
            self.head = False

    def handle_data(self, data):
        if not self.head:
            self.parts.append(data)


def records(path):
    root = ET.parse(path)
    for i, page in enumerate(root.findall("diagram")):
        title = page.attrib["title"]
        yield "folio", i, title
        for node in page.findall("elements/element"):
            yield "element", title, *(node.attrib[k] for k in ("uuid", "type", "x", "y", "orientation"))
        for node in page.findall("conductors/conductor"):
            yield "wire", title, *(node.attrib[k] for k in (
                "num", "formula", "element1", "terminal1", "element2", "terminal2", "displaytext"))
        for node in page.findall("inputs/input"):
            text = " ".join("".join(Label(node.attrib["text"]).parts).split())
            yield "label", title, node.attrib["x"], node.attrib["y"], node.attrib["rotation"], text


def compare(master, copy):
    if master.samefile(copy):
        raise ValueError("Select a separate native copy")
    expected, actual = (Counter(records(f)) for f in (master, copy))
    if not expected or actual != expected:
        raise ValueError(f"missing {next(iter(expected - actual), None)}, "
                         f"unexpected {next(iter(actual - expected), None)}")
    return Counter(item[0] for item in expected.elements())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("copy", type=Path)
    args = parser.parse_args()
    print(compare(Path(__file__).with_name("3040.qet"), args.copy))
