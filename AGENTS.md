# local-voice

Generador de voz: `voz.py` orquesta, el motor audio.cpp genera (local o por SSH), `post.py` da el acabado.
Python sin dependencias fuera de numpy y scipy; scripts de PowerShell en `remoto/` para la PC del motor.

## Reglas

- Nada fijo en el código que dependa de una máquina: nombres de PC, carpetas, voces y modelos van en `config.toml`.
- `config.toml`, `refs/` (voces de personas) y `salidas/` no se suben. Si agregas una opción, ponla también en `config.example.toml`.
- Un solo sitio arma los argumentos del motor: `argumentos()` en `voz.py`. `remoto/ronda.ps1` solo los ejecuta.
- Si cambias algo en `remoto/`, hay que volver a copiarlo a la carpeta del motor (`python voz.py --instalar` lo hace).
- Comentarios autocontenidos: qué hace el bloque o por qué, sin citar tickets ni conversaciones.
- El oído humano decide acento, ritmo y naturalidad; una nota automática no basta para cambiar la receta por defecto.
