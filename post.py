"""Acabado de una toma sintética para que no suene a silencio digital.

    python post.py entrada.wav salida.wav [--sala ref.wav] [--nivel -58] [--aire] [--brillo 3]

Recorta el silencio del inicio y la cola, pone ruido de sala real debajo de toda la toma
(sacado del tramo más callado de una grabación de referencia), opcionalmente mete una
inhalación en la pausa interna más larga y sube los agudos que el códec apaga.
"""
import argparse

import numpy as np
from scipy import signal
from scipy.io import wavfile


def leer(ruta):
    sr, x = wavfile.read(ruta)
    if x.dtype.kind == "i":
        x = x / np.iinfo(x.dtype).max
    if x.ndim > 1:
        x = x.mean(axis=1)
    return sr, x.astype(np.float64)


def energia(x, sr, ms=20):
    n = int(sr * ms / 1000)
    cuadros = x[: len(x) // n * n].reshape(-1, n)
    return np.sqrt((cuadros**2).mean(axis=1) + 1e-12), n


def recortar(x, sr, antes=0.06, despues=0.40):
    """Deja solo un respiro corto antes de la primera sílaba y después de la última."""
    rms, n = energia(x, sr)
    voz = np.where(rms > rms.max() * 10 ** (-38 / 20))[0]
    ini = max(0, voz[0] * n - int(antes * sr))
    fin = min(len(x), (voz[-1] + 1) * n + int(despues * sr))
    return x[ini:fin]


def ruido_de_sala(ref, sr_ref, sr, largo, nivel_db):
    """Repite el tramo más callado de la referencia, con fundidos, hasta cubrir la toma."""
    if sr_ref != sr:
        ref = signal.resample_poly(ref, sr, sr_ref)
    rms, n = energia(ref, sr, 20)
    ventana = 20  # 400 ms
    medias = np.convolve(rms, np.ones(ventana) / ventana, mode="valid")
    i = int(medias.argmin())
    trozo = ref[i * n : (i + ventana) * n]
    trozo = trozo - trozo.mean()
    f = len(trozo) // 4
    rampa = np.linspace(0, 1, f)
    salida = np.zeros(largo + len(trozo))
    paso = len(trozo) - f
    p = 0
    rng = np.random.default_rng(3)
    while p < largo:
        t = trozo[::-1].copy() if rng.random() < 0.5 else trozo.copy()
        t[:f] *= rampa
        t[-f:] *= rampa[::-1]
        salida[p : p + len(t)] += t
        p += paso
    salida = salida[:largo]
    return salida * (10 ** (nivel_db / 20) / (np.sqrt((salida**2).mean()) + 1e-12))


def inhalacion(sr, dur=0.32, nivel_db=-34):
    """Toma de aire corta: ruido filtrado que crece y se corta, como antes de hablar."""
    n = int(sr * dur)
    r = np.random.default_rng(11).standard_normal(n)
    b, a = signal.butter(2, [900, 5200], btype="band", fs=sr)
    r = signal.lfilter(b, a, r)
    t = np.linspace(0, 1, n)
    env = np.sin(np.pi * t**0.7) ** 1.5 * (0.6 + 0.4 * t)
    r = r * env
    return r * (10 ** (nivel_db / 20) / (np.abs(r).max() + 1e-12))


def aire_real(ref, sr, largo=0.42):
    """Saca de la referencia la toma de aire más marcada de entre dos frases, con su sala."""
    ini, fin = pausa_mas_larga(ref, sr, umbral_db=-26)
    n = int(largo * sr)
    if fin - ini <= n:
        return ref[ini:fin].copy()
    # Dentro de la pausa, la ventana con más energía es donde está la inhalación.
    e = np.convolve(ref[ini:fin] ** 2, np.ones(n), mode="valid")
    i = ini + int(e.argmax())
    return ref[i : i + n].copy()


def pausa_mas_larga(x, sr, umbral_db=-40):
    rms, n = energia(x, sr, 10)
    callado = rms < rms.max() * 10 ** (umbral_db / 20)
    mejor, ini = (0, 0), None
    for i, c in enumerate(callado[5:-5], start=5):
        if c and ini is None:
            ini = i
        elif not c and ini is not None:
            if i - ini > mejor[1] - mejor[0]:
                mejor = (ini, i)
            ini = None
    return mejor[0] * n, mejor[1] * n


def brillo(x, sr, db):
    """Estante de agudos suave desde 3.5 kHz."""
    b, a = signal.butter(1, 3500, btype="high", fs=sr)
    return x + (10 ** (db / 20) - 1) * signal.lfilter(b, a, x)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("entrada")
    p.add_argument("salida")
    p.add_argument("--sala")
    p.add_argument("--nivel", type=float, default=-58)
    p.add_argument("--aire", action="store_true", help="inhalación sintética (suena falsa; quedó para comparar)")
    p.add_argument("--aire-de", help="grabación de la que se saca una toma de aire real para la pausa más larga")
    p.add_argument("--aire-db", type=float, default=0, help="ganancia de esa toma de aire")
    p.add_argument("--brillo", type=float, default=0)
    a = p.parse_args()

    sr, x = leer(a.entrada)
    x = recortar(x, sr)
    if a.brillo:
        x = brillo(x, sr, a.brillo)
    if a.aire:
        ini, fin = pausa_mas_larga(x, sr)
        aire = inhalacion(sr)
        if fin - ini >= int(0.12 * sr):
            # La inhalación termina justo antes de la palabra siguiente; si la pausa es corta, se abre.
            falta = len(aire) + int(0.05 * sr) - (fin - ini)
            if falta > 0:
                x = np.concatenate([x[:fin], np.zeros(falta), x[fin:]])
                fin += falta
            pos = fin - len(aire) - int(0.03 * sr)
            x[pos : pos + len(aire)] += aire
    if a.aire_de:
        sr_ref, ref = leer(a.aire_de)
        if sr_ref != sr:
            ref = signal.resample_poly(ref, sr, sr_ref)
        # Se iguala el volumen de la referencia al de la toma antes de sacar el aire.
        ref = ref * (np.percentile(np.abs(x), 99) / (np.percentile(np.abs(ref), 99) + 1e-12))
        aire = aire_real(ref, sr) * 10 ** (a.aire_db / 20)
        f = int(0.05 * sr)
        aire[:f] *= np.linspace(0, 1, f)
        aire[-f:] *= np.linspace(1, 0, f)
        ini, fin = pausa_mas_larga(x, sr)
        if fin - ini >= int(0.12 * sr):
            falta = len(aire) + int(0.04 * sr) - (fin - ini)
            if falta > 0:
                x = np.concatenate([x[:fin], np.zeros(falta), x[fin:]])
                fin += falta
            pos = fin - len(aire) - int(0.02 * sr)
            x[pos : pos + len(aire)] += aire
    if a.sala:
        sr_ref, ref = leer(a.sala)
        x = x + ruido_de_sala(ref, sr_ref, sr, len(x), a.nivel)
    f = int(0.03 * sr)
    x[:f] *= np.linspace(0, 1, f)
    x[-f:] *= np.linspace(1, 0, f)
    pico = np.abs(x).max()
    if pico > 0.97:
        x *= 0.97 / pico
    wavfile.write(a.salida, sr, (x * 32767).astype(np.int16))
    print(f"{a.salida}: {len(x) / sr:.2f} s")


if __name__ == "__main__":
    main()
