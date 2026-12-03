"""Hoja de revisión de un guion: cada paso con su recuadro objetivo en rojo, en una sola imagen."""
import subprocess
import tempfile
from pathlib import Path

from .guion import leer_guion


def hoja(producto, ident, salida=None):
    carpeta = producto.videos / ident
    g = leer_guion(carpeta)
    salida = Path(salida or producto.salida / f"{ident}-revision.png")
    salida.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tiles = []
        for i, p in enumerate(g["pasos"]):
            vf = "scale=720:450"
            if p.get("objetivo"):
                x, y, w, h = [v * 2 for v in p["objetivo"]]   # las capturas son a 2x
                vf = f"drawbox=x={x - 8}:y={y - 8}:w={w + 16}:h={h + 16}:color=red@0.9:t=8," + vf
            t = Path(tmp) / f"t{i:02d}.png"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(carpeta / p["img"]), "-vf", vf, str(t)],
                           check=True)
            tiles.append(t)
        n, cols = len(tiles), 3
        entradas = [a for t in tiles for a in ("-i", str(t))]
        layout = "|".join(f"{(k % cols) * 720}_{(k // cols) * 450}" for k in range(n))
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *entradas, "-filter_complex",
                        f"xstack=inputs={n}:layout={layout}:fill=white" if n > 1 else "null", str(salida)], check=True)
    for i, p in enumerate(g["pasos"], 1):
        print(f"  {i:2d} {p.get('objetivo')}  {p['texto'][:70]}")
    print(f"  ✓ {salida}")
