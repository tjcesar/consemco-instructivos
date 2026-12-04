"""Ayudas para recorrer la app de demostración con Playwright: abrir, tocar, escribir y elegir.

Dos modos, según cómo esté hecha la app (campo "modo" de instructivos.json):
  flutter  Flutter dibuja en un lienzo; los elementos se buscan en su árbol de accesibilidad (<flt-semantics>),
           que se enciende al iniciar y se vuelve a encender al cambiar de pantalla.
  web      Una página HTML normal (React, Vue, Angular, HTML simple): se buscan botones, enlaces, campos y
           cualquier elemento con role o aria-label.
Los campos de texto sin etiqueta se tocan por coordenadas (ventana de 1440×900 en píxeles CSS).
"""
import os
from playwright.sync_api import sync_playwright

CHROME = os.environ.get("INSTRUCTIVOS_CHROME") or os.environ.get(
    "MANUAL_CHROME", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
MODO = "flutter"
MENU = ("Popup menu", "menu")   # la lista abierta de un desplegable de Flutter (en web, use el role de su app)

_pw = None


def abrir(url, ancho=1440, alto=900, movil=False):
    global _pw
    if _pw is None:
        _pw = sync_playwright().start()
    nav = _pw.chromium.launch(executable_path=CHROME) if os.path.exists(CHROME) else _pw.chromium.launch()
    opciones = dict(viewport={"width": ancho, "height": alto}, device_scale_factor=2, locale="es-DO")
    if movil:
        opciones.update(is_mobile=True, has_touch=True, device_scale_factor=3)
    pg = nav.new_context(**opciones).new_page()
    pg.goto(url)
    if MODO == "flutter":
        for _ in range(30):  # espera a que Flutter termine de cargar
            pg.wait_for_timeout(1000)
            activar(pg)
            if pg.evaluate("document.querySelectorAll('flt-semantics [role=button]').length"):
                break
    else:
        pg.wait_for_load_state("networkidle")
    pg.wait_for_timeout(1500)
    return pg


def cerrar(pg):
    pg.context.browser.close()


def terminar():
    global _pw
    if _pw:
        _pw.stop()
        _pw = None


def activar(pg):
    """Flutter: enciende el árbol de accesibilidad (se apaga al cambiar de pantalla). En web no hace nada."""
    if MODO == "flutter":
        pg.evaluate("document.querySelector('flt-semantics-placeholder')?.click()")
        pg.wait_for_timeout(500)


_BUSCAR_FLUTTER = r"""([t, rol, exacto]) => Array.from(document.querySelectorAll('flt-semantics')).filter(e => {
  const l = (e.getAttribute('aria-label') || (e.childElementCount == 0 ? e.textContent : '') || '').replace(/\s+/g, ' ').trim();
  if (!l) return false;
  if (rol && e.getAttribute('role') !== rol) return false;
  return exacto ? l === t : l.toLowerCase().includes(t.toLowerCase());
}).map(e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }).filter(a => a[2] > 0)"""

_BUSCAR_WEB = r"""([t, rol, exacto]) => {
  const natural = {A: 'link', BUTTON: 'button', SELECT: 'combobox', TEXTAREA: 'textbox', LI: 'listitem'};
  const rolDe = e => e.getAttribute('role') || natural[e.tagName] ||
    (e.tagName === 'INPUT' ? ({checkbox: 'checkbox', radio: 'radio', button: 'button', submit: 'button'}[e.type] || 'textbox') : '');
  const nombre = e => (e.getAttribute('aria-label') || e.getAttribute('placeholder') || e.innerText || e.value || '')
    .replace(/\s+/g, ' ').trim();
  return Array.from(document.querySelectorAll('a,button,input,select,textarea,li,[role],[aria-label]')).filter(e => {
    if (rol && rolDe(e) !== rol) return false;
    const l = nombre(e); if (!l) return false;
    return exacto ? l === t : l.toLowerCase().includes(t.toLowerCase());
  }).map(e => { const r = e.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }).filter(a => a[2] > 0);
}"""


def rect(pg, texto, rol=None, n=0, exacto=False):
    """Rectángulo (x, y, ancho, alto) del n-ésimo elemento cuyo nombre contiene el texto (o es igual, con exacto)."""
    res = pg.evaluate(_BUSCAR_FLUTTER if MODO == "flutter" else _BUSCAR_WEB, [texto, rol, exacto])
    if len(res) <= n:
        raise RuntimeError(f"No se encontró «{texto}» en la pantalla")
    return res[n]


def tocar(pg, texto, rol="button", n=0, exacto=False, espera=1200):
    x, y, w, h = rect(pg, texto, rol, n, exacto)
    pg.mouse.click(x + w / 2, y + h / 2)
    pg.wait_for_timeout(espera)
    activar(pg)


def tocar_en(pg, x, y, espera=600):
    pg.mouse.click(x, y)
    pg.wait_for_timeout(espera)


def escribir(pg, texto, espera=1500):
    pg.keyboard.type(texto, delay=35)
    pg.wait_for_timeout(espera)
    activar(pg)


def campo(pg, x, y, texto):
    """Escribe en un campo (tocado por coordenadas), reemplazando lo que tenga."""
    tocar_en(pg, x, y, 300)
    pg.keyboard.press("Control+A")
    pg.keyboard.type(texto, delay=30)
    pg.wait_for_timeout(400)


def cerrar_dialogo(pg):
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(1000)
    activar(pg)


def elegir(pg, opcion, espera=1000):
    """Toca una opción de la lista abierta de un desplegable."""
    tocar(pg, opcion, rol="menuitem" if MODO == "flutter" else "option", espera=espera)


def pestana(pg, nombre, espera=2500):
    """Cierra los diálogos que queden abiertos y abre una pestaña."""
    for _ in range(4):
        try:
            tocar(pg, nombre, rol="tab", espera=espera)
            return
        except RuntimeError:
            cerrar_dialogo(pg)
    raise RuntimeError(f"No se pudo abrir la pestaña «{nombre}»")


def deslizar(pg, x, y, distancia, espera=1200):
    """Celular: desliza el dedo hacia arriba (distancia > 0 baja la pantalla). En modo celular la rueda del ratón
    apenas mueve la página; un gesto táctil sí."""
    cdp = pg.context.new_cdp_session(pg)
    cdp.send("Input.synthesizeScrollGesture", {"x": x, "y": y, "yDistance": -distancia, "speed": 1200,
                                               "gestureSourceType": "touch"})
    cdp.detach()
    pg.wait_for_timeout(espera)
    activar(pg)
