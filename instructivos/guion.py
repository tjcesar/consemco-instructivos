"""Captura los pasos de un instructivo recorriendo la app de demostración.

En videos/<id>/ guarda una captura limpia (sin marcas) de cada paso, en WebP, y guion.js con el texto,
la posición del elemento que se toca y el título. El reproductor anima el cursor, el zoom y los recuadros
a partir de eso. Al final rehace videos/catalogo.js, la lista que usa la página índice.

El módulo de guiones del producto define:
    GUIONES = {"factura-contado": dict(fn=factura_contado, titulo=..., subtitulo=..., serie=..., orden=1), ...}
    def entrar(pg): ...      cómo iniciar sesión en la demo (se omite con sin_entrar=True en el guion)
y cada función recibe un Guion g y llama g.paso(texto, objetivo, accion, corto) por paso.

Regla de la casa: cuando se elige algo de un menú desplegable, un paso lo muestra abierto con sus opciones.
"""
import json
import os
import subprocess

from . import navegador
from .navegador import rect


def a_webp(origen, destino):
    """Las capturas van en WebP: la mitad que un JPG con la misma nitidez (se ven al doble de tamaño)."""
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", origen, "-c:v", "libwebp", "-quality", "80",
                    "-compression_level", "6", destino], check=True)
    os.remove(origen)


def leer_guion(carpeta):
    with open(os.path.join(carpeta, "guion.js"), encoding="utf-8") as f:
        return json.loads(f.read().split("=", 1)[1].strip().rstrip(";"))


class Guion:
    def __init__(self, pg, carpeta):
        self.pg, self.carpeta, self.pasos = pg, carpeta, []

    def paso(self, texto, objetivo=None, accion=None, corto=None):
        """Guarda la pantalla actual y anota el paso.
        objetivo: lo que se señala. Un rectángulo (x, y, ancho, alto) en píxeles CSS, o (texto, rol, n, exacto)
                  para buscarlo en pantalla (n y exacto son opcionales).
        accion:   qué hacer después de la captura (tocar, escribir...), para llegar a la pantalla siguiente.
        corto:    nombre breve del paso para los capítulos de YouTube."""
        caja = None
        if objetivo:
            if len(objetivo) == 4 and all(isinstance(v, (int, float)) for v in objetivo):
                caja = list(objetivo)
            else:
                t, rol, n, exacto = (list(objetivo) + [None, 0, False])[:4]
                caja = [round(v, 1) for v in rect(self.pg, t, rol, n or 0, exacto)]
        nombre = f"{len(self.pasos) + 1:02d}.webp"
        crudo = os.path.join(self.carpeta, "captura.png")
        self.pg.screenshot(path=crudo)
        a_webp(crudo, os.path.join(self.carpeta, nombre))
        self.pasos.append({"img": nombre, "texto": texto, "objetivo": caja, "toca": accion is not None, "corto": corto})
        print("  ✓", nombre, texto[:60])
        if accion:
            accion()

    def guardar(self, ident, info):
        datos = {"id": ident, "titulo": info["titulo"], "subtitulo": info["subtitulo"], "serie": info["serie"],
                 "orden": info["orden"], "ancho": 1440, "alto": 900, "pasos": self.pasos}
        with open(os.path.join(self.carpeta, "guion.js"), "w", encoding="utf-8") as f:
            f.write("window.GUION = " + json.dumps(datos, ensure_ascii=False, indent=1) + ";\n")


def rehacer_catalogo(producto):
    """videos/catalogo.js: todos los instructivos grabados, por serie y orden, con su miniatura."""
    videos, series = str(producto.videos), producto.series
    lista = []
    for ident in sorted(os.listdir(videos)):
        carpeta = os.path.join(videos, ident)
        if not os.path.exists(os.path.join(carpeta, "guion.js")):
            continue
        d = leer_guion(carpeta)
        paso = next((p for p in d["pasos"][1:] if p.get("objetivo")), d["pasos"][0])
        miniatura = "miniatura.webp"
        # Recorte 16:9 alrededor del botón de ese paso (las capturas están al doble: 2880×1800).
        x, y, w, h = paso.get("objetivo") or (0, 0, d["ancho"], d["alto"])
        cw, ch = 760, 428
        cx = min(max(x + w / 2 - cw / 2, 0), d["ancho"] - cw)
        cy = min(max(y + h / 2 - ch / 2, 0), d["alto"] - ch)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", os.path.join(carpeta, paso["img"]),
                        "-vf", f"crop={cw * 2}:{ch * 2}:{int(cx * 2)}:{int(cy * 2)},scale=640:-2",
                        "-c:v", "libwebp", "-quality", "82", os.path.join(carpeta, miniatura)], check=True)
        lista.append({"id": d["id"], "titulo": d["titulo"], "subtitulo": d.get("subtitulo", ""),
                      "serie": d.get("serie", "Otros"), "orden": d.get("orden", 99), "pasos": len(d["pasos"]),
                      # misma cuenta que el reproductor (sin voz): entrada + pasos + cierre
                      "segundos": round(3.2 + 3.6 + 1 + sum(max(4.6, 2.7 + len(p["texto"]) / 15) for p in d["pasos"])),
                      "miniatura": miniatura})
    lista.sort(key=lambda x: (series.index(x["serie"]) if x["serie"] in series else 99, x["orden"]))
    with open(os.path.join(videos, "catalogo.js"), "w", encoding="utf-8") as f:
        f.write("window.SERIES = " + json.dumps(series, ensure_ascii=False) + ";\n")
        f.write("window.CATALOGO = " + json.dumps(lista, ensure_ascii=False, indent=1) + ";\n")
    print(f"  ✓ catalogo.js ({len(lista)} instructivos)")


def grabar(producto, ids):
    """Recorre la demo y captura cada instructivo. Cada corrida hace operaciones reales en la demo:
    nunca apunte url_demo a producción."""
    navegador.MODO = producto.modo
    mod = producto.guiones()
    for ident in ids or list(mod.GUIONES):
        info = mod.GUIONES[ident]
        carpeta = str(producto.videos / ident)
        os.makedirs(carpeta, exist_ok=True)
        for f in os.listdir(carpeta):
            if f.endswith((".jpg", ".webp", ".png")):  # capturas viejas y la miniatura
                os.remove(os.path.join(carpeta, f))
        print("Guion:", ident)
        pg = navegador.abrir(producto.url)
        if not info.get("sin_entrar"):
            mod.entrar(pg)
        g = Guion(pg, carpeta)
        info["fn"](g)
        g.guardar(ident, info)
        navegador.cerrar(pg)
    navegador.terminar()
    rehacer_catalogo(producto)
