"""Generador de voz: texto -> audio que suena a persona, clonando una grabación de referencia.

    python voz.py "Oye, ¿cuánto cemento lleva una zapata?" --voz el
    python voz.py --archivo guion.txt --voz ella --modelo fish --salida D:/audios --nombre reel-003
    python voz.py --instalar          (una sola vez: baja el motor y los modelos)

Todo lo que no es el texto sale de config.toml (copia de config.example.toml): dónde está el
motor, qué modelos y voces hay, y los valores por defecto. Cada opción de la orden pisa al archivo.

El motor (audio.cpp) corre en esta misma máquina: Windows, Mac o Linux; el instalador detecta
cuál. Opcionalmente puede estar en otra PC a la que se llega por SSH (`host` en la configuración). Las tomas rotas (muy largas o muy cortas
para el texto) se descartan y se prueba otra semilla. Las buenas reciben el acabado de post.py.

Cómo escribir el texto para que suene a persona y no a locutor:
  - Arranque hablado: «Oye,», «Mira,». Frases cortas; las comas marcan el ritmo.
  - Números en letras («cuatrocientos veinte»). El modelo lee tal cual lo escrito.
  - [pausa] entre ideas: ahí el acabado pone una toma de aire real de la misma voz.
  - Sin puntos suspensivos: desestabilizan al modelo (tomas larguísimas o error); se cambian por coma.
"""
import argparse
import json
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
import urllib.request
import wave
import zipfile
from pathlib import Path

AQUI = Path(__file__).parent
SEMILLAS = [7, 21, 33, 48, 5, 64, 90, 12]
# Velocidad de habla con la que se estima cuánto debería durar un texto, en palabras por segundo.
PALABRAS_POR_SEGUNDO = 2.9
SSH = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=8"]
# Paquete del motor audio.cpp y forma de usar la gráfica, según sistema y procesador.
MOTOR_VERSION = "v0.9.9"
MOTOR_URL = "https://github.com/0xShug0/audio.cpp/releases/download/{v}/audio-{v}-bin-{paquete}"
MOTORES = {
    ("Windows", "x64"): ("windows-x64-vulkan.zip", "vulkan"),
    ("Linux", "x64"): ("ubuntu-x64-vulkan.tar.gz", "vulkan"),
    ("Darwin", "arm64"): ("macos-arm64-metal.tar.gz", "metal"),
    ("Darwin", "x64"): ("macos-x64-cpu.tar.gz", "cpu"),
}


def este_sistema():
    """(sistema, procesador) de esta máquina, con el procesador en los nombres que usa el motor."""
    maquina = platform.machine().lower()
    return platform.system(), {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(maquina, maquina)


def backend_de(motor):
    """Cómo usa el motor la gráfica. En «auto» lo decide el sistema donde corre el motor."""
    pedido = motor.get("backend", "auto")
    if pedido != "auto":
        return pedido
    if motor.get("host"):
        return "vulkan"  # por SSH el motor corre en Windows, donde Vulkan sirve con cualquier gráfica
    return MOTORES.get(este_sistema(), ("", "cpu"))[1]


def cli_de(motor):
    """Ruta del ejecutable del motor, relativa a su carpeta. Si no está declarada, se busca."""
    if motor.get("cli"):
        return motor["cli"]
    if motor.get("host"):
        return "motor/audiocpp_cli.exe"
    carpeta = Path(motor["carpeta"])
    for nombre in ("audiocpp_cli.exe", "audiocpp_cli"):
        hallados = sorted((carpeta / "motor").rglob(nombre))
        if hallados:
            return str(hallados[0].relative_to(carpeta))
    sys.exit(f"No encuentro el motor en {carpeta / 'motor'}. Corre: python voz.py --instalar")


def win(ruta):
    return str(ruta).replace("/", "\\")


def ssh(host, orden, espera=60):
    r = subprocess.run(["ssh", *SSH, host, orden], capture_output=True, timeout=espera)
    return r.stdout.decode("utf-8", "replace")


def subir(host, origen, destino):
    subprocess.run(["scp", "-q", *SSH, str(origen), f"{host}:{destino}"], check=True)


def segundos(ruta):
    with wave.open(str(ruta)) as w:
        return w.getnframes() / w.getframerate()


def preparar(texto, modelo):
    """Deja el texto como lo espera el modelo: su etiqueta de pausa y su prefijo de estilo."""
    texto = texto.replace("...", ",").replace("…", ",")
    for marca in ("[pausa]", "[aire]"):
        texto = texto.replace(marca, f" {modelo.get('pausa', '')} ")
    return modelo.get("prefijo", "") + " ".join(texto.split())


def sin_etiquetas(texto):
    return re.sub(r"<\|[^|]*\|>|\[[^\]]*\]", " ", texto)


def duracion_esperada(texto, modelo):
    pausas = texto.count(modelo["pausa"]) if modelo.get("pausa") else 0
    return len(sin_etiquetas(texto).split()) / PALABRAS_POR_SEGUNDO + 0.5 * pausas


def argumentos(motor, modelo, toma, ref, ref_texto, salida):
    """Línea de órdenes del motor para una toma. Las rutas van tal cual las verá el motor."""
    a = ["--task", "clon", "--family", modelo["familia"], "--model", modelo["archivo"],
         "--backend", backend_de(motor), "--metrics",
         "--text", toma["texto"], "--out", salida,
         "--voice-ref", ref, "--reference-text", ref_texto, "--seed", str(toma["seed"])]
    for clave in ("temperature", "top_p", "top_k"):
        if toma.get(clave) is not None:
            a += [f"--{clave.replace('_', '-')}", str(toma[clave])]
    return a + list(modelo.get("extra", []))


def generar_aqui(motor, modelo, tomas, voz, crudo):
    """El motor está en esta máquina: se llama directo, una toma tras otra."""
    carpeta = Path(motor["carpeta"])
    for t in tomas:
        args = argumentos(motor, modelo, t, str(Path(voz["audio"]).resolve()), voz["texto"],
                          str((crudo / f"{t['id']}.wav").resolve()))
        r = subprocess.run([str(carpeta / cli_de(motor)), *args], cwd=carpeta, capture_output=True)
        if r.returncode:
            salida = (r.stderr + r.stdout).decode("utf-8", "replace").strip()
            # Que una toma se desborde es cosa de la semilla y se arregla probando otra.
            # Cualquier otro fallo es del motor o de la configuración y se repetiría igual.
            if "max_tokens" not in salida:
                sys.exit("El motor falló:\n    " + "\n    ".join(salida.splitlines()[-3:]))


def generar_por_ssh(motor, modelo, tomas, voz, crudo):
    """El motor está en otra PC: se sube la tanda, corre separada de la conexión y se traen los wav."""
    host, carpeta = motor["host"], motor["carpeta"]
    ronda = f"g{int(time.time())}"
    ref = Path(voz["audio"])
    subir(host, ref, f"{carpeta}/refs/")
    manifiesto = crudo / f"{ronda}.json"
    manifiesto.write_text(json.dumps({
        "cli": win(cli_de(motor)),
        "tomas": [{"id": t["id"], "args": argumentos(motor, modelo, t, win(f"refs/{ref.name}"), voz["texto"],
                                                     win(f"salidas/{ronda}/{t['id']}.wav"))} for t in tomas],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    subir(host, manifiesto, f"{carpeta}/rondas/")
    manifiesto.unlink()
    # Se lanza separado de SSH: si la conexión se corta, la tanda sigue.
    ssh(host, rf"powershell -NoProfile -ExecutionPolicy Bypass -File {win(carpeta)}\fondo.ps1 ronda {ronda}")
    registro = ""
    for _ in range(120):
        time.sleep(5)
        registro = ssh(host, rf'powershell -NoProfile -Command "Get-Content {win(carpeta)}\logs\ronda-{ronda}.log -Encoding UTF8"')
        if "\nFIN" in registro or registro.startswith("FIN"):
            break
    else:
        sys.exit(f"La tanda {ronda} no terminó a tiempo. Registro:\n{registro[-800:]}")
    # Igual que con el motor en esta máquina: un fallo que no sea de la semilla se repetiría, así que se para.
    if "audiocpp_cli failed" in registro and "max_tokens" not in registro:
        fallo = [linea.strip() for linea in registro.splitlines() if "audiocpp_cli failed" in linea]
        sys.exit(f"El motor falló en {host}:\n    {fallo[0]}")
    subprocess.run(["scp", "-q", *SSH, f"{host}:{carpeta}/salidas/{ronda}/*.wav", str(crudo)])


def bajar(url, destino):
    """Descarga un archivo grande mostrando el avance. Si ya hay una parte, sigue desde ahí."""
    parcial = destino.with_name(destino.name + ".parcial")
    hecho = parcial.stat().st_size if parcial.exists() else 0
    pedido = urllib.request.Request(url, headers={"Range": f"bytes={hecho}-"} if hecho else {})
    with urllib.request.urlopen(pedido) as r:
        if hecho and r.status != 206:
            hecho = 0  # el servidor no acepta continuar: se empieza de nuevo
        total = hecho + int(r.headers.get("Content-Length", 0))
        with open(parcial, "ab" if hecho else "wb") as f:
            aviso = time.time()
            while trozo := r.read(1 << 20):
                f.write(trozo)
                hecho += len(trozo)
                if time.time() - aviso > 10:
                    aviso = time.time()
                    print(f"    {hecho >> 20} de {total >> 20} MB")
    parcial.replace(destino)


def instalar_aqui(motor, modelos):
    """Baja a esta máquina el motor que corresponde a su sistema y los modelos de la configuración."""
    carpeta = Path(motor["carpeta"])
    for sub in ("motor", "modelos"):
        (carpeta / sub).mkdir(parents=True, exist_ok=True)
    sistema = este_sistema()
    if sistema not in MOTORES:
        sys.exit(f"No hay motor empaquetado para {sistema[0]} {sistema[1]}. Compila audio.cpp, "
                 f"déjalo en {carpeta / 'motor'} y declara `cli` y `backend` en la configuración.")
    paquete, backend = MOTORES[sistema]
    if any((carpeta / "motor").rglob("audiocpp_cli*")):
        print(f"  motor: ya está en {carpeta / 'motor'}")
    else:
        archivo = carpeta / paquete
        print(f"  motor para {sistema[0]} {sistema[1]} ({backend}): {paquete}")
        bajar(MOTOR_URL.format(v=MOTOR_VERSION, paquete=paquete), archivo)
        if paquete.endswith(".zip"):
            with zipfile.ZipFile(archivo) as z:
                z.extractall(carpeta / "motor")
        else:
            with tarfile.open(archivo) as t:
                t.extractall(carpeta / "motor", filter="data")
        archivo.unlink()
    for nombre, m in modelos.items():
        destino = carpeta / m["archivo"]
        if destino.exists():
            print(f"  modelo {nombre}: ya está")
        elif not m.get("url"):
            print(f"  modelo {nombre}: sin `url` en la configuración; ponlo a mano en {destino}")
        else:
            print(f"  modelo {nombre}: bajando {destino.name}")
            destino.parent.mkdir(parents=True, exist_ok=True)
            bajar(m["url"], destino)
    print(f"Listo. Motor: {carpeta / cli_de(motor)}, usando la gráfica por {backend_de(motor)}.")


def instalar_por_ssh(motor):
    """Deja el motor y los modelos en la otra PC (Windows). Se puede relanzar: retoma las descargas."""
    host, carpeta = motor["host"], motor["carpeta"]
    ssh(host, rf'powershell -NoProfile -Command "New-Item -ItemType Directory -Force {win(carpeta)} | Out-Null"')
    for g in sorted((AQUI / "remoto").glob("*.ps1")):
        subir(host, g, f"{carpeta}/")
    ssh(host, rf"powershell -NoProfile -ExecutionPolicy Bypass -File {win(carpeta)}\fondo.ps1 instalar")
    print(f"Bajando motor y modelos en {host}:{carpeta} (unos 11 GB). Si se corta, relanza esta orden.")
    visto = 0
    while True:
        time.sleep(20)
        lineas = ssh(host, rf'powershell -NoProfile -Command "Get-Content {win(carpeta)}\logs\instalar-.log -Encoding UTF8"').splitlines()
        for linea in lineas[visto:]:
            print(" ", linea)
        visto = len(lineas)
        if lineas and lineas[-1].strip() == "FIN":
            return


def acabado(cruda, final, voz, cfg):
    orden = [sys.executable, str(AQUI / "post.py"), str(cruda), str(final)]
    if cfg.get("sala", True):
        orden += ["--sala", voz["audio"], "--nivel", str(cfg.get("nivel_sala_db", -58))]
    if cfg.get("aire", True):
        orden += ["--aire-de", voz["audio"]]
    subprocess.run(orden, check=True, stdout=subprocess.DEVNULL)


def main():
    # Los mensajes llevan acentos; sin esto salen rotos cuando otro programa lee la salida en Windows.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("texto", nargs="?")
    p.add_argument("--archivo", help="texto en un archivo UTF-8, en vez de pasarlo en la orden")
    p.add_argument("--config", default=str(AQUI / "config.toml"), help="archivo de configuración")
    p.add_argument("--voz", help="nombre de una voz de la configuración")
    p.add_argument("--ref", help="grabación a clonar (wav), en vez de una voz de la configuración")
    p.add_argument("--ref-texto", help="lo que dice exactamente esa grabación")
    p.add_argument("--modelo", help="nombre de un modelo de la configuración")
    p.add_argument("--tomas", type=int, help="cuántas tomas buenas quieres")
    p.add_argument("--semilla", type=int, help="semilla de la primera toma; cada semilla da otra entonación")
    p.add_argument("--temperatura", type=float, help="variación del modelo: más alta, más suelta y menos estable")
    p.add_argument("--top-p", type=float)
    p.add_argument("--salida", help="carpeta donde dejar los audios")
    p.add_argument("--nombre", help="subcarpeta de esta generación; por defecto, las primeras palabras del texto")
    p.add_argument("--velocidad", type=float, help="1.1 = 10 %% más rápido, sin cambiar el tono (necesita ffmpeg)")
    p.add_argument("--sin-acabado", action="store_true", help="deja la toma tal como sale del modelo")
    p.add_argument("--sin-mp3", action="store_true", help="no crear la copia en mp3")
    p.add_argument("--instalar", action="store_true", help="baja el motor y los modelos, y termina")
    a = p.parse_args()

    ruta_cfg = Path(a.config)
    if not ruta_cfg.exists():
        sys.exit(f"No existe {ruta_cfg}. Copia config.example.toml a config.toml y ajústalo.")
    cfg = tomllib.loads(ruta_cfg.read_text(encoding="utf-8"))
    motor, gen = cfg["motor"], cfg.get("generar", {})
    if not motor.get("host"):
        # Con el motor en esta máquina, una carpeta relativa cuelga de la carpeta de usuario.
        carpeta = Path(motor["carpeta"]).expanduser()
        motor["carpeta"] = str(carpeta if carpeta.is_absolute() else Path.home() / carpeta)
    if a.instalar:
        return instalar_por_ssh(motor) if motor.get("host") else instalar_aqui(motor, cfg.get("modelos", {}))

    texto = Path(a.archivo).read_text(encoding="utf-8") if a.archivo else a.texto
    if not texto:
        p.error("falta el texto")

    nombre_modelo = a.modelo or gen.get("modelo")
    if nombre_modelo not in cfg.get("modelos", {}):
        p.error(f"modelo «{nombre_modelo}» no está en la configuración; hay: {', '.join(cfg.get('modelos', {}))}")
    modelo = cfg["modelos"][nombre_modelo]

    if a.ref:
        if not a.ref_texto:
            p.error("--ref necesita --ref-texto con lo que dice la grabación")
        nombre_voz, voz = Path(a.ref).stem, {"audio": str(Path(a.ref).resolve()), "texto": a.ref_texto}
    else:
        nombre_voz = a.voz or gen.get("voz")
        if nombre_voz not in cfg.get("voces", {}):
            p.error(f"voz «{nombre_voz}» no está en la configuración; hay: {', '.join(cfg.get('voces', {}))}")
        voz = dict(cfg["voces"][nombre_voz])
        # Las rutas de las voces son relativas al archivo de configuración.
        voz["audio"] = str((ruta_cfg.parent / voz["audio"]).resolve())
    if not Path(voz["audio"]).exists():
        sys.exit(f"No existe la grabación de referencia {voz['audio']}")

    if not motor.get("host") and not (Path(motor["carpeta"]) / modelo["archivo"]).exists():
        sys.exit(f"Falta el modelo {Path(motor['carpeta']) / modelo['archivo']}. Corre: python voz.py --instalar")

    texto = preparar(texto, modelo)
    esperada = duracion_esperada(texto, modelo)
    cuantas = a.tomas or gen.get("tomas", 2)
    semillas = ([a.semilla] if a.semilla is not None else []) + [s for s in SEMILLAS if s != a.semilla]
    ajustes = {"temperature": a.temperatura if a.temperatura is not None else modelo.get("temperature"),
               "top_p": a.top_p if a.top_p is not None else modelo.get("top_p"),
               "top_k": modelo.get("top_k")}
    velocidad = a.velocidad or gen.get("velocidad", 1.0)
    con_mp3 = not a.sin_mp3 and cfg.get("salida", {}).get("mp3", True)
    ffmpeg = shutil.which("ffmpeg")
    if (con_mp3 or velocidad != 1.0) and not ffmpeg:
        print("  aviso: no encuentro ffmpeg; no habrá mp3 ni cambio de velocidad")

    nombre = a.nombre or "-".join(re.findall(r"[a-záéíóúñ0-9]+", sin_etiquetas(texto).lower())[:5])
    salida = Path(a.salida or (ruta_cfg.parent / cfg.get("salida", {}).get("carpeta", "salidas"))) / nombre
    crudo = salida / "crudo"
    crudo.mkdir(parents=True, exist_ok=True)
    generar = generar_por_ssh if motor.get("host") else generar_aqui

    buenas, usadas = [], 0
    while len(buenas) < cuantas and usadas < len(semillas):
        lote = semillas[usadas : usadas + cuantas - len(buenas)]
        usadas += len(lote)
        tomas = [{"id": f"{nombre_modelo}-{nombre_voz}-s{s}", "seed": s, "texto": texto, **ajustes} for s in lote]
        generar(motor, modelo, tomas, voz, crudo)
        for t in tomas:
            cruda = crudo / f"{t['id']}.wav"
            if not cruda.exists():
                print(f"  {t['id']}: el modelo no la terminó, pruebo otra semilla")
                continue
            dur = segundos(cruda)
            if not 0.55 * esperada <= dur <= 1.7 * esperada:
                print(f"  {t['id']}: {dur:.1f} s para un texto de ~{esperada:.1f} s, descartada")
                continue
            final = salida / f"{t['id']}.wav"
            if a.sin_acabado:
                shutil.copy(cruda, final)
            else:
                acabado(cruda, final, voz, cfg.get("acabado", {}))
            if velocidad != 1.0 and ffmpeg:
                lenta = final.with_suffix(".lenta.wav")
                final.replace(lenta)
                subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(lenta),
                                "-filter:a", f"atempo={velocidad}", str(final)], check=True)
                lenta.unlink()
            buenas.append(final)
            print(f"  {final}  ({segundos(final):.1f} s)")
            # Copia en mp3 para compartir: WhatsApp no reproduce wav.
            if con_mp3 and ffmpeg:
                subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(final), "-ac", "1",
                                "-ar", "44100", "-b:a", "128k", str(final.with_suffix(".mp3"))])
                print(f"  {final.with_suffix('.mp3')}")
    if len(buenas) < cuantas:
        sys.exit(f"Solo salieron {len(buenas)} tomas buenas de {cuantas}.")


if __name__ == "__main__":
    main()
