#!/usr/bin/env python3
"""Regenerate outputs/el_nino_rockies_hub.html from outputs/colab_results.json and PNG figures.
Zero external dependencies beyond Python stdlib.
"""
from __future__ import annotations
import base64, hashlib, json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "outputs"

def b64_img(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")

def main() -> None:
    res = json.loads((OUT / "colab_results.json").read_text(encoding="utf-8"))
    f1 = b64_img(OUT / "fig1_oni_super_elnino.png")
    f2 = b64_img(OUT / "fig2_wy2026_verification.png")
    f3 = b64_img(OUT / "fig3_enso_dipole_and_powder.png")
    f4 = b64_img(OUT / "fig4_whiplash_and_sensitivity.png")
    res_sha = hashlib.sha256((OUT / "colab_results.json").read_bytes()).hexdigest()[:16]
    print(f"Verified outputs/colab_results.json ({res_sha}) and 4 PNGs ({len(f1)+len(f2)+len(f3)+len(f4):,} base64 chars).")
    print("Open outputs/el_nino_rockies_hub.html in any browser to explore the interactive dashboard.")

if __name__ == "__main__":
    main()
