# El motor en otra PC (opcional)

El uso normal es todo en una sola máquina y no necesita nada de esto. Este modo sirve si
escribes en una máquina (una laptop, por ejemplo) y la gráfica está en otra PC de tu red:
`voz.py` corre donde escribes, manda a generar a la otra por SSH y trae los audios.

## Requisitos

- La PC del motor tiene que ser **Windows**: de ese lado corren los scripts de PowerShell de
  `remoto/`. La máquina desde la que escribes puede ser Windows, Mac o Linux.
- `ssh <nombre>` desde tu máquina tiene que entrar a la otra **sin pedir clave** (con llave SSH).
  En Windows, el servidor es la característica opcional «Servidor OpenSSH».
- `ssh` y `scp` en el PATH de tu máquina.

## Configuración

En `config.toml`, dentro de `[motor]`:

```toml
host = "mi-pc"              # el nombre con el que entras por SSH
carpeta = "D:/voz-motor"    # carpeta en esa PC, con ruta completa
```

Con `host` puesto, `python voz.py --instalar` copia los scripts de `remoto/` a esa carpeta y baja
allá el motor y los modelos. A partir de ahí se usa igual que en una sola máquina.

## Cómo funciona

1. `voz.py` sube la grabación de referencia y la lista de tomas a la otra PC.
2. Allá, `fondo.ps1` lanza `ronda.ps1` separado de la conexión, para que la tanda siga aunque
   el SSH se corte. `ronda.ps1` ejecuta el motor una vez por toma.
3. `voz.py` espera a que el registro termine en `FIN`, trae los wav y les da el acabado en tu máquina.

## Si falla

- **«La tanda no terminó a tiempo»:** la otra PC está apagada, dormida o no entra por SSH.
  Prueba `ssh <nombre> hostname`.
- **Cambiaste algo en `remoto/`:** vuelve a correr `python voz.py --instalar` para recopiarlo;
  no repite las descargas.
