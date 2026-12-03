"""Guiones de ejemplo: una página HTML simple (modo «web»), sin inicio de sesión."""
from instructivos.navegador import campo, elegir, rect, tocar


def nueva_cita(g):
    g.paso("Toque «Nueva cita» para agendar una visita.", ("Nueva cita", "button"),
           lambda: tocar(g.pg, "Nueva cita"), corto="Nueva cita")
    x, y, w, h = rect(g.pg, "Nombre del cliente", "textbox")
    g.paso("Escriba el nombre del cliente.", (x, y, w, h),
           lambda: campo(g.pg, x + w / 2, y + h / 2, "María Pérez"), corto="Cliente")
    g.paso("Elija el servicio en la lista.", ("Servicio", "combobox"),
           lambda: g.pg.select_option("#servicio", "Consultoría"), corto="Servicio")
    g.paso("Toque «Guardar».", ("Guardar", "button"), lambda: tocar(g.pg, "Guardar"), corto="Guardar")
    g.paso("¡Listo! La cita quedó en la agenda.", ("María Pérez", "listitem"))


GUIONES = {
    "nueva-cita": dict(fn=nueva_cita, titulo="Agendar una cita", subtitulo="Cliente, servicio y listo",
                       serie="Empiece aquí", orden=1, sin_entrar=True),
}
