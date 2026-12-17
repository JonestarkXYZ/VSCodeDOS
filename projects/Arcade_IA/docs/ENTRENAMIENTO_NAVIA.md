# NAVIA numerico: uso actual

Ctrl+Shift+B con `projects/Arcade_IA/src/NAVIA.CPP` abierto inicia un entrenador de consola,
sin selector de pantalla, BGI ni DOSBox. Se usa el Python local del proyecto;
NumPy 2.3.5 se instala automaticamente en ese venv. No hace falta abrir seis
ventanas: un aprendiz procesa por lotes 16 simulaciones independientes.

El juego sigue siendo `projects/Arcade_IA/src/ARCADE.CPP`. Su compilacion normal conserva
el selector de pantalla. R recarga el modelo desplegado; BOT activa su control.
Recompilar una vez ARCADE tras actualizar estos fuentes.

## Comandos

Windows, desde la raiz:

```powershell
# Continuar 100000 decisiones adicionales; guardar, evaluar y desplegar si mejora.
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --steps 100000

# Trabajo en segundo plano y consulta/parada ordenada.
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --background --steps 500000
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --status
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --stop

# Evaluar sin ajustar pesos. Desplegar separadamente el mejor validado.
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --evaluate 100
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --deploy
```

Linux usa la misma implementacion:

```bash
bash tools/linux/run_python.sh projects/Arcade_IA/tools/linux/train_arcade_ai.py --steps 100000
bash tools/linux/run_python.sh projects/Arcade_IA/tools/linux/train_arcade_ai.py --status
bash tools/linux/run_python.sh projects/Arcade_IA/tools/linux/train_arcade_ai.py --stop
```

`--steps` cuenta decisiones adicionales y redondea al lote de entornos.
`--episodes N` permite terminar tras N episodios adicionales; cero continua
hasta parada o falta de mejora. Ctrl+C guarda antes de salir. `--no-deploy`
permite experimentar sin reemplazar el modelo del juego. `--folder projects/Arcade_IA/logs/ai/otro`
crea un aprendizaje separado; combinarlo con `--no-deploy` durante experimentos.

`projects/Arcade_IA/config/navia.ini` fija pasos, entornos, capacidad de replay, tasa, lote,
periodo/cantidad de evaluacion, paciencia y despliegue automatico condicionado.
Al reanudar se conserva arquitectura, tasa y capacidad del checkpoint. Para
cambiarlas usar otra carpeta. Las escenas guardadas requieren el mismo numero
de entornos; no reinterpretar pesos NAVNN02 como NAVNN03.

## Escenarios y datos de entrada

`projects/Arcade_IA/tools/ai/environment.py` prepara estados fisicos, sin imagenes ni puntos
inventados: roja alineada, verde con poca municion, blindada, recarga proxima,
borde, varias rocas y velocidad alta. Los episodios nuevos mezclan 40 % de
partidas normales y 60 % de ejercicios equilibrados. Las rocas vuelven despues
a su ciclo de aparicion normal. La primera tanda comienza con partidas normales.

Mismas reglas que ARCADE: 20 ms por paso, seis pasos por decision, tres vidas,
100 puntos por roca, tres balas, recarga de diez segundos, verde que recarga,
blindada que absorbe balas, invulnerabilidad y colisiones barridas. La generacion
aleatoria de NumPy no pretende reproducir `rand()` de Turbo C; los estados
preparados se contrastan directamente en pruebas DOS.

Las 32 entradas de `projects/Arcade_IA/src/NAVFAST.H` y Python tienen este orden:

| Indices | Datos normalizados |
| --- | --- |
| 0..7 | Distancia de ocho rayos, incluyendo radio de nave/roca |
| 8..10 | Tipo central: roja, verde, blindada |
| 11..12 | Posicion X/Z de la nave |
| 13..15 | Municion, tiempo restante de recarga, espera entre disparos |
| 16..18 | Vidas, invulnerabilidad y velocidad de las rocas |
| 19..22 | Objetivo destructible: desplazamiento X/Z, verde y presencia |
| 23..28 | Movimiento anterior y disparo anterior |
| 29..31 | Blindada cercana: desplazamiento X/Z y presencia |

La red tiene dos capas de 16 neuronas, 970 parametros y Leaky ReLU. Seleccion
determinista, con histeresis de 0.005 para no cambiar por ventajas Q minimas;
el margen viaja en el checkpoint y se aplica tambien en DOS. Durante entrenamiento
se explora de 80 % a 5 % en 200000 decisiones; evaluar/jugar no agrega azar.

## Aprendizaje y seleccion

Double DQN separa seleccion y valoracion del objetivo, con Huber, Adam, lote 128,
gamma 0.99 y red objetivo cada 1000 actualizaciones. Replay uniforme de 32768
transiciones, frente a las 128 volatiles del entrenador historico. Se guarda
replay, optimizador, red objetivo, RNG y escenas activas para continuar.

Recompensas por decision: +1 por roca destruida, +0.03 por esquiva real, -1.5
por vida perdida y -1.5 adicional al morir, -0.005 por disparo, -0.03 adicional
sin objetivo alineado, -0.05 al vaciar, +0.002 por paso de decision y -0.005
por inversion de movimiento. Un limite de 60 segundos trunca la recogida pero
no se trata como muerte en el bootstrap. Son parametros de aprendizaje;
la fisica y los puntos de ARCADE permanecen iguales.

Validacion sobre partidas normales, sin ejercicios, con semillas 100000+i.
Se mide puntos, tiempo, muerte, municion, cambios de movimiento e inversiones.
Utilidad por partida: puntos/100 + 0.2*segundos - 5*muere.
Se sustituye el mejor ante mejora emparejada mayor que 1.96 errores estandar,
sin perder mas de 10 % de supervivencia media. Tambien puede ganar un candidato
con 25 % menos cambios de movimiento, sin perder mas de 5 % de utilidad media
ni de supervivencia. Es una regla practica sobre estas muestras, no una garantia
estadistica de comportamiento futuro. Ocho evaluaciones sin mejora detienen la tanda.

Para desplegar debe superar quieto+disparo y azar tanto en validacion como en
100 semillas reservadas 900000+i, con utilidad mayor y al menos 90 % de su
supervivencia. El resultado del holdout se conserva por SHA-256; no se vuelve a
sortear ante un fallo. Las evaluaciones manuales usan 500000+i.

## Archivos y recuperacion

Todo resultado se escribe bajo `projects/Arcade_IA/logs/ai/`:

| Archivo | Uso |
| --- | --- |
| `native/LAST.npz` | Ultimo aprendiz completo, replay y escenas |
| `native/BEST.npz`, `BEST.PREV.npz` | Mejor validado y anterior |
| `native/CANDIDATE.Q`, `BEST.Q` | Exportaciones compactas, no seleccionadas por si solas |
| `native/METRICS.jsonl`, `STATUS.json` | Historial de calidad, contadores y rendimiento |
| `native/stdout.txt`, `stderr.txt` | Salidas de consola y trabajos en segundo plano |
| `native/HOLDOUT-*.json` | Prueba de promocion ligada al modelo |
| `NAVIA5.Q`, `NAVIA5.VAL` | Modelo desplegado y evidencia de holdout |
| `archive/` | Copias previas al despliegue |

`projects/Arcade_IA/config/NAVIA.CFG` contiene 5 cuando el juego debe cargar NAVNN03. Es local y
esta excluido de Git, del mapa y de las exportaciones. `projects/Arcade_IA/config/navia.ini` es
compartido y publicable. La cabecera binaria NAVNN03/version 5 tiene 48 bytes,
dimensiones, contadores, margen en milesimas y FNV-1a; despues van los float32.
El juego rechaza tamanos/versiones/checksums invalidos y no cae silenciosamente
en otra red. Se escribe el marcador despues del modelo. Solo un proceso nativo
puede entrenar o desplegar en la misma carpeta.

`NET.CFG`, `S*.Q` y tablas anteriores se conservan. Para volver al formato
anterior, con el entrenamiento detenido, guardar otro valor en el marcador:

```powershell
Set-Content -LiteralPath projects/Arcade_IA/config/NAVIA.CFG -Value 4 -Encoding ascii
```

Recompilar ARCADE si procede y pulsar R. El entrenador DOS historico se conserva
con `projects/Arcade_IA/tools/windows/train_arcade_ai.py --legacy` y con `tools/build.py fuente
--legacy`; sus vistas/actores estan documentados en `projects/Arcade_IA/docs/IA_ARCADE.md`.

## Validacion y limites

`projects/Arcade_IA/tests/test_navia_native.py` comprueba causalidad, distancias, recarga, corrupcion,
reanudacion exacta, sensores, predicciones y fisica contra
`projects/Arcade_IA/tests/fixtures/FASTTEST.CPP`. `projects/Arcade_IA/tests/fixtures/FASTEVAL.CPP` permite medir partidas
completas sin BGI en un montaje DOS aislado.

```powershell
$env:VSBOX_TEST_DOSBOX='1'
.\tools\windows\run_python.ps1 -m unittest discover -s projects/Arcade_IA/tests -v
```

Las comprobaciones numericas y DOS no demuestran suavidad visual percibida.
Linux comparte el codigo, pero requiere una prueba real en Linux antes de
afirmar compatibilidad verificada. El rendimiento se informa en decisiones/s
del bucle numerico y del trabajo completo; no equivale a FPS ni a multiplicar
por seis el contador de ventanas.

Referencias primarias: [Double DQN](https://arxiv.org/abs/1509.06461),
[Generator de NumPy](https://numpy.org/doc/stable/reference/random/generator.html)
y [persistencia NPZ](https://numpy.org/doc/stable/reference/generated/numpy.savez_compressed.html).

## Resultado local del 16-12-2026

Modelo desplegado: 200016 decisiones, dos capas de 16, 970 parametros y margen
0.005. Comparacion de cien partidas completas en DOSBox, indices de semilla
200..299, tres vidas, puntos por roca y limite de sesenta segundos:

| Politica | Puntos medios | Segundos medios | Muertes |
| --- | ---: | ---: | ---: |
| S316 anterior | 289 | 33.9574 | 87 % |
| NAVIA nativo | 745 | 58.3115 | 11 % |
| Quieto y disparo | 185 | 19.3533 | 100 % |
| Azar | 224 | 16.3912 | 100 % |

El modelo desplegado y la copia del ensayo tienen SHA-256
`deca16fd56daee084a5498f162b81c4f69ecb9307ed651adc672eaadd6b7df9a`.
En cien partidas numericas reservadas obtuvo 718 puntos medios, 58.8403 segundos
y 8 % de muertes. La evaluacion normal de validacion registro aproximadamente
0.25 cambios de movimiento por decision para el candidato seleccionado, frente
a 0.57 en el primer candidato sin margen; no es una medida visual de fluidez.
Una tanda de 80000 decisiones adicionales alcanzo alrededor de 5000 decisiones/s
del bucle numerico, excluyendo evaluacion y guardado. Son mediciones de este
equipo y de estas semillas; no garantizan el mismo resultado de un entrenamiento
nuevo o de partidas ilimitadas.
