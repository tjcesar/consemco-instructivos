// Reproductor de instructivos animados (motor de instructivos de Consemco).
//
//   reproductor.html?g=factura-contado          página web interactiva (horizontal, o vertical en un celular)
//   reproductor.html?g=factura-contado&f=9x16   fuerza el formato vertical
//   ...&grabar                                  solo la escena, sin animar sola: «instructivos video» pinta cuadro a cuadro
//
// Todo el movimiento se calcula con pintar(t): el mismo segundo t siempre da la misma imagen.
// Por eso la página web y el video salen idénticos.
(() => {
  const q = new URLSearchParams(location.search);
  const id = q.get("g") || "factura-contado";
  const grabar = q.has("grabar");
  let formato = q.get("f") || (innerWidth < innerHeight && innerWidth < 760 ? "9x16" : "16x9");

  const $ = (s) => document.querySelector(s);
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const ease = (v) => (v = clamp(v), v < 0.5 ? 4 * v * v * v : 1 - Math.pow(-2 * v + 2, 3) / 2);
  const lerp = (a, b, k) => a + (b - a) * k;

  const s = document.createElement("script");
  s.src = id + "/guion.js";
  s.onload = () => {   // la narración (voz.js) es opcional: sin ella, el paso dura lo que tome leer el texto
    const v = document.createElement("script");
    v.src = id + "/voz.js";
    v.onload = v.onerror = iniciar;
    document.head.append(v);
  };
  s.onerror = () => document.body.append("No se encontró el instructivo «" + id + "».");
  document.head.append(s);

  function iniciar() {
    const G = window.GUION, P = G.pasos, N = P.length, IW = G.ancho, IH = G.alto;
    // Capturas de celular (más altas que anchas): se muestran enteras, como un teléfono, y el clic es un toque.
    const MOVIL = IH > IW;
    document.title = G.titulo + " · " + {{nombre_js}};
    $("#intro-titulo").textContent = $("#cab-titulo").textContent = $("#leer-titulo").textContent = G.titulo;
    $("#intro-sub").textContent = G.subtitulo || "";
    // Piezas para redes: un tip se presenta como tip y una promoción, solo con el nombre del producto.
    const etiqueta = { tip: " · Tip", promo: "" }[G.redes];
    if (etiqueta !== undefined) $("#intro small").textContent = {{nombre_js}} + etiqueta;
    if (G.redes === "promo") $("#chip").style.display = "none";   // una promoción no es un paso a paso

    // Una imagen por paso, ya cargada, para que cambiar de pantalla nunca deje un cuadro en blanco.
    const capas = P.map((p) => {
      const im = new Image();
      im.className = "capa"; im.src = id + "/" + p.img; im.alt = "";
      im.style.width = IW + "px"; im.style.height = IH + "px";
      $("#capas").append(im);
      return im;
    });
    const listo = Promise.all(capas.map((im) => im.decode().catch(() => {})));

    // ── Línea de tiempo ──────────────────────────────────────────
    // Con narración, cada paso dura lo que su audio (que empieza VOZ_INI s después) más un respiro.
    // Un audio grabado para otro texto se ignora: hay que volver a grabarlo (voces.py lo avisa).
    const VOZ = (window.VOZ && window.VOZ.pasos) || {}, VOZ_INI = 0.5;
    const vozDe = (k, texto) => {
      const v = VOZ[k];
      if (v && v.texto !== texto) { console.warn("La voz " + k + " es de otro texto; no se usa."); return null; }
      return v || null;
    };
    const voces = [];
    const vIntro = vozDe("00", G.titulo);
    const INTRO = vIntro ? Math.max(3.2, VOZ_INI + vIntro.dur + 0.9) : 3.2, CIERRE = 3.6;
    if (vIntro) voces.push({ archivo: id + "/voz/" + vIntro.archivo, inicio: VOZ_INI, dur: vIntro.dur });
    const segs = [{ tipo: "intro", ini: 0, dur: INTRO }];
    let T = INTRO;
    P.forEach((p, i) => {
      const v = vozDe(String(i + 1).padStart(2, "0"), p.texto);
      const dur = Math.max(Math.max(4.6, 2.7 + p.texto.length / 15), v ? VOZ_INI + v.dur + 1.1 : 0) + (i === N - 1 ? 1 : 0);
      if (v) voces.push({ archivo: id + "/voz/" + v.archivo, inicio: T + VOZ_INI, dur: v.dur });
      segs.push({ tipo: "paso", i, ini: T, dur }); T += dur;
    });
    segs.push({ tipo: "cierre", ini: T, dur: CIERRE }); T += CIERRE;

    // ── Formato y cámara ─────────────────────────────────────────
    let L; // medidas del formato actual
    function maquetar() {
      const v = formato === "9x16";
      L = v ? { W: 1080, H: 1920, VW: 1000, VH: MOVIL ? 1150 : 1080, zoom: 1.6, subir: 0, x0: 856 }
            : { W: 1920, H: 1080, VW: 1920, VH: 1080, zoom: 1.45, subir: MOVIL ? 0 : 150, x0: IW / 2 };
      // px: dónde queda el centro de la cámara en el visor. El teléfono en horizontal va a la izquierda
      // y el texto a su derecha.
      L.px = MOVIL && !v ? 600 : L.VW / 2;
      if (MOVIL) L.x0 = IW / 2;
      L.cubrir = MOVIL ? 0.92 * Math.min(L.VW / IW, L.VH / IH) : Math.max(L.VW / IW, L.VH / IH);
      const e = $("#escena");
      e.className = (v ? "v" : "h") + (MOVIL ? " movil" : "");
      e.style.width = L.W + "px"; e.style.height = L.H + "px";
      $("#b-formato").textContent = v ? "▭" : "▯";
      ajustar();
    }
    function ajustar() {
      const m = $("#marco");
      // El marco ocupa el ancho disponible (sin pasarse del alto de la ventana) y la escena se escala a él.
      // Un ResizeObserver lo reajusta también cuando aparece la barra de desplazamiento.
      m.style.width = grabar ? L.W + "px" : `min(100%, ${Math.floor(innerHeight * 0.82 * L.W / L.H)}px)`;
      const ancho = grabar ? L.W : m.clientWidth;
      m.style.height = ancho * L.H / L.W + "px";
      m.style.margin = "0 auto";
      $("#escena").style.transform = `scale(${ancho / L.W})`;
    }
    const centro = (o) => [o[0] + o[2] / 2, o[1] + o[3] / 2];
    function general() { return { x: L.x0, y: IH / 2, z: 1 }; }
    function vista(i) {
      const o = P[i].objetivo;
      if (!o) return general();
      const [cx, cy] = centro(o);
      const z = Math.min(L.zoom, (L.VW * 0.8) / (o[2] * L.cubrir));
      return { x: cx, y: cy + L.subir / (L.cubrir * z), z };
    }
    function fijar(c) {
      const s = L.cubrir * c.z, mw = L.VW / (2 * s), mh = L.VH / (2 * s);
      // Si la captura cabe entera en un sentido (el teléfono), queda centrada en ese sentido.
      return { x: 2 * mw >= IW ? IW / 2 : clamp(c.x, mw, IW - mw), y: 2 * mh >= IH ? IH / 2 : clamp(c.y, mh, IH - mh), s };
    }
    const enVisor = (cam, ix, iy) => [L.px + (ix - cam.x) * cam.s, L.VH / 2 + (iy - cam.y) * cam.s];

    // ── Pintar un instante ───────────────────────────────────────
    const cursor = $("#cursor"), anillo = $("#anillo"), onda = $("#onda"), rotulo = $("#rotulo");
    let pasoActual = -1;
    // Punta del cursor (la flecha) o centro del dedo (celular), en píxeles del dibujo de 42×51.
    const [CX, CY] = MOVIL ? [21, 25.5] : [3, 2];
    if (MOVIL) {
      cursor.innerHTML = '<circle cx="14" cy="17" r="9" style="fill:rgba(255,255,255,.55);stroke:var(--azul);stroke-width:2.5"/>';
      cursor.style.transformOrigin = `${CX}px ${CY}px`;
    }

    function pintarPaso(i, u) {
      const p = P[i], ultimo = i === N - 1;
      const desde = i > 0 ? vista(i - 1) : general();
      let hacia = vista(i);
      if (!p.objetivo) hacia = { ...hacia, z: 1 + 0.06 * clamp(u / 6) };
      const k = ease(u / 1.1);
      const cam = fijar({ x: lerp(desde.x, hacia.x, k), y: lerp(desde.y, hacia.y, k), z: lerp(desde.z, hacia.z, k) });

      // Pantallas: la anterior debajo, la nueva aparece encima.
      const ant = i > 0 ? i - 1 : i;
      const f = ant === i || P[ant].img === p.img ? 1 : ease(u / 0.3);
      capas.forEach((im, j) => {
        const ver = j === i || (j === ant && f < 1);
        im.style.display = ver ? "block" : "none";
        if (!ver) return;
        im.style.opacity = j === i ? f : 1;
        im.style.zIndex = j === i ? 2 : 1;
        im.style.transform = `translate(${L.px - cam.x * cam.s}px, ${L.VH / 2 - cam.y * cam.s}px) scale(${cam.s})`;
      });

      // Cursor
      const meta = p.objetivo ? centro(p.objetivo) : null;
      const previo = i > 0 && P[i - 1].objetivo ? centro(P[i - 1].objetivo) : null;
      let pos = null, op = 0;
      if (meta) {
        const ini = previo || [meta[0] + 170, meta[1] + 190];
        const m = ease((u - 0.55) / 0.9);
        pos = [lerp(ini[0], meta[0], m), lerp(ini[1], meta[1], m)];
        op = previo ? 1 : clamp((u - 0.35) / 0.3);
      } else if (previo) {
        pos = previo; op = 1 - clamp(u / 0.4);
      }
      const apretar = p.toca ? Math.sin(Math.PI * clamp((u - 1.5) / 0.3)) : 0;
      if (pos) {
        const [vx, vy] = enVisor(cam, pos[0], pos[1]);
        cursor.style.opacity = op;
        cursor.style.transform = `translate(${vx - CX}px, ${vy - CY}px) scale(${1 - 0.18 * apretar})`;
        const c = (u - 1.62) / 0.6;
        if (p.toca && c > 0 && c < 1) {
          const d = 26 + 110 * c;
          Object.assign(onda.style, { opacity: (1 - c) * 0.9, width: d + "px", height: d + "px",
            transform: `translate(${vx - d / 2}px, ${vy - d / 2}px)` });
        } else onda.style.opacity = 0;
      } else { cursor.style.opacity = 0; onda.style.opacity = 0; }

      // Recuadro con foco: oscurece lo demás
      if (p.objetivo) {
        const a = ease((u - 1.0) / 0.45), pad = 10 + 22 * (1 - a);
        const [x0, y0] = enVisor(cam, p.objetivo[0], p.objetivo[1]);
        const [x1, y1] = enVisor(cam, p.objetivo[0] + p.objetivo[2], p.objetivo[1] + p.objetivo[3]);
        Object.assign(anillo.style, { opacity: a, left: x0 - pad + "px", top: y0 - pad + "px",
          width: x1 - x0 + 2 * pad + "px", height: y1 - y0 + 2 * pad + "px",
          boxShadow: `0 0 0 6px rgba(43,91,240,.22), 0 0 0 4000px rgba(14,27,61,${0.32 * a})` });
      } else anillo.style.opacity = 0;

      // Texto
      if (pasoActual !== i) {
        pasoActual = i;
        $("#chip").textContent = ultimo && !p.objetivo ? "Listo" : `Paso ${i + 1} de ${N - (P[N - 1].objetivo ? 0 : 1)}`;
        $("#texto").textContent = p.texto;
        document.querySelectorAll("#puntos button").forEach((b, j) => b.classList.toggle("activo", j === i));
      }
      const a2 = ease((u - 0.1) / 0.45);
      rotulo.style.opacity = a2;
      const dy = `translateY(${18 * (1 - a2)}px)`;
      rotulo.style.transform = formato === "9x16" || MOVIL ? dy : `translateX(-50%) ${dy}`;
    }

    function pintar(t) {
      t = clamp(t, 0, T);
      $("#barra i").style.width = (100 * t / T) + "%";
      const g = segs.find((x) => t < x.ini + x.dur) || segs[segs.length - 1];
      const u = t - g.ini;
      const intro = $("#intro"), cierre = $("#cierre");
      if (g.tipo === "intro") {
        pintarPaso(0, 0);
        rotulo.style.opacity = 0;
        intro.style.opacity = u < INTRO - 0.6 ? 1 : 1 - ease((u - (INTRO - 0.6)) / 0.6);
        const e = ease(u / 0.8);
        intro.querySelector("h1").style.transform = `translateY(${30 * (1 - e)}px)`;
        intro.querySelector("h1").style.opacity = e;
        intro.querySelector("p").style.opacity = ease((u - 0.4) / 0.6);
        cierre.style.opacity = 0;
      } else if (g.tipo === "paso") {
        intro.style.opacity = 0; cierre.style.opacity = 0;
        pintarPaso(g.i, u);
      } else {
        const ult = segs[segs.length - 2];
        pintarPaso(ult.i, ult.dur);
        intro.style.opacity = 0;
        cierre.style.opacity = ease(u / 0.6);
        cierre.querySelector("h1").style.transform = `scale(${0.92 + 0.08 * ease(u / 0.8)})`;
      }
    }

    maquetar();

    if (grabar) {
      document.body.classList.add("grabar");
      window.ESCENA = { duracion: T, pintar, listo, segs, voces, pasos: P, guion: G,
        cambiarFormato: (f) => { formato = f; maquetar(); } };
      pintar(0);
      return;
    }

    // ── Página interactiva ───────────────────────────────────────
    let t = 1.2, tocando = false, antes = 0;
    const play = $("#b-play");
    function bucle(ahora) {
      if (tocando) {
        t += Math.min(0.1, (ahora - antes) / 1000);
        if (t >= T) { t = T; tocando = false; play.textContent = "↺"; sincronizarMusica(); }
      }
      antes = ahora;
      narrar();
      pintar(t);
      requestAnimationFrame(bucle);
    }
    // Música de fondo: suena solo mientras se reproduce; el botón 🔊 la silencia y se recuerda.
    const musica = new Audio("marca/musica-fondo.m4a");
    musica.loop = true; musica.volume = 0.18;
    const sonido = $("#b-sonido");
    let mudo = localStorage.getItem("instructivo-mudo") === "1";
    const pintarSonido = () => { sonido.textContent = mudo ? "🔇" : "🔊"; sonido.title = mudo ? "Activar música" : "Silenciar música"; };
    const sincronizarMusica = () => { if (tocando && !mudo) musica.play().catch(() => {}); else musica.pause(); };
    sonido.onclick = (e) => { e.stopPropagation(); mudo = !mudo; localStorage.setItem("instructivo-mudo", mudo ? "1" : "0"); pintarSonido(); sincronizarMusica(); };
    pintarSonido();
    // Narración en la web: suena el audio del paso en curso, desde el punto exacto si se saltó a la mitad.
    // Mientras habla, la música baja.
    let hablando = null;
    const audios = new Map(voces.map((v) => [v, Object.assign(new Audio(v.archivo), { preload: "auto" })]));
    function narrar() {
      const v = tocando ? voces.find((x) => t >= x.inicio && t < x.inicio + x.dur) : null;
      if (v !== hablando) {
        if (hablando) audios.get(hablando).pause();
        hablando = v;
        if (v) { const a = audios.get(v); a.currentTime = t - v.inicio; a.play().catch(() => {}); }
      }
      musica.volume = hablando ? 0.06 : 0.18;
    }
    function alternar() {
      if (t >= T) { t = 0; musica.currentTime = 0; }
      tocando = !tocando;
      play.textContent = tocando ? "❚❚" : "▶";
      sincronizarMusica();
    }
    const inicioPaso = (i) => segs[i + 1].ini;
    function irA(i) { t = inicioPaso(clamp(i, 0, N - 1)); if (!tocando) alternar(); }
    function actual() { const g = segs.find((x) => t < x.ini + x.dur) || segs[segs.length - 1]; return g.tipo === "intro" ? -1 : g.tipo === "cierre" ? N : g.i; }

    P.forEach((p, i) => {
      const b = document.createElement("button");
      b.textContent = i + 1; b.title = p.texto; b.onclick = () => irA(i);
      $("#puntos").append(b);
      const li = document.createElement("li");
      li.textContent = p.texto; li.onclick = () => { irA(i); scrollTo({ top: 0, behavior: "smooth" }); };
      $("#lista").append(li);
    });
    play.onclick = alternar;
    $("#marco").onclick = alternar;
    $("#b-ant").onclick = () => { const a = actual(); irA(t - inicioPaso(Math.max(a, 0)) > 1.2 ? a : a - 1); };
    $("#b-sig").onclick = () => irA(actual() + 1);
    $("#b-formato").onclick = () => { formato = formato === "9x16" ? "16x9" : "9x16"; maquetar(); };
    addEventListener("resize", ajustar);
    new ResizeObserver(() => ajustar()).observe($("#pagina"));
    addEventListener("keydown", (e) => {
      if (e.key === " ") { e.preventDefault(); alternar(); }
      if (e.key === "ArrowRight") $("#b-sig").click();
      if (e.key === "ArrowLeft") $("#b-ant").click();
    });
    listo.then(() => requestAnimationFrame((a) => { antes = a; bucle(a); }));
  }
})();
