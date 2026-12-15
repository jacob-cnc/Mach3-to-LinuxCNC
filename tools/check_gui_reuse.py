"""Compare pinned Industry CAM source with a mill GUI commit without importing either."""
import argparse
import ast
from pathlib import Path
import subprocess

DONOR = "ff97050f57cd532e6461fd790b5679ba55b200d2"
ROOT = Path(__file__).resolve().parents[1]


def source(repo, revision, name):
    return subprocess.check_output(
        ["git", "-C", str(repo), "show", f"{revision}:gui/{name}.py"]
    ).decode("utf-8")


def compare(palette, mill_palette, editor, mill_editor):
    def body(text):
        tree = ast.parse(text)
        if ast.get_docstring(tree) is not None:
            tree.body.pop(0)
        return ast.dump(tree)

    if body(palette) != body(mill_palette):
        raise ValueError("palette changed outside module documentation")

    def classes(text):
        return {c.name: c for c in ast.parse(text).body if isinstance(c, ast.ClassDef)}

    before = classes(editor)
    after = classes(mill_editor)
    expected = {"GCodeHighlighter", "LineNumberArea", "GCodeEditor", "FindReplaceBar"}
    if set(after) != expected:
        raise ValueError("review editor class inventory")
    for name in sorted(expected):
        node = before[name]
        if name == "GCodeHighlighter":
            matches = [n for n in ast.walk(node) if isinstance(n, ast.Constant)
                       and isinstance(n.value, str) and "[XZIKRF]" in n.value]
            if len(matches) != 1:
                raise ValueError("unexpected axis rule")
            matches[0].value = matches[0].value.replace("[XZIKRF]", "[XYZIJKRF]")
        if name == "FindReplaceBar":
            method, = [m for m in node.body if isinstance(m, ast.FunctionDef)
                       and m.name == "replace_all"]
            method.body.append(ast.parse("return count").body[0])
        if ast.dump(node) != ast.dump(after[name]):
            raise ValueError(f"review local changes in {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("donor", type=Path)
    parser.add_argument("gui_revision")
    args = parser.parse_args()
    commit = subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "--verify", "--end-of-options",
         args.gui_revision + "^{commit}"], text=True).strip()
    compare(source(args.donor, DONOR, "colors"), source(ROOT, commit, "colors"),
            source(args.donor, DONOR, "edit_tab"), source(ROOT, commit, "edit/editor_widgets"))
    print(f"{commit}: palette and four editor classes match documented adaptations")
