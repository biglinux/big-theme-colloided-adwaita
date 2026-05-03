#!/usr/bin/env python3
"""Reduce shadow-hint margins/insets in dialog background SVGZ to tighten menu spacing.

Plasma context menu submenus open with large gap from parent because
shadow-hint-*-inset values (default 12px) make popup bounding rect
12px larger than visible bg on each side. Parent.right_shadow + child.left_shadow
= ~24px visible gap.

Reduces shadow-hint-{top,bottom,left,right}-{inset,margin} to target value.
"""
import gzip
import shutil
import sys
from pathlib import Path
from lxml import etree

SVG_NS = "http://www.w3.org/2000/svg"
TARGET_VALUE = 4.0

HORIZONTAL_IDS = {
    "shadow-hint-top-inset", "shadow-hint-bottom-inset",
    "shadow-hint-top-margin", "shadow-hint-bottom-margin",
}
VERTICAL_IDS = {
    "shadow-hint-left-inset", "shadow-hint-right-inset",
    "shadow-hint-left-margin", "shadow-hint-right-margin",
}


def shrink(root: etree._Element) -> int:
    changed = 0
    for el in root.iter(f"{{{SVG_NS}}}rect"):
        elid = el.get("id", "")
        if elid in HORIZONTAL_IDS:
            el.set("height", str(TARGET_VALUE))
            changed += 1
        elif elid in VERTICAL_IDS:
            el.set("width", str(TARGET_VALUE))
            changed += 1
    return changed


def process(path: Path) -> int:
    is_gz = path.suffix == ".svgz"
    if is_gz:
        with gzip.open(path, "rb") as f:
            data = f.read()
    else:
        data = path.read_bytes()
    root = etree.fromstring(data)
    n = shrink(root)
    if n == 0:
        print(f"{path.name}: no shadow hints found")
        return 0
    backup = path.with_suffix(path.suffix + ".bak")
    if not backup.exists():
        shutil.copy2(path, backup)
    out = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=False)
    if is_gz:
        with gzip.open(path, "wb", compresslevel=9) as f:
            f.write(out)
    else:
        path.write_bytes(out)
    print(f"{path.name}: shrunk {n} shadow hint rects to {TARGET_VALUE}px")
    return n


def main(targets: list[str]) -> int:
    for t in targets:
        p = Path(t)
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            continue
        process(p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
