# Instructivos Consemco

Motor de instructivos de **Consemco** para todos sus sistemas y servicios. Recorre la app de demostración,
captura cada paso y arma:

- un **instructivo animado** en la web (cursor, zoom, recuadros, narración y subtítulos), con página índice y buscador;
- **videos MP4** horizontales (16:9, YouTube) y verticales (9:16, reels y estados), con voz y música de fondo;
- subtítulos `.srt` y el texto para YouTube (título, descripción y capítulos).

La marca Consemco va en todos: el «Desarrollado por» con el logo en la entrada y el cierre, la voz Fran
(ElevenLabs) y la música «corporativo optimista» (Eleven Music).

## Instalar

```powershell
pip install -e C:\ruta\a\consemco-instructivos
python -m playwright install chromium   # si no usa el Chrome instalado
```

Hace falta `ffmpeg` en el PATH. Con Chrome instalado en la ruta normal se usa ese (o `INSTRUCTIVOS_CHROME`).

## Agregar un producto

En el repositorio del producto (por ejemplo `docs/manual/`):

1. **`instructivos.json`**: nombre, lema, logo, colores, series, URL de la demo, modo (`flutter` o `web`),
   cómo pronunciar siglas, textos de YouTube. Ver la descripción completa en `instructivos/producto.py` y el
   ejemplo en `ejemplo/`.
2. **Módulo de guiones** (`guiones` en el JSON): `GUIONES` con cada instructivo y `entrar(pg)` para iniciar sesión.
   Cada guion llama `g.paso(texto, objetivo, accion, corto)`; las ayudas están en `instructivos.navegador`
   (`tocar`, `campo`, `elegir`, `pestana`…).
3. Correr, dentro de la carpeta del producto:

```powershell
instructivos preparar                     # página, reproductor y marca Consemco en la carpeta de videos
instructivos guion factura-contado        # captura los pasos en la demo
instructivos revisar factura-contado      # hoja para revisar los recuadros
instructivos voces factura-contado        # narración (voz Fran) y voz.js
instructivos video factura-contado        # MP4 16:9 y 9:16 en videos/salida
```

`instructivos video … --muestras` deja unos cuadros sueltos en PNG para revisar sin grabar todo.

### Piezas para redes sociales

- **Cortos, tips y promociones** con pasos ya capturados: en el módulo de guiones, `REDES = {id: dict(titulo,
  subtitulo, tipo="corto"|"tip"|"promo", formatos=["9x16"], texto, pasos=[(instructivo, n, texto[, objetivo]), …])}`.
  `instructivos redes` arma sus carpetas (sin tocar la demo); después, `voces` y `video` como siempre.
  `objetivo=None` quita el recuadro de ese paso.
- **Capturas en un celular:** un guion con `movil=(390, 844)` se recorre con la ventana y el tacto de un celular
  (`deslizar` baja la pantalla). El reproductor lo muestra como un teléfono, y el clic se ve como un toque.
- Las piezas con `redes` no salen en la página de instructivos. En `salida/` dejan `<id>-publicacion.txt` con el
  texto para publicar, el llamado y las etiquetas (`"redes": {"llamado": …, "etiquetas": …}` en `instructivos.json`).
- En una promoción no se muestra «Paso N de M»; en un tip, la entrada dice «Tip».

## Reglas de la casa

- Las capturas se hacen **siempre en una demo**, nunca en producción: los guiones crean facturas, cobros, etc.
- Cuando se elige algo de un menú desplegable, un paso lo muestra **abierto con sus opciones**.
- La narración lee las siglas como se dicen; agregue las del producto en `pronunciar`.
- La clave de ElevenLabs se lee de `~/.elevenlabs_key` (o `ELEVENLABS_API_KEY`) y nunca se guarda en un repositorio.
  Con `"voz": {"motor": "edge", …}` se usa la voz gratis de Microsoft.

## Estructura

```
instructivos/
  producto.py   lee instructivos.json
  navegador.py  Playwright: abrir, tocar, escribir, elegir (modos flutter y web)
  guion.py      captura de pasos y catalogo.js
  voces.py      narración (ElevenLabs o edge-tts) y voz.js
  video.py      MP4, música, subtítulos y texto para YouTube
  web.py        llena las plantillas de web/ con los datos del producto
  revisar.py    hoja de revisión de un guion
  musica.py     pistas de música propias, sintetizadas (alternativa a Eleven Music)
  web/          plantillas: index.html, reproductor.html/.js/.css
  marca/        logo de Consemco, música de fondo y opciones
ejemplo/        un producto de ejemplo (página HTML simple, modo web)
```

## Productos que lo usan

- **FlexiFact Cloud** (facturación electrónica e-CF): `FlexiFact Cloud/docs/manual/instructivos.json`
