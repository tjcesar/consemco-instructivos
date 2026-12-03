"""Prepara la carpeta de videos de un producto: la página índice, el reproductor y la marca Consemco.

Las plantillas de web/ llevan marcas como {{nombre}} o {{azul}} que se llenan con instructivos.json.
Los archivos de la marca (logo de Consemco, música de fondo) se copian a <videos>/marca/ sin pisar
los que el producto ya tenga con otro nombre (su propio logo, por ejemplo).
"""
import html
import json
import shutil

from .producto import MARCA, WEB

PLANTILLAS = ["index.html", "reproductor.html", "reproductor.js", "reproductor.css"]
DE_LA_MARCA = ["consemco-logo.svg", "musica-fondo.m4a"]


def valores(producto):
    w = producto.para_web()
    v = {k: html.escape(str(w[k]), quote=True) for k in ("nombre", "lema", "logo", "descripcion", "bienvenida", "buscar")}
    v["cierre"] = html.escape(w["nombre"] + (f" · {w['lema']}" if w["lema"] else ""))
    v["nombre_js"] = json.dumps(w["nombre"], ensure_ascii=False)
    v["enlace_pdf"] = (f'<a class="pdf" href="{html.escape(w["pdf"], quote=True)}">📄 Manual completo en PDF</a>'
                       if w.get("pdf") else "")
    v.update(w["colores"])
    return v


def llenar(texto, v):
    for clave, valor in v.items():
        texto = texto.replace("{{" + clave + "}}", valor)
    if "{{" in texto:
        falta = texto[texto.index("{{"):texto.index("}}", texto.index("{{")) + 2]
        raise SystemExit(f"Falta el valor de {falta} en instructivos.json")
    return texto


def preparar(producto, musica_propia=False):
    destino = producto.videos
    (destino / "marca").mkdir(parents=True, exist_ok=True)
    v = valores(producto)
    for nombre in PLANTILLAS:
        (destino / nombre).write_text(llenar((WEB / nombre).read_text(encoding="utf-8"), v), encoding="utf-8",
                                      newline="\n")
    for nombre in DE_LA_MARCA:
        if nombre == "musica-fondo.m4a" and musica_propia and (destino / "marca" / nombre).exists():
            continue
        shutil.copy2(MARCA / nombre, destino / "marca" / nombre)
    if not (destino / producto.para_web()["logo"]).exists():
        print(f"  ! falta el logo del producto: {destino / producto.para_web()['logo']}")
    print(f"  ✓ página, reproductor y marca Consemco en {destino}")
