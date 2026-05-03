#!/usr/bin/env python3
"""Remove duplicate <style> blocks from colloided SVGZ files.

Plasma 6.6 KSvg substitui só o primeiro <style id="current-color-scheme">.
Outros <style> com cores claras hardcoded sobrescrevem via cascata CSS,
deixando paineis claros em modo escuro.
"""
import gzip
import re
import shutil
import sys
from pathlib import Path

STYLE_RE = re.compile(rb"<style\b[^>]*>.*?</style>", re.DOTALL)
ID_RE = re.compile(rb'id="([^"]*)"')


def clean_svg(data: bytes) -> bytes:
    matches = list(STYLE_RE.finditer(data))
    keep_idx = None
    for i, m in enumerate(matches):
        ids = ID_RE.findall(m.group(0))
        if b"current-color-scheme" in ids:
            keep_idx = i
            break
    if keep_idx is None and matches:
        keep_idx = 0
    out = bytearray()
    pos = 0
    for i, m in enumerate(matches):
        out += data[pos:m.start()]
        if i == keep_idx:
            out += m.group(0)
        pos = m.end()
    out += data[pos:]
    return bytes(out)


def process(svgz_path: Path) -> bool:
    with gzip.open(svgz_path, "rb") as f:
        original = f.read()
    cleaned = clean_svg(original)
    if cleaned == original:
        return False
    backup = svgz_path.with_suffix(svgz_path.suffix + ".bak")
    if not backup.exists():
        shutil.copy2(svgz_path, backup)
    with gzip.open(svgz_path, "wb", compresslevel=9) as f:
        f.write(cleaned)
    return True


def main(targets: list[str]) -> int:
    changed = 0
    for t in targets:
        p = Path(t)
        if not p.exists():
            print(f"missing: {p}", file=sys.stderr)
            continue
        if process(p):
            print(f"cleaned: {p}")
            changed += 1
        else:
            print(f"unchanged: {p}")
    return 0 if changed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
