"""Génère une carte de normales d'eau répétable (models/waternormals.png) pour la mer 3D."""
import math
from pathlib import Path
from PIL import Image

N = 256
WAVES = [  # (fréquence x, fréquence y, amplitude, phase) — fréquences entières = texture répétable
    (1, 2, 0.9, 0.0), (3, -1, 0.6, 1.3), (-2, 5, 0.45, 2.1), (6, 3, 0.3, 0.7),
    (-7, 2, 0.22, 4.0), (4, -9, 0.15, 2.9), (11, 7, 0.1, 1.1), (-13, -5, 0.08, 5.2),
]
im = Image.new("RGB", (N, N))
px = im.load()
for j in range(N):
    for i in range(N):
        u, v = i / N * math.tau, j / N * math.tau
        dx = dy = 0.0
        for fx, fy, a, p in WAVES:
            c = math.cos(fx * u + fy * v + p) * a
            dx += c * fx
            dy += c * fy
        nx, ny, nz = -dx * 0.06, -dy * 0.06, 1.0
        l = math.sqrt(nx * nx + ny * ny + nz * nz)
        px[i, j] = tuple(int((x / l * 0.5 + 0.5) * 255) for x in (nx, ny, nz))
out = Path(__file__).resolve().parent.parent / "models" / "waternormals.png"
im.save(out)
print("ok", out)
