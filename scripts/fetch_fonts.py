#!/usr/bin/env python3
"""Download candidate open-licensed fonts (SIL OFL 1.1) for typographic comparison.

Only used for the Stage-01 font study.  The fonts actually used by the released
geometry are committed under assets/fonts/ together with their OFL licence, so
the build itself never needs the network.  Files land in assets/fonts_cache/
(git-ignored) and their SHA-256 is recorded in assets/fonts_cache/SHA256SUMS.
"""
from __future__ import annotations

import hashlib
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FILES = {
    "archivo/Archivo[wdth,wght].ttf": "Archivo-VF.ttf",
    "archivo/OFL.txt": "Archivo-OFL.txt",
    "barlow/Barlow-Bold.ttf": "Barlow-Bold.ttf",
    "barlow/Barlow-ExtraBold.ttf": "Barlow-ExtraBold.ttf",
    "barlow/OFL.txt": "Barlow-OFL.txt",
    "barlowsemicondensed/BarlowSemiCondensed-Bold.ttf": "BarlowSemiCondensed-Bold.ttf",
    "barlowsemicondensed/BarlowSemiCondensed-ExtraBold.ttf": "BarlowSemiCondensed-ExtraBold.ttf",
    "barlowcondensed/BarlowCondensed-Bold.ttf": "BarlowCondensed-Bold.ttf",
    "saira/Saira[wdth,wght].ttf": "Saira-VF.ttf",
    "saira/OFL.txt": "Saira-OFL.txt",
    "montserrat/Montserrat[wght].ttf": "Montserrat-VF.ttf",
    "montserrat/OFL.txt": "Montserrat-OFL.txt",
    "jost/Jost[wght].ttf": "Jost-VF.ttf",
    "jost/OFL.txt": "Jost-OFL.txt",
    "encodesans/EncodeSans[wdth,wght].ttf": "EncodeSans-VF.ttf",
    "encodesans/OFL.txt": "EncodeSans-OFL.txt",
    "monasans/MonaSans[wdth,wght].ttf": "MonaSans-VF.ttf",
    "monasans/OFL.txt": "MonaSans-OFL.txt",
    "instrumentsans/InstrumentSans[wdth,wght].ttf": "InstrumentSans-VF.ttf",
    "instrumentsans/OFL.txt": "InstrumentSans-OFL.txt",
    "anybody/Anybody[wdth,wght].ttf": "Anybody-VF.ttf",
    "anybody/OFL.txt": "Anybody-OFL.txt",
    "oswald/Oswald[wght].ttf": "Oswald-VF.ttf",
    "oswald/OFL.txt": "Oswald-OFL.txt",
    "outfit/Outfit[wght].ttf": "Outfit-VF.ttf",
    "outfit/OFL.txt": "Outfit-OFL.txt",
    "leaguespartan/LeagueSpartan[wght].ttf": "LeagueSpartan-VF.ttf",
    "leaguespartan/OFL.txt": "LeagueSpartan-OFL.txt",
    "robotoflex/RobotoFlex[GRAD,XOPQ,XTRA,YOPQ,YTAS,YTDE,YTFI,YTLC,YTUC,opsz,slnt,wdth,wght].ttf": "RobotoFlex-VF.ttf",
    "robotoflex/OFL.txt": "RobotoFlex-OFL.txt",
    "bigshouldersstencil/BigShouldersStencil[opsz,wght].ttf": "BigShouldersStencil-VF.ttf",
    "sairastencilone/SairaStencilOne-Regular.ttf": "SairaStencilOne-Regular.ttf",
}


def main() -> int:
    out = Path(__file__).resolve().parents[1] / "assets" / "fonts_cache"
    out.mkdir(parents=True, exist_ok=True)
    sums = []
    for src, name in FILES.items():
        dst = out / name
        if not dst.exists():
            url = BASE + urllib.parse.quote(src)
            try:
                with urllib.request.urlopen(url, timeout=60) as r:
                    dst.write_bytes(r.read())
            except Exception as exc:  # noqa: BLE001
                print(f"FAILED {src}: {exc}", file=sys.stderr)
                continue
        sums.append(f"{hashlib.sha256(dst.read_bytes()).hexdigest()}  {name}")
        print(sums[-1])
    (out / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
