# local-voice: guía para agentes

Esta guía es para un agente (Claude Code, Copilot, Antigravity u otro) que tiene que **generar
audio de voz** con este repositorio, o **cambiar su código**. Para instalarlo desde cero, lee
`README.md`.

## Qué es

`voz.py` convierte texto en voz clonando una grabación de referencia. El trabajo pesado lo hace
un modelo (Higgs Audio v3 por defecto) dentro del motor audio.cpp, que corre en esta misma
máquina usando su gráfica. `post.py` le da el acabado a cada toma.

Tú no oyes audio. Puedes generar, medir duraciones y comprobar que el archivo existe, pero
**si suena natural lo decide una persona**. No des por bueno un audio porque se generó sin errores.

## Antes de generar

1. Comprueba que existe `config.toml`. Si no, no lo inventes: pide a la persona que lo cree a
   partir de `config.example.toml` (lleva su PC, sus carpetas y sus voces).
2. Mira qué voces y modelos hay: son los bloques `[voces.*]` y `[modelos.*]` de `config.toml`.
3. Si el motor o el modelo no están instalados, el script lo dice y pide correr
   `python voz.py --instalar`. Baja varios GB: avisa a la persona antes de lanzarlo.
4. Caso poco común: si `[motor]` tiene `host`, el motor está en otra PC y se llega por SSH.
   Tiene que estar encendida; ver `docs/motor-en-otra-pc.md`.

## Generar

```
python voz.py "Mira, antes de vaciar la losa revisa tres cosas. [pausa] Que el acero esté amarrado." --voz <voz> --nombre losa
```

Para textos de más de una frase, escribe el texto en un archivo UTF-8 y usa `--archivo`: evita
problemas de comillas y de acentos en la línea de órdenes.

```
python voz.py --archivo guion.txt --voz <voz> --tomas 3 --nombre reel-003
```

- **Cuánto tarda:** unos 10 segundos por toma corta y unos 20 por una de 30 segundos, más la
  carga del modelo. Da a la orden un límite de varios minutos; no la canceles a los 30 segundos.
- **Qué imprime:** una línea por cada audio bueno, con su ruta y su duración, y otra con la ruta
  del mp3. Las tomas descartadas también se anuncian.
- **Dónde queda:** `salidas/<nombre>/` (o la carpeta de `--salida`). Las tomas sin acabado quedan
  en la subcarpeta `crudo/`.
- **Código de salida:** distinto de cero si no salieron todas las tomas pedidas o si falta algo
  (configuración, grabación de referencia, motor o modelo sin instalar). Lee el mensaje antes de reintentar.

Todas las opciones: `python voz.py --help`. Las más usadas:

| Opción | Para qué |
|---|---|
| `--voz` | Elegir la voz |
| `--tomas N` | Pedir N versiones del mismo texto para que la persona elija |
| `--semilla N` | Repetir una toma exacta, o buscar otra entonación |
| `--nombre` | Nombrar la carpeta de esta generación |
| `--salida` | Dejar los audios en otra carpeta |
| `--modelo` | Cambiar de modelo |
| `--velocidad 1.1` | Acelerar sin cambiar el tono |
| `--temperatura` | Más alta suena más suelta y es menos estable |

Misma voz, mismo texto, misma semilla y mismos ajustes dan el mismo audio.

## Cómo escribir el texto

El modelo lee exactamente lo que escribes. Un error de escritura sale dicho en voz alta.

- **Hablado, no leído.** Empieza con «Mira,» u «Oye,». Frases cortas. Una idea por frase.
- **La puntuación es el ritmo.** Cada coma es una pausa corta; quítalas si quieres que corra más.
  Los signos de pregunta y de exclamación cambian la entonación.
- **Números y siglas en letras:** «ciento cincuenta», «tres metros por cuatro», no «150» ni «3x4».
- **Palabras extranjeras, como suenan:** «blocs», no «blocks».
- **`[pausa]` entre ideas.** Es la única marca propia del script. Ahí el acabado pone una toma de
  aire real del mismo hablante. Una cada dos o tres frases es suficiente.
- **Sin puntos suspensivos.** Desestabilizan al modelo; el script los cambia por coma.
- **Largo:** está probado hasta unas 110 palabras (33 segundos) en una sola toma. Para textos más
  largos, pártelos por párrafos, genera cada parte con la misma voz y entrégalas numeradas.

## Cuando algo sale mal

| Qué ves | Qué significa | Qué hacer |
|---|---|---|
| «descartada», con una duración rara | La toma salió mucho más larga o corta que el texto | Nada: el script prueba otra semilla solo |
| «Solo salieron X tomas buenas de N» | Se agotaron las semillas | Revisa el texto: puntos suspensivos, símbolos, frases larguísimas |
| «El motor falló», con su mensaje | El motor no pudo generar | Lee el mensaje: suele ser memoria de gráfica insuficiente o un modo de gráfica (`backend`) que no sirve en esa máquina |
| «Falta el modelo» o «No encuentro el motor» | No está instalado | `python voz.py --instalar`, con permiso de la persona |
| «La tanda no terminó a tiempo» | Solo con el motor en otra PC: no respondió | Comprueba que esa PC está encendida y entra por SSH |
| «No existe la grabación de referencia» | La voz apunta a un wav que no está | Pide la grabación a la persona; no la sustituyas por otra |
| Aviso de que no encuentra ffmpeg | No habrá mp3 ni cambio de velocidad | El wav sirve igual; avisa a la persona |

## Cómo entregar el resultado

- Da la ruta completa de cada archivo y su duración.
- Manda el **mp3**: los mensajeros como WhatsApp no reproducen wav.
- Si generaste variantes, numéralas y di qué cambia en cada una, una cosa por variante.
- Di lo que no comprobaste. No has oído el audio: no afirmes que suena bien ni que dice todas
  las palabras.

## Límites que no debes cruzar

- **No clones una voz sin permiso de la persona dueña de esa voz.** Usa solo las voces declaradas
  en `config.toml` o las que te entregue quien te da la tarea.
- **No subas** `config.toml`, nada de `refs/` ni nada de `salidas/` a ningún repositorio o servicio.
- **No cambies la receta por defecto** (modelo, prefijo de estilo, temperatura, acabado) porque
  una métrica o un juez automático lo sugiera. Esos valores los eligió una persona de oído;
  propón el cambio y entrega las dos versiones para comparar.
- Los modelos tienen licencias propias (ver `README.md`). No des por hecho que el audio se puede
  usar comercialmente.

## Si vas a cambiar el código

- Nada fijo en el código que dependa de una máquina: nombres de PC, carpetas, voces y modelos van
  en `config.toml`. Si agregas una opción, ponla también en `config.example.toml` y en `README.md`.
- Un solo sitio arma los argumentos del motor: `argumentos()` en `voz.py`. `remoto/ronda.ps1`
  solo los ejecuta.
- Hay dos instaladores y los dos bajan lo mismo: `instalar_aqui()` en `voz.py` (motor en esta
  máquina; detecta Windows, Mac o Linux con la tabla `MOTORES`) y `remoto/instalar.ps1` (motor en
  otra PC con Windows, por SSH). Si cambias la versión del motor o un modelo, cámbialo en los dos.
- Si cambias algo en `remoto/`, hay que volver a copiarlo a la carpeta del motor:
  `python voz.py --instalar` lo hace, y retoma las descargas sin repetirlas.
- Solo está probado generando audio en Windows con Vulkan. En Mac y Linux el instalador está
  probado, la generación no: si la pruebas ahí, dilo en el README con el resultado.
- En Higgs v3 las opciones `--guidance-scale`, `--speaking-rate` y `--language` del motor no
  cambian el audio. No las añadas como ajustes: la velocidad se cambia después de generar.
- Prueba un cambio generando una toma corta con `--semilla 7` antes y después: si no tocaste la
  generación, el archivo de `crudo/` debe salir idéntico.
- Comentarios autocontenidos: qué hace el bloque o por qué, sin citar tickets ni conversaciones.
