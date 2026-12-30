"""Acorta los silencios internos de una toma para que suene de corrido.

    python fluido.py entrada.wav salida.wav [--max 0.16] [--umbral -38]

Todo silencio más largo que --max segundos se recorta a esa duración, quitando el centro
y uniendo los bordes con un fundido cruzado corto. Imprime cada pausa que encontró.
"""
import argparse
import wave

import numpy as np


def leer(ruta):
    with wave.open(ruta) as w:
        sr, canales = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return (x.reshape(-1, canales).mean(axis=1) if canales > 1 else x), sr


def main():
    p = argparse.ArgumentParser()
    p.add_argument("entrada")
    p.add_argument("salida")
    p.add_argument("--max", type=float, default=0.16, help="duración máxima de una pausa, en segundos")
    p.add_argument("--umbral", type=float, default=-38, help="dB por debajo del pico que cuentan como silencio")
    a = p.parse_args()

    x, sr = leer(a.entrada)
    paso = int(sr * 0.01)
    n = len(x) // paso
    energia = np.sqrt((x[: n * paso].reshape(n, paso) ** 2).mean(axis=1) + 1e-12)
    callado = 20 * np.log10(energia / (np.abs(x).max() + 1e-9)) < a.umbral

    # Tramos callados, sin contar el arranque ni la cola de la toma.
    tramos, inicio = [], None
    for i, c in enumerate(callado):
        if c and inicio is None:
            inicio = i
        elif not c and inicio is not None:
            if inicio > 0:
                tramos.append((inicio, i))
            inicio = None

    cruce = int(sr * 0.012)
    trozos, cursor = [], 0
    for ini, fin in tramos:
        dur = (fin - ini) * 0.01
        print(f"  pausa de {dur:.2f} s en {ini * 0.01:.2f} s" + (" -> recortada" if dur > a.max else ""))
        if dur <= a.max:
            continue
        sobra = int((dur - a.max) * sr)
        centro = (ini + fin) * paso // 2
        trozos.append(x[cursor : centro - sobra // 2])
        cursor = centro + sobra - sobra // 2
    trozos.append(x[cursor:])

    y = trozos[0]
    for t in trozos[1:]:
        rampa = np.linspace(0, 1, cruce, dtype=np.float32)
        y = np.concatenate([y[:-cruce], y[-cruce:] * (1 - rampa) + t[:cruce] * rampa, t[cruce:]])
    with wave.open(a.salida, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    print(f"  {len(x) / sr:.2f} s -> {len(y) / sr:.2f} s")


if __name__ == "__main__":
    main()
