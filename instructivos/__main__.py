"""Línea de comandos del motor de instructivos de Consemco.

    instructivos preparar                       copia la página, el reproductor y la marca a la carpeta de videos
    instructivos guion [ids…]                   recorre la demo y captura los pasos (todos si no da ids)
    instructivos redes [ids…]                   arma los cortos, tips y promociones con pasos ya capturados (REDES)
    instructivos voces ids… [--motor eleven|edge] [--rehacer] [--textos] [--solo-medir]
    instructivos video ids… [--f 16x9|9x16|ambos] (sin --f: los formatos del guion, o ambos) [--muestras [t …]] [--sin-musica] [--musica archivo]
    instructivos catalogo                       rehace catalogo.js (la lista de la página índice)
    instructivos revisar id                     hoja con cada paso y su recuadro, para revisar el guion
    instructivos lista                          los guiones del producto

Todos aceptan --producto <carpeta o instructivos.json>; si no, se busca subiendo desde la carpeta actual.
"""
import argparse
import sys
from pathlib import Path

from .producto import buscar


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser(prog="instructivos", description="Instructivos animados y en video (Consemco)")
    a.add_argument("--producto", help="carpeta del producto o su instructivos.json")
    sub = a.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("preparar")
    p.add_argument("--musica-propia", action="store_true", help="no pisar la música de fondo del producto")
    p = sub.add_parser("guion")
    p.add_argument("ids", nargs="*")
    p = sub.add_parser("redes")
    p.add_argument("ids", nargs="*")
    p = sub.add_parser("voces")
    p.add_argument("ids", nargs="+")
    p.add_argument("--motor", choices=["eleven", "edge"])
    p.add_argument("--rehacer", action="store_true")
    p.add_argument("--textos", action="store_true", help="escribe voz/textos.txt para grabar con voz propia")
    p.add_argument("--solo-medir", action="store_true", help="no genera audios: mide los que haya y escribe voz.js")
    p = sub.add_parser("video")
    p.add_argument("ids", nargs="+")
    p.add_argument("--f", choices=["16x9", "9x16", "ambos"])
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--muestras", nargs="*", type=float)
    p.add_argument("--musica")
    p.add_argument("--sin-musica", action="store_true")
    p.add_argument("--volumen", type=float, default=0.35)
    sub.add_parser("catalogo")
    p = sub.add_parser("revisar")
    p.add_argument("id")
    p.add_argument("--salida")
    sub.add_parser("lista")
    o = a.parse_args(argv)
    producto = buscar(o.producto)
    print(f"{producto.nombre} → {producto.videos}")

    if o.cmd == "preparar":
        from .web import preparar
        preparar(producto, o.musica_propia)
    elif o.cmd == "guion":
        from .guion import grabar
        grabar(producto, o.ids)
    elif o.cmd == "redes":
        from .guion import derivar
        derivar(producto, o.ids)
    elif o.cmd == "voces":
        from . import voces
        for ident in o.ids:
            print("Voz:", ident)
            if o.textos:
                voces.escribir_textos(producto, ident)
            elif o.solo_medir:
                voces.medir(producto, ident)
            else:
                nuevos, nombre = voces.generar(producto, ident, o.rehacer, o.motor)
                voces.medir(producto, ident, nuevos, nombre)
    elif o.cmd == "video":
        from .video import videos
        formatos = None if not o.f else ["16x9", "9x16"] if o.f == "ambos" else [o.f]
        videos(producto, o.ids, formatos, o.fps, o.muestras, Path(o.musica) if o.musica else None, o.sin_musica,
               o.volumen)
    elif o.cmd == "catalogo":
        from .guion import rehacer_catalogo
        rehacer_catalogo(producto)
    elif o.cmd == "revisar":
        from .revisar import hoja
        hoja(producto, o.id, o.salida)
    elif o.cmd == "lista":
        for ident, info in producto.guiones().GUIONES.items():
            print(f"  {info['serie']:<22} {info.get('orden', 99):>2}  {ident:<26} {info['titulo']}")


if __name__ == "__main__":
    main()
