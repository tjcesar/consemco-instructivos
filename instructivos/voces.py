"""Narración de los instructivos: un audio por paso en videos/<id>/voz/.

Los audios se llaman 00 (el título, en la entrada), 01, 02… igual que los pasos, en .mp3, .m4a o .wav.
Pueden salir de una voz neural o grabarse con una persona (comando «textos»). voz.js guarda la duración y
el texto de cada audio: el reproductor alarga cada paso lo que dure su audio, y si el texto del paso cambió
después de grabar, ignora ese audio.

Motores de voz:
  eleven   ElevenLabs (voz de la marca Consemco: Fran, comercial y cálida). Pide un plan pago; la voz Fran,
           el plan Creator. La clave se lee de ~/.elevenlabs_key (o ELEVENLABS_API_KEY) y nunca se guarda aquí.
  edge     Voz neural de Microsoft con edge-tts, gratis (por defecto es-US-PalomaNeural).
El texto de cada paso se envía al servicio de voz elegido.
"""
import json
import os
import re
import subprocess

# Voz de la marca Consemco. Un producto puede cambiarla con "voz" en instructivos.json.
VOZ_CONSEMCO = {"motor": "eleven", "id": "crQgCQuWgUucmYHEPsrB",            # Fran (ElevenLabs, plan Creator)
                "modelo": "eleven_multilingual_v2",
                "ajustes": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35, "use_speaker_boost": True}}
VOZ_EDGE = {"motor": "edge", "id": "es-US-PalomaNeural", "velocidad": "+0%"}

# Lecturas comunes a cualquier producto; cada producto agrega las suyas en "pronunciar".
PRONUNCIAR_BASE = {r"\[F\d+\]": ""}   # atajos de teclado como [F12] no se leen


def voz_de(producto, motor=None):
    v = dict(producto.datos.get("voz") or VOZ_CONSEMCO)
    if motor and motor != v["motor"]:
        v = dict(VOZ_CONSEMCO if motor == "eleven" else VOZ_EDGE)
    return v


def nombre_voz(v):
    return f"elevenlabs:{v['id']}" if v["motor"] == "eleven" else v["id"]


def para_leer(producto, texto):
    for patron, cambio in {**producto.datos.get("pronunciar", {}), **PRONUNCIAR_BASE}.items():
        texto = re.sub(patron, cambio, texto)
    return re.sub(r"\s+", " ", texto).strip()


def leer_js(archivo):
    return json.loads(archivo.read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))


def textos(guion):
    """Lo que se narra: el título en la entrada y el texto de cada paso."""
    return [("00", guion["titulo"])] + [(f"{i + 1:02d}", p["texto"]) for i, p in enumerate(guion["pasos"])]


def duracion(archivo):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(archivo)],
                       capture_output=True, text=True, check=True)
    return round(float(r.stdout.strip()), 2)


def anotados(carpeta):
    js = carpeta / "voz.js"
    return leer_js(js)["pasos"] if js.exists() else {}


def voz_anotada(carpeta):
    js = carpeta / "voz.js"
    return leer_js(js).get("voz") if js.exists() else None


def buscar_audio(voz, clave):
    return next((a for ext in (".mp3", ".m4a", ".wav") if (a := voz / (clave + ext)).exists()), None)


def _clave_eleven():
    if os.environ.get("ELEVENLABS_API_KEY"):
        return os.environ["ELEVENLABS_API_KEY"].strip()
    return open(os.path.expanduser("~/.elevenlabs_key"), encoding="ascii").read().strip()


def _eleven(v, texto, destino):
    import urllib.request, urllib.error
    pedido = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{v['id']}?output_format=mp3_44100_128",
        data=json.dumps({"text": texto, "model_id": v.get("modelo", "eleven_multilingual_v2"),
                         "voice_settings": v.get("ajustes", VOZ_CONSEMCO["ajustes"])}).encode(),
        headers={"xi-api-key": _clave_eleven(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=120) as r:
            destino.write_bytes(r.read())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"ElevenLabs respondió {e.code}: {e.read()[:300].decode(errors='replace')}")


def _edge(v, texto, destino):
    import asyncio
    import edge_tts
    asyncio.run(edge_tts.Communicate(texto, v["id"], rate=v.get("velocidad", "+0%")).save(str(destino)))


def generar(producto, ident, rehacer=False, motor=None):
    """Genera los audios que faltan, cuyo texto cambió o que son de otra voz. Devuelve las claves nuevas."""
    v = voz_de(producto, motor)
    nombre = nombre_voz(v)
    carpeta = producto.videos / ident
    voz = carpeta / "voz"
    voz.mkdir(exist_ok=True)
    previos = anotados(carpeta)
    otra_voz = voz_anotada(carpeta) not in (None, nombre)
    nuevos = set()
    for clave, texto in textos(leer_js(carpeta / "guion.js")):
        actual = buscar_audio(voz, clave)
        previo = previos.get(clave, {})
        leido = para_leer(producto, texto)
        # También se rehace si cambió cómo se pronuncia (la tabla), aunque el texto sea el mismo.
        if rehacer or otra_voz or not actual or previo.get("texto") != texto or previo.get("leido") != leido:
            if actual and actual.suffix != ".mp3":
                actual.unlink()
            (_eleven if v["motor"] == "eleven" else _edge)(v, leido, voz / f"{clave}.mp3")
            nuevos.add(clave)
    print(f"  ✓ {len(nuevos)} audios generados con {nombre}" if nuevos else "  · los audios ya estaban al día")
    return nuevos, nombre


def medir(producto, ident, nuevos=(), nombre=None):
    """Mide los audios que haya y escribe voz.js."""
    carpeta = producto.videos / ident
    guion = leer_js(carpeta / "guion.js")
    voz = carpeta / "voz"
    previos = anotados(carpeta)
    pasos, faltan, viejos = {}, [], []
    for clave, texto in textos(guion):
        archivo = buscar_audio(voz, clave)
        if not archivo:
            faltan.append(clave)
            continue
        # El texto con que se grabó: el ya anotado, o el actual si el audio es nuevo.
        previo = previos.get(clave)
        grabado = texto if clave in nuevos or not previo or previo["archivo"] != archivo.name else previo["texto"]
        if grabado != texto:
            viejos.append(clave)
        leido = para_leer(producto, texto) if clave in nuevos else (previo or {}).get("leido")
        pasos[clave] = {"archivo": archivo.name, "dur": duracion(archivo), "texto": grabado, "leido": leido}
    nombre = nombre or voz_anotada(carpeta) or nombre_voz(voz_de(producto))
    (carpeta / "voz.js").write_text("window.VOZ = " + json.dumps({"voz": nombre, "pasos": pasos}, ensure_ascii=False,
                                                                  indent=1) + ";\n", encoding="utf-8")
    print(f"  ✓ voz.js: {len(pasos)} audios, {sum(p['dur'] for p in pasos.values()):.1f} s de narración")
    if faltan:
        print("  · sin audio:", ", ".join(faltan))
    if viejos:
        print("  ! el texto cambió después de grabar; se ignoran hasta regrabarlos:", ", ".join(viejos))


def escribir_textos(producto, ident):
    """voz/textos.txt: los textos por grabar, para hacerlo con una voz propia."""
    carpeta = producto.videos / ident
    (carpeta / "voz").mkdir(exist_ok=True)
    lineas = [f"{clave}  {texto}" for clave, texto in textos(leer_js(carpeta / "guion.js"))]
    (carpeta / "voz" / "textos.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"  ✓ voz/textos.txt ({len(lineas)} audios por grabar)")
