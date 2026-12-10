"""Convertit les rendus Blender (renders/raw/*.png) en WebP légers dans renders/.

    python3 scripts/optimize_images.py
"""
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "renders" / "raw", ROOT / "renders"

for png in sorted(RAW.glob("*.png")):
    im = Image.open(png).convert("RGB")
    if png.stem.startswith("thumb_"):
        im = im.resize((800, 500), Image.LANCZOS)  # 16:10, format des cartes
        q = 84
    else:
        if im.width > 1920:
            im = im.resize((1920, round(im.height * 1920 / im.width)), Image.LANCZOS)
        q = 80
    dst = OUT / (png.stem + ".webp")
    im.save(dst, "WEBP", quality=q, method=6)
    print(f"{dst.name:22s} {dst.stat().st_size // 1024:5d} Ko")
