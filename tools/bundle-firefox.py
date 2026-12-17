#!/usr/bin/env python3
"""La extensión de Firefox «Abrir en py-slowdown» (carpeta firefox/) empaquetada como .xpi, un ZIP con los archivos
en orden y con fecha fija (el mismo archivo cada vez), en build/firefox/. Firefox, en sus versiones de siempre, solo
instala las extensiones que firma Mozilla: esta sirve sin firmar para probarla (about:debugging > Este Firefox >
Cargar complemento temporal) y es la que se manda a firmar."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "firefox"
STAMP = (2026, 1, 1, 0, 0, 0)  # (a fixed date: the same .xpi from the same files)


def build(output: Path | None = None) -> Path:
    manifest = json.loads((SOURCE / "manifest.json").read_text(encoding="utf-8"))
    # La extensión tiene su propia versión, que solo sube cuando cambia firefox/ (tools/release.py la empaca
    # solo entonces, con la de la entrega); el .xpi lleva la suya
    target = output or ROOT / "build" / "firefox" / f"py-slowdown-firefox-{manifest['version']}.xpi"
    target.parent.mkdir(parents=True, exist_ok=True)
    # Solo la última: las de versiones anteriores, en la misma carpeta, se borran
    for old in target.parent.glob("py-slowdown-firefox-*.xpi"):
        if old != target:
            old.unlink()
    files = sorted(p for p in SOURCE.rglob("*") if p.is_file() and not p.name.startswith("."))
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(SOURCE).as_posix(), STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, path.read_bytes())
    return target


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Pack the Firefox extension 'Open in py-slowdown' as an .xpi.")
    p.add_argument("-o", "--output", type=Path, help="where (default: build/firefox/py-slowdown-firefox-VERSION.xpi)")
    a = p.parse_args(argv)
    print(build(a.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
