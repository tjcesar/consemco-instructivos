"""Compone la música de fondo de los instructivos: pistas originales, sin derechos de terceros.

    python musica.py                 # las tres opciones en instructivos/marca/opciones/
    python musica.py pop             # solo una
    python musica.py pop --elegir    # además la copia como instructivos/marca/musica-fondo.m4a (la de la marca; «preparar» la copia a cada producto)

Todo se sintetiza aquí, nota por nota y golpe por golpe, sin muestras ni grabaciones ajenas: la pista es
propia y se puede usar en YouTube y redes sin reclamos. Cada pista es un bucle que cierra sin salto.
Requiere ffmpeg para el eco, el estéreo y la compresión.
"""
import math
import random
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
SR = 32000
MARCA = Path(__file__).resolve().parent / "marca"   # la marca Consemco, compartida por todos los productos


def hz(nota):
    return 440 * 2 ** ((nota - 69) / 12)


class Pista:
    def __init__(self, bpm, compases):
        self.negra = 60 / bpm
        self.dur = compases * 4 * self.negra
        self.n = int(self.dur * SR)
        self.tono = [0.0] * self.n     # instrumentos con nota (se "agachan" con el bombo)
        self.bateria = [0.0] * self.n
        self.rnd = random.Random(11)

    def nota(self, ini, dur, nota, vol, ataque=0.005, caida=0.25, armonicos=(1.0,), deriva=0.0, bus=None):
        bus = self.tono if bus is None else bus
        f = hz(nota)
        a, largo = int(ini * SR), int(dur * SR)
        w = [2 * math.pi * f * (k + 1) * (1 + deriva) / SR for k in range(len(armonicos))]
        cola = SR * 0.04
        for i in range(largo):
            t = i / SR
            env = min(1.0, t / ataque) * (math.exp(-t / caida) if caida else 1.0)
            if largo - i < cola:
                env *= (largo - i) / cola
            s = 0.0
            for k, amp in enumerate(armonicos):
                s += amp * math.sin(w[k] * i)
            bus[(a + i) % self.n] += vol * env * s   # lo que se pasa del final cae al principio: bucle sin salto

    def bombo(self, ini, vol=0.9):
        a, fase = int(ini * SR), 0.0
        for i in range(int(0.35 * SR)):
            t = i / SR
            f = 48 + 110 * math.exp(-t / 0.035)
            fase += 2 * math.pi * f / SR
            self.bateria[(a + i) % self.n] += vol * math.exp(-t / 0.11) * math.sin(fase)

    def ruido(self, ini, dur, vol, caida, brillo=0.85, golpes=1):
        """Platillos, palmas y shaker: ruido filtrado. brillo alto = más agudo. golpes > 1 = palmada."""
        a, prev, y = int(ini * SR), 0.0, 0.0
        for i in range(int(dur * SR)):
            t = i / SR
            x = self.rnd.uniform(-1, 1)
            hp = x - brillo * prev        # quita graves
            prev = x
            y = 0.55 * y + 0.45 * hp      # suaviza lo más chillón
            env = math.exp(-t / caida)
            if golpes > 1 and t < 0.03:
                env *= 0.6 + 0.4 * math.cos(2 * math.pi * t * golpes / 0.03)
            self.bateria[(a + i) % self.n] += vol * env * y

    def mezclar(self, bombeo=0.45):
        """El tono baja un poco en cada pulso (efecto «sidechain») para que la pista respire y empuje."""
        out = []
        for i in range(self.n):
            tb = (i / SR) % self.negra
            g = 1 - bombeo * math.exp(-tb / 0.09)
            out.append(self.tono[i] * g + self.bateria[i])
        pico = max(abs(x) for x in out) or 1
        return [x / pico * 0.85 for x in out]


# ── Estilos ─────────────────────────────────────────────────────────────

PLUCK = (1.0, 0.45, 0.2, 0.1)
MARIMBA = (1.0, 0.0, 0.22, 0.0, 0.06)
PAD = (1.0, 0.3, 0.12)


def pop():
    """Pop optimista: 118 ppm, Sol mayor, Sol–Re–Mi menor–Do. Bombo a negras, palmas en 2 y 4,
    bajo en corcheas, arpegio en semicorcheas y una melodía corta en la segunda vuelta."""
    acordes = [[43, 55, 59, 62, 67], [38, 50, 54, 57, 62], [40, 52, 55, 59, 64], [36, 48, 52, 55, 60]]
    p = Pista(118, 16)
    q = p.negra
    for c in range(16):
        ac = acordes[(c // 2) % 4]
        ini = c * 4 * q
        for b in range(4):
            p.bombo(ini + b * q)
            p.ruido(ini + b * q + q / 2, 0.08, 0.16, 0.025, 0.95)           # platillo a contratiempo
            if b in (1, 3):
                p.ruido(ini + b * q, 0.25, 0.5, 0.06, 0.6, golpes=3)        # palmas
        for e in range(8):
            p.nota(ini + e * q / 2, q / 2 * 0.9, ac[0] - 12 + 12, 0.30, 0.004, 0.18, (1.0, 0.5, 0.2))
        figura = [ac[2], ac[3], ac[4], ac[3] + 12]
        for s in range(16):
            p.nota(ini + s * q / 4, 0.3, figura[s % 4] + 12, 0.10 if s % 4 == 0 else 0.07, 0.003, 0.12, PLUCK)
        for nt in ac[2:5]:
            p.nota(ini, 4 * q, nt, 0.04, 0.3, 0, PAD, 0.0015)
        if c >= 8:   # segunda vuelta: melodía
            mel = {0: ac[4] + 12, 3: ac[3] + 12, 6: ac[4] + 12, 8: ac[4] + 14, 11: ac[3] + 12, 14: ac[2] + 12}
            for s, nt in mel.items():
                p.nota(ini + s * q / 2, q * 0.9, nt + 12, 0.11, 0.01, 0.35, (1.0, 0.0, 0.3, 0.0, 0.1))
    return p, 0.5


def tropical():
    """Tropical: 108 ppm, La menor, La menor–Fa–Do–Sol. Bajo a contratiempo, marimba con ritmo 3-3-2,
    shaker en semicorcheas y aro en 2 y 4. Alegre y caribeño."""
    acordes = [[45, 57, 60, 64, 69], [41, 53, 57, 60, 65], [36, 48, 52, 55, 60], [43, 55, 59, 62, 67]]
    p = Pista(108, 16)
    q = p.negra
    tresillo = [0, 3, 6, 8, 11, 14]          # posiciones en semicorcheas de un compás (3-3-2-3-3-2)
    for c in range(16):
        ac = acordes[c % 4]
        ini = c * 4 * q
        for b in range(4):
            p.bombo(ini + b * q, 0.8)
            p.nota(ini + b * q + q / 2, q / 2 * 0.85, ac[0], 0.32, 0.004, 0.2, (1.0, 0.4, 0.15))   # bajo a contratiempo
            if b in (1, 3):
                p.ruido(ini + b * q, 0.12, 0.35, 0.03, 0.7)                                       # aro
        for s in range(16):
            p.ruido(ini + s * q / 4, 0.05, 0.09 if s % 2 else 0.05, 0.015, 0.97)                 # shaker
        notas = [ac[3], ac[4], ac[2] + 12, ac[4], ac[3] + 12, ac[4]]
        for k, s in enumerate(tresillo):
            p.nota(ini + s * q / 4, 0.6, notas[k] + 12, 0.12, 0.002, 0.2, MARIMBA)
        for nt in ac[2:5]:
            p.nota(ini, 4 * q, nt, 0.03, 0.4, 0, PAD, 0.002)
        if c >= 8 and c % 2 == 0:   # segunda vuelta: respuesta aguda de la marimba
            for k, s in enumerate((2, 4, 7)):
                p.nota(ini + 4 * q + s * q / 4 - 4 * q / 2, 0.5, ac[4] + 24 - 2 * k, 0.08, 0.002, 0.18, MARIMBA)
    return p, 0.4


def electro():
    """Electro corporativo: 126 ppm, Re mayor, Re–Si menor–Sol–La. Bombo a negras, platillo abierto a
    contratiempo, bajo en semicorcheas entre bombos y secuencia brillante con saltos de octava."""
    acordes = [[38, 50, 54, 57, 62], [35, 47, 50, 54, 59], [43, 55, 59, 62, 67], [45, 57, 61, 64, 69]]
    p = Pista(126, 16)
    q = p.negra
    for c in range(16):
        ac = acordes[(c // 2) % 4]
        ini = c * 4 * q
        for b in range(4):
            p.bombo(ini + b * q, 1.0)
            p.ruido(ini + b * q + q / 2, 0.2, 0.18, 0.07, 0.9)                     # platillo abierto
            if b in (1, 3):
                p.ruido(ini + b * q, 0.2, 0.45, 0.05, 0.5, golpes=2)              # caja
            for s in (1, 2, 3):
                p.nota(ini + b * q + s * q / 4, q / 4 * 0.8, ac[0], 0.19, 0.003, 0.08, (1.0, 0.6, 0.3, 0.15))
        sec = [ac[1] + 12, ac[2] + 12, ac[1] + 24, ac[3] + 12, ac[4] + 12, ac[3] + 12, ac[2] + 24, ac[4] + 12]
        for s in range(16):
            p.nota(ini + s * q / 4, 0.25, sec[s % 8], 0.12, 0.002, 0.07, PLUCK)
        for nt in ac[2:5]:
            p.nota(ini, 4 * q, nt + 12, 0.025, 0.5, 0, PAD, 0.002)
        if c >= 8:
            for s in range(0, 16, 4):
                p.ruido(ini + s * q / 4 + q / 4, 0.04, 0.06, 0.01, 0.98)          # más brillo en la segunda vuelta
    return p, 0.55


ESTILOS = {"pop": ("A", pop), "tropical": ("B", tropical), "electro": ("C", electro)}


def generar(nombre):
    letra, fn = ESTILOS[nombre]
    p, bombeo = fn()
    datos = p.mezclar(bombeo)
    carpeta = MARCA / "opciones"
    carpeta.mkdir(parents=True, exist_ok=True)
    crudo = carpeta / f"{nombre}.wav"
    with wave.open(str(crudo), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(x * 32767)) for x in datos))
    destino = carpeta / f"musica-{letra}-{nombre}.m4a"
    total = p.dur
    # Se procesa el bucle dos veces seguidas y se guarda la segunda: así el eco del final suena al principio.
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-stream_loop", "1", "-i", str(crudo), "-t", f"{total * 2:.3f}",
                    "-af", "highpass=f=30,aecho=0.8:0.6:150|270:0.18|0.1,"
                           "pan=stereo|c0=c0|c1=c0,aecho=0.7:0.5:19:0.25,loudnorm=I=-16:TP=-1.5,"
                           f"atrim=start={total:.3f}:end={total * 2:.3f},asetpts=PTS-STARTPTS",
                    "-ar", "44100", "-c:a", "aac", "-b:a", "192k", str(destino)], check=True)
    crudo.unlink()
    print(f"  ✓ {destino.name}  ({total:.1f} s en bucle)")
    return destino


if __name__ == "__main__":
    nombres = [a for a in sys.argv[1:] if not a.startswith("--")] or list(ESTILOS)
    for nombre in nombres:
        hecho = generar(nombre)
        if "--elegir" in sys.argv:
            shutil.copy(hecho, MARCA / "musica-fondo.m4a")
            print("  → ahora es la música de fondo de videos y web")
