"""El producto (sistema o servicio) al que se le hacen instructivos.

Cada producto tiene un archivo instructivos.json, por ejemplo:

    {
      "nombre": "FlexiFact Cloud",
      "lema": "Facturación electrónica e-CF",
      "descripcion": "Instructivos paso a paso de FlexiFact Cloud: ...",
      "bienvenida": "Aprenda a usar FlexiFact Cloud en minutos: ...",
      "logo": "marca/isotipo.svg",              (dentro de la carpeta de videos)
      "videos": "videos",                       (carpeta de salida: la página web y los instructivos)
      "guiones": "herramientas/guiones_video.py",
      "url_demo": "http://localhost:8090/",     (se puede cambiar con INSTRUCTIVOS_URL)
      "modo": "flutter",                        ("flutter" o "web")
      "series": ["Empiece aquí", "Operación diaria"],
      "pdf": "../Manual-FlexiFact-Cloud.pdf",   (opcional: enlace al manual)
      "colores": {"azul": "#2B5BF0", "menta": "#18C29C", "tinta": "#0E1B3D"},   (opcional)
      "pronunciar": {"\bRNC\b": "R N C"},     (opcional: cómo leer en voz alta siglas y abreviaturas)
      "youtube": {"descripcion": "...", "etiquetas": "#FlexiFactCloud ..."},
      "voz": {"motor": "eleven", "id": "..."}   (opcional: por defecto, la voz de la marca Consemco)
    }

Las rutas son relativas al archivo instructivos.json.
"""
import importlib.util
import json
import os
from pathlib import Path

MOTOR = Path(__file__).resolve().parent
WEB = MOTOR / "web"
MARCA = MOTOR / "marca"
# Colores por defecto de la página y los videos (los de FlexiFact, la casa Consemco); cada producto puede cambiarlos.
COLORES = {"azul": "#2B5BF0", "menta": "#18C29C", "tinta": "#0E1B3D", "tinta2": "#142250", "fondo": "#F8FAFD",
           "intro": "#1d3a9e"}


class Producto:
    def __init__(self, archivo):
        self.archivo = Path(archivo).resolve()
        self.raiz = self.archivo.parent
        self.datos = json.loads(self.archivo.read_text(encoding="utf-8"))
        d = self.datos
        self.nombre = d["nombre"]
        self.videos = (self.raiz / d.get("videos", "videos")).resolve()
        self.salida = self.videos / "salida"
        self.series = d.get("series", ["Instructivos"])
        self.modo = d.get("modo", "web")
        self.url = os.environ.get("INSTRUCTIVOS_URL") or os.environ.get("MANUAL_URL") or d.get("url_demo", "")
        if self.url and "://" not in self.url:   # una página local, relativa a instructivos.json
            self.url = (self.raiz / self.url).resolve().as_uri()
        self._guiones = None

    def guiones(self):
        """El módulo de Python con los recorridos (GUIONES) y cómo entrar a la demo (entrar)."""
        if self._guiones is None:
            ruta = (self.raiz / self.datos["guiones"]).resolve()
            import sys
            sys.path.insert(0, str(ruta.parent))
            spec = importlib.util.spec_from_file_location(ruta.stem, ruta)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._guiones = mod
        return self._guiones

    def para_web(self):
        """Lo que la página web necesita saber del producto (va en videos/producto.js)."""
        d = self.datos
        return {"nombre": self.nombre, "lema": d.get("lema", ""), "logo": d.get("logo", "marca/logo.svg"),
                "descripcion": d.get("descripcion", f"Instructivos paso a paso de {self.nombre}."),
                "bienvenida": d.get("bienvenida", f"Aprenda a usar {self.nombre} en minutos: "
                                                  "cada instructivo le muestra exactamente dónde tocar."),
                "buscar": d.get("buscar", "¿Qué quiere hacer?"),
                "pdf": d.get("pdf"), "colores": {**COLORES, **d.get("colores", {})}}


def buscar(ruta=None):
    """Encuentra instructivos.json: la ruta dada, o subiendo desde la carpeta actual."""
    if ruta:
        p = Path(ruta)
        return Producto(p / "instructivos.json" if p.is_dir() else p)
    carpeta = Path.cwd().resolve()
    for c in [carpeta, *carpeta.parents]:
        if (c / "instructivos.json").exists():
            return Producto(c / "instructivos.json")
    raise SystemExit("No encontré instructivos.json. Use --producto <ruta> o corra el comando dentro del producto.")
