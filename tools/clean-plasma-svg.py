#!/usr/bin/env python3
"""Strip Inkscape/sodipodi/RDF bloat from Plasma desktop theme SVGZ files.

Preserves:
- All <style> blocks (esp. id="current-color-scheme")
- All ids, classes, currentColor refs
- All gradients/defs/paths/rects/groups

Removes:
- <sodipodi:namedview>
- <metadata> (RDF wrapper)
- inkscape:* and sodipodi:* attributes everywhere
- Namespace declarations for inkscape/sodipodi/dc/cc/rdf
"""
import gzip
import shutil
import sys
from pathlib import Path
from lxml import etree

SVG_NS = "http://www.w3.org/2000/svg"
INKSCAPE_NS = "http://www.inkscape.org/namespaces/inkscape"
SODIPODI_NS = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
RDF_NS = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
CC_NS = "http://creativecommons.org/ns#"
DC_NS = "http://purl.org/dc/elements/1.1/"

DROP_ELEMENT_NS = {INKSCAPE_NS, SODIPODI_NS, RDF_NS, CC_NS, DC_NS}
DROP_ATTR_NS = {INKSCAPE_NS, SODIPODI_NS}
DROP_NS_PREFIXES = {"inkscape", "sodipodi", "rdf", "cc", "dc"}


def strip_tree(root: etree._Element) -> None:
    for el in list(root.iter()):
        tag = el.tag
        if isinstance(tag, str) and tag.startswith("{"):
            ns = tag[1:].split("}", 1)[0]
            if ns in DROP_ELEMENT_NS:
                parent = el.getparent()
                if parent is not None:
                    parent.remove(el)
                continue
        if el.tag == f"{{{SVG_NS}}}metadata" or el.tag == "metadata":
            parent = el.getparent()
            if parent is not None:
                parent.remove(el)
            continue
        for attr in list(el.attrib):
            if attr.startswith("{"):
                ns = attr[1:].split("}", 1)[0]
                if ns in DROP_ATTR_NS:
                    del el.attrib[attr]


def rebuild_root(root: etree._Element) -> etree._Element:
    # KSvg swaps in the color scheme only for an element whose qualified name
    # is exactly "style", so "svg:style" keeps the light stylesheet in a dark
    # theme: serialize the SVG namespace unprefixed.
    nsmap = {k: v for k, v in root.nsmap.items()
             if k not in DROP_NS_PREFIXES and k != "svg"}
    nsmap[None] = SVG_NS
    new = etree.Element(root.tag, attrib=root.attrib, nsmap=nsmap)
    for child in root:
        new.append(child)
    etree.cleanup_namespaces(new, top_nsmap=nsmap, keep_ns_prefixes=[p for p in nsmap if p])
    return new


def clean_svg(data: bytes) -> bytes:
    parser = etree.XMLParser(remove_blank_text=False, remove_comments=True)
    root = etree.fromstring(data, parser)
    strip_tree(root)
    root = rebuild_root(root)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=False)


def process(path: Path) -> tuple[int, int]:
    is_gz = path.suffix == ".svgz"
    if is_gz:
        with gzip.open(path, "rb") as f:
            original = f.read()
    else:
        original = path.read_bytes()
    try:
        cleaned = clean_svg(original)
    except etree.XMLSyntaxError as e:
        print(f"parse error {path}: {e}", file=sys.stderr)
        return (len(original), len(original))
    if cleaned == original:
        return (len(original), len(cleaned))
    backup = path.with_suffix(path.suffix + ".bak")
    if not backup.exists():
        shutil.copy2(path, backup)
    if is_gz:
        with gzip.open(path, "wb", compresslevel=9) as f:
            f.write(cleaned)
    else:
        path.write_bytes(cleaned)
    return (len(original), Path(path).stat().st_size)


def main(targets: list[str]) -> int:
    total_before = 0
    total_after = 0
    for t in targets:
        p = Path(t)
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            continue
        before, after = process(p)
        total_before += before
        total_after += after
        delta = before - after
        pct = (100.0 * delta / before) if before else 0.0
        print(f"{p.name}: {before} -> {after} ({pct:.1f}% saved)")
    if total_before:
        pct = 100.0 * (total_before - total_after) / total_before
        print(f"\nTOTAL: {total_before} -> {total_after} ({pct:.1f}% saved)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
