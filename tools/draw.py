"""Draw a sheet of every scene's picture, for the README:

    python tools/draw.py            # writes docs/scenes.png

Needs `cairosvg pillow`.
"""
import io
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
pkg = types.ModuleType("ovos_skill_about_emkay")      # drawing.py and scenes.py only: no OVOS needed
pkg.__path__ = [str(ROOT)]
sys.modules["ovos_skill_about_emkay"] = pkg
from ovos_skill_about_emkay import drawing, scenes  # noqa: E402

FACTS = {"thinks": "device", "hears": "device", "speaks": "device", "calls": 3, "skills": 38,
         "stored_mb": 412}


def main(size=240, per_row=6, at=6.0):
    import cairosvg
    from PIL import Image
    visuals = [v for chapter in scenes.CHAPTERS for _, _, v in scenes.SCENES[chapter]]
    unique = []
    for v in visuals:
        if v not in unique:
            unique.append(v)
    rows = (len(unique) + per_row - 1) // per_row
    sheet = Image.new("RGB", (per_row * (size + 8) + 8, rows * (size + 8) + 8), (30, 32, 36))
    for i, v in enumerate(unique):
        png = cairosvg.svg2png(bytestring=drawing.frame(v, at, FACTS).encode(), output_width=size,
                               output_height=size)
        sheet.paste(Image.open(io.BytesIO(png)), (8 + (i % per_row) * (size + 8), 8 + (i // per_row) * (size + 8)))
    out = ROOT / "docs" / "scenes.png"
    out.parent.mkdir(exist_ok=True)
    sheet.save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    main()
