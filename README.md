# local-voice

Convierte texto en voz que suena a persona, clonando una grabación corta de referencia.
Corre en tu propia PC con gráfica, sin servicios de pago: el motor es
[audio.cpp](https://github.com/0xShug0/audio.cpp) y el modelo por defecto es Higgs Audio v3.

```
python voz.py "Mira, antes de vaciar la losa revisa tres cosas. [pausa] Que el acero esté amarrado." --voz mivoz
```

Deja el audio en `salidas/<nombre>/`, en wav y en mp3.

## Qué necesitas

- **Una máquina con gráfica** para el motor; cada modelo pesa entre 5 y 6 GB. El instalador
  detecta el sistema y baja el motor que le corresponde (tabla más abajo).
- **Python 3.11 o más nuevo** en la máquina donde corres `voz.py`.
- **ffmpeg** en el PATH, para el mp3 y el cambio de velocidad. Sin él solo sale el wav.
- **Una grabación de referencia**: un wav de 10 a 30 segundos de la voz a clonar y su texto exacto.

El motor puede estar en la misma máquina donde corres `voz.py` o en otra a la que llegas por SSH
(por ejemplo, escribes en la laptop y genera la PC de escritorio).

| Sistema | Motor que baja el instalador | Estado |
|---|---|---|
| Windows, cualquier gráfica (AMD, NVIDIA, Intel) | Vulkan | Probado de punta a punta en una AMD RX 9070 XT de 16 GB |
| Mac con chip Apple | Metal | El instalador está probado; generar audio, no |
| Linux x64, cualquier gráfica | Vulkan | El instalador está probado; generar audio, no |
| Mac con Intel | Solo procesador | Sin gráfica: funciona, pero lento |

La PC remota del modo SSH tiene que ser Windows; la máquina desde la que escribes puede ser cualquiera.
Con NVIDIA también existe un motor CUDA: se baja a mano de
[audio.cpp](https://github.com/0xShug0/audio.cpp/releases), se deja en la carpeta `motor/` y se pone
`backend = "cuda"` en la configuración.

## Instalación

```
pip install -r requirements.txt
copy config.example.toml config.toml      (en Mac y Linux: cp)
```

Edita `config.toml`:

1. En `[motor]`, pon en `carpeta` dónde quieres el motor y los modelos (unos 11 GB).
   Si el motor va en otra PC, pon en `host` el nombre con el que entras por SSH sin clave.
2. Copia tu grabación a `refs/` y declárala en `[voces.<nombre>]` con su texto palabra por palabra.

Y baja el motor y los modelos, una sola vez:

```
python voz.py --instalar
```

Baja el motor de tu sistema y los modelos que tengan `url` en `config.toml`. Si la descarga se
corta, vuelve a lanzar la misma orden: retoma donde quedó y no repite lo que ya está.

## Uso

```
python voz.py "texto" --voz mivoz
python voz.py --archivo guion.txt --voz mivoz --tomas 3 --salida D:/audios --nombre reel-003
python voz.py "texto" --ref otra.wav --ref-texto "lo que dice otra.wav"
```

| Opción | Qué hace |
|---|---|
| `--archivo` | Lee el texto de un archivo UTF-8 |
| `--voz` | Voz de `config.toml` |
| `--ref`, `--ref-texto` | Clona una grabación suelta, sin declararla en la configuración |
| `--modelo` | Modelo de `config.toml` (`higgs`, `fish`) |
| `--tomas` | Cuántas versiones del mismo texto quieres |
| `--semilla` | Semilla de la primera toma; cada semilla da otra entonación |
| `--temperatura`, `--top-p` | Variación del modelo: más alta suena más suelta y es menos estable |
| `--salida`, `--nombre` | Carpeta de destino y subcarpeta de esta generación |
| `--velocidad` | `1.1` acelera un 10 % sin cambiar el tono |
| `--sin-acabado` | Deja la toma tal como sale del modelo |
| `--sin-mp3` | No crea la copia en mp3 |
| `--config` | Usa otro archivo de configuración |

Lo que no pongas en la orden sale de `config.toml`.

## Cómo escribir el texto

El modelo lee tal cual lo que escribes, errores incluidos.

- Empieza hablado: «Mira,», «Oye,». Frases cortas; las comas marcan el ritmo.
- Números en letras: «ciento cincuenta», no «150».
- `[pausa]` entre ideas. Ahí el acabado pone una toma de aire real de la misma voz.
- Sin puntos suspensivos: desestabilizan al modelo. El script los cambia por coma.

## Qué hace por dentro

1. Prepara el texto: cambia `[pausa]` por la etiqueta del modelo y le pone delante su prefijo de estilo.
2. Genera las tomas con el motor. Las que salen rotas (duración absurda para el texto) se descartan
   y se prueba otra semilla.
3. Acabado (`post.py`): recorta el inicio y la cola, pone debajo el ruido de sala real de la
   grabación de referencia y mete una toma de aire real del mismo hablante en la pausa más larga.

`fluido.py` es una herramienta aparte para acortar los silencios internos de un wav.

## Para agentes

Si un agente (Claude Code, Copilot, Antigravity u otro) va a generar audio o a cambiar el código,
su guía es `AGENTS.md`: cómo llamar al generador, cómo escribir el texto, qué hacer cuando falla
y qué no debe hacer. `CLAUDE.md` apunta a esa misma guía.

## La voz de referencia manda

De la grabación salen el timbre, el acento y el ritmo. Si es alguien leyendo despacio, el
resultado sale despacio y leído; si es alguien hablando suelto, sale suelto. Usa solo voces
propias o con permiso de la persona.

## Agregar otro modelo

Cualquier modelo de clonación que soporte audio.cpp: añade un bloque `[modelos.<nombre>]` en
`config.toml` con su `familia` (la que pide `audiocpp_cli --family`), su `archivo`, la `url` de
su `.gguf` para que el instalador lo baje y, si las tiene, su etiqueta de `pausa`,
un `prefijo` de estilo y `temperature`, `top_p`, `top_k`.

En Higgs v3 las opciones `--guidance-scale`, `--speaking-rate` y `--language` del motor no
cambian el audio; por eso la velocidad se ajusta después de generar.

## Licencias

El código de este repositorio es MIT (ver `LICENSE`). Los modelos se bajan aparte y cada uno tiene su licencia:

- **Higgs Audio v3** (Boson AI): uso no comercial; admite contenido de creador con crédito a Boson AI.
- **Fish Audio S2 Pro**: licencia de investigación; el uso comercial requiere licencia aparte.

Léelas antes de publicar audio generado.
