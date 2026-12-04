"""Convierte un instructivo animado (<videos>/reproductor.html) en MP4, cuadro a cuadro.

La música de fondo es <videos>/marca/musica-fondo.m4a (la de la marca Consemco, «corporativo optimista» de
Eleven Music, salvo que el producto ponga otra); se repite lo que haga falta y entra y sale con un fundido.
Mientras habla la voz, la música baja sola.

No necesita la app ni el backend: solo las capturas y el guion de <videos>/<id>/ (y voz.js si hay narración).
Requiere ffmpeg en el PATH. En <videos>/salida/ quedan, por instructivo:
  <id>-16x9.mp4 y <id>-9x16.mp4   los videos
  <id>.srt                        subtítulos para subir a YouTube (los del video vertical ya van en la imagen)
  <id>-youtube.txt                título, descripción y capítulos listos para pegar en YouTube
  <id>-publicacion.txt            en las piezas para redes (REDES): el texto para acompañar la publicación
"""
import subprocess

from playwright.sync_api import sync_playwright

from . import navegador

MEDIDAS = {"16x9": (1920, 1080), "9x16": (1080, 1920)}
VOLUMEN = 0.35   # 1 = como viene la pista; 0.35 queda de fondo sin molestar
MUESTRAS = [1.5, 4.5, 6.0, 9.0, 30.0]


def grabar(pw, producto, ident, formato, fps, muestras, musica, volumen):
    ancho, alto = MEDIDAS[formato]
    nav = pw.chromium.launch(executable_path=navegador.CHROME)
    pg = nav.new_page(viewport={"width": ancho, "height": alto}, device_scale_factor=1)
    pg.goto((producto.videos / "reproductor.html").as_uri() + f"?g={ident}&f={formato}&grabar")
    pg.wait_for_function("window.ESCENA")
    pg.evaluate("ESCENA.listo")
    pg.evaluate("document.fonts.ready")
    total = pg.evaluate("ESCENA.duracion")
    salida = producto.salida
    salida.mkdir(exist_ok=True)
    escena = pg.evaluate("({segs: ESCENA.segs, voces: ESCENA.voces, pasos: ESCENA.pasos, guion: ESCENA.guion})")
    if not muestras and escena["guion"].get("redes"):
        texto_publicacion(producto, ident, escena["guion"], total, salida)
    elif formato == "16x9" and not muestras:
        textos_youtube(producto, ident, escena, total, salida)

    if muestras:
        for t in muestras:
            pg.evaluate("t => ESCENA.pintar(t)", t)
            pg.screenshot(path=str(salida / f"{ident}-{formato}-{t:05.1f}s.png"))
        print(f"  ✓ {len(muestras)} muestras {formato}")
        nav.close()
        return

    destino = salida / f"{ident}-{formato}.mp4"
    mudo = destino.with_suffix(".mudo.mp4") if musica else destino
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(fps),
                           "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                           "-preset", "medium", "-movflags", "+faststart", str(mudo)], stdin=subprocess.PIPE)
    cuadros = int(total * fps) + 1
    for n in range(cuadros):
        pg.evaluate("t => ESCENA.pintar(t)", n / fps)
        ff.stdin.write(pg.screenshot(type="jpeg", quality=93))
        if n % (fps * 5) == 0:
            print(f"\r  {formato}: {n / fps:5.1f} de {total:.1f} s", end="", flush=True)
    ff.stdin.close()
    ff.wait()
    nav.close()
    if musica or escena["voces"]:
        poner_audio(producto, mudo, destino, total, musica, volumen, escena["voces"])
        mudo.unlink()
    print(f"\r  ✓ {destino.name}  ({total:.1f} s, {destino.stat().st_size / 1e6:.1f} MB)")


def poner_audio(producto, mudo, destino, total, musica, volumen, voces):
    """Música de fondo (con fundidos) y, si hay, la narración encima. La voz «agacha» la música."""
    entradas = ["-i", str(mudo)]
    filtros, k = [], 1
    if musica:
        entradas += ["-stream_loop", "-1", "-i", str(musica)]
        filtros.append(f"[{k}:a]volume={volumen},afade=t=in:d=1.5,afade=t=out:st={max(0.0, total - 2.5):.2f}:d=2.5[m]")
        k += 1
    for j, v in enumerate(voces):
        entradas += ["-i", str(producto.videos / v["archivo"])]
        ms = int(v["inicio"] * 1000)
        filtros.append(f"[{k}:a]aformat=sample_rates=44100:channel_layouts=stereo,adelay={ms}|{ms}[v{j}]")
        k += 1
    if voces:
        etiquetas = "".join(f"[v{j}]" for j in range(len(voces)))
        filtros.append(f"{etiquetas}amix=inputs={len(voces)}:normalize=0,loudnorm=I=-16:TP=-1.5,apad[voz]")
        if musica:
            filtros.append("[voz]asplit[voz1][voz2]")
            filtros.append("[m][voz1]sidechaincompress=threshold=0.015:ratio=10:attack=15:release=450[mb]")
            filtros.append("[mb][voz2]amix=inputs=2:normalize=0[a]")
        else:
            filtros.append("[voz]anull[a]")
    else:
        filtros.append("[m]anull[a]")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *entradas, "-filter_complex", ";".join(filtros),
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.3f}",
                    "-movflags", "+faststart", str(destino)], check=True)


def reloj(t, srt=False):
    h, resto = divmod(t, 3600)
    m, s = divmod(resto, 60)
    if srt:
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s % 1) * 1000)) % 1000:03d}"
    return f"{int(m)}:{int(s):02d}" if not h else f"{int(h)}:{int(m):02d}:{int(s):02d}"


def textos_youtube(producto, ident, escena, total, salida):
    g, pasos = escena["guion"], escena["pasos"]
    trozos = [x for x in escena["segs"] if x["tipo"] == "paso"]
    # Subtítulos: el texto de cada paso mientras está en pantalla.
    srt = []
    for n, x in enumerate(trozos, 1):
        srt.append(f"{n}\n{reloj(x['ini'] + 0.1, True)} --> {reloj(x['ini'] + x['dur'] - 0.05, True)}\n"
                   f"{pasos[x['i']]['texto']}\n")
    (salida / f"{ident}.srt").write_text("\n".join(srt), encoding="utf-8")

    # Capítulos de YouTube: el primero en 0:00, al menos 3 y de 10 s o más cada uno; se juntan pasos cortos.
    # Cada capítulo se nombra con los pasos que junta: «Buscar y agregar el artículo».
    marcas = [[pasos[x["i"]].get("corto") or f"Paso {x['i'] + 1}", x["ini"]] for x in trozos]
    if marcas:
        marcas[0][1] = 0.0   # la entrada va con el primer paso
    grupos = []
    for nombre, ini in marcas:
        if grupos and ini - grupos[-1][1] < 10:
            grupos[-1][0].append(nombre)
        else:
            grupos.append([[nombre], ini])
    if len(grupos) > 1 and total - grupos[-1][1] < 10:
        grupos[-2][0] += grupos.pop()[0]

    def unir(n):
        n = [n[0]] + [x[0].lower() + x[1:] for x in n[1:]]
        return n[0] if len(n) == 1 else ", ".join(n[:-1]) + " y " + n[-1]
    caps = [[unir(n), ini] for n, ini in grupos]
    yt = producto.datos.get("youtube", {})
    marca = producto.nombre
    lineas = [g["titulo"] + " | " + marca, "", "── Título ──", f"{g['titulo']} | {marca}", "",
              "── Descripción ──", f"{g['titulo']}: {g.get('subtitulo', '')}.".replace(":.", "."),
              yt.get("descripcion", f"Instructivo paso a paso de {marca}."), "", "Pasos:"]
    lineas += [f"{i}. {p['texto']}" for i, p in enumerate(pasos, 1)]
    if len(caps) >= 3:
        lineas += ["", "Capítulos:"] + [f"{reloj(ini)} {nombre}" for nombre, ini in caps]
    lineas += ["", yt.get("enlace", "Más instructivos y el manual completo: [enlace al centro de ayuda]")]
    if yt.get("etiquetas"):
        lineas += ["", yt["etiquetas"]]
    (salida / f"{ident}-youtube.txt").write_text("\n".join(lineas[2:]) + "\n", encoding="utf-8")
    print(f"  ✓ {ident}.srt y {ident}-youtube.txt" + ("" if len(caps) >= 3 else " (sin capítulos: es muy corto)"))


def texto_publicacion(producto, ident, g, total, salida):
    """Texto para pegar al publicar un corto, un tip o una promoción en Instagram, TikTok, Facebook o YouTube Shorts."""
    yt = producto.datos.get("youtube", {})
    redes = producto.datos.get("redes", {})
    lineas = [g["titulo"], "", g.get("publicacion") or g.get("subtitulo", "")]
    if redes.get("llamado"):
        lineas += ["", redes["llamado"]]
    etiquetas = redes.get("etiquetas") or yt.get("etiquetas")
    if etiquetas:
        lineas += ["", etiquetas]
    lineas += ["", f"(Duración: {reloj(total)})"]
    (salida / f"{ident}-publicacion.txt").write_text("\n".join(lineas) + "\n", encoding="utf-8")


def formatos_de(producto, ident):
    from .guion import leer_guion
    return leer_guion(str(producto.videos / ident)).get("formatos") or ["16x9", "9x16"]


def videos(producto, ids, formatos=None, fps=30, muestras=None, musica=None, sin_musica=False,
           volumen=VOLUMEN):
    """muestras=[] usa los instantes de MUESTRAS; None graba el video completo."""
    if musica is None:
        musica = producto.videos / "marca" / "musica-fondo.m4a"
    musica = None if sin_musica or not musica or not musica.exists() else musica
    if muestras is not None and not muestras:
        muestras = MUESTRAS
    with sync_playwright() as pw:
        for ident in ids:
            print("Video:", ident)
            for f in formatos or formatos_de(producto, ident):
                grabar(pw, producto, ident, f, fps, muestras, musica, volumen)
