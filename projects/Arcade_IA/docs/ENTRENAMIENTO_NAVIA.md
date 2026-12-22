# NAVIA numerico v9: referencia conservada

El flujo actual N/v13 (siete rayos exactos, 19 entradas, solo A/D y F3 en ARCADE) esta en
[ENTRENAMIENTO_RAPIDO.md](ENTRENAMIENTO_RAPIDO.md) y su plan en
projects/Arcade_IA/docs/PLAN_NAVIA_RAPIDO.md. NAVIA abre entrenamiento sin
ventanas por defecto. Esta guia conserva el flujo numerico v9 anterior:
anadir `--native-v9` a todos sus comandos Python y a tools/build.py. Para
abrir la interfaz visual historica del CPP se usa `--legacy`.
La implementacion nueva no se ha ejecutado por peticion del usuario.

El modo `--legacy` con `projects/Arcade_IA/src/NAVIA.CPP` compila y abre
la interfaz visual DOS: guardada/cero, muestras y arquitectura persistidas,
paneles, neuronas y observador 3D con Ctrl+V. Ctrl+Shift+N en el aprendiz
crea experiencias que cierran automaticamente y se contrastan en el resumen.
El entrenamiento DOS actual L/version 11 usa 21 entradas continuas y cinco
salidas independientes W/A/S/D/Espacio; requiere una red nueva. Los sensores
cubren ocho sectores e incluyen vidas. Empieza con asteroides mezclados y
tres vidas: dano -2, curacion efectiva +1, muerte -5 y pared bloqueada -0.10/s.
K/version 10 queda conservado (`--train-v10 N`). El periodo sin balas mantiene
dos segundos de gracia. F2/Ctrl+N abre experiencias durante el entrenamiento.
El selector sigue la configuracion habitual. Los contratos se explican en
[IA_ARCADE.md](IA_ARCADE.md).

El entrenador numerico de esta guia es una alternativa explicita, sin BGI:
`tools/build.py projects/Arcade_IA/src/NAVIA.CPP --native`, o los comandos
Python indicados abajo. Usa el Python local del proyecto y NumPy 2.3.5;
un aprendiz procesa por lotes 16 simulaciones independientes.

El juego sigue siendo `projects/Arcade_IA/src/ARCADE.CPP`. Su compilacion normal conserva
el selector de pantalla. Inicio pregunta PERSONA/IA; Configuracion > IA muestra el modelo y permite recargarlo.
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
Tambien fija `curriculum_steps` (4096 decisiones por tanda) y
`empty_episode_seconds` (2 segundos; admite 0.6..5).
Al reanudar se conserva arquitectura, tasa y capacidad del checkpoint. Para
cambiarlas usar otra carpeta. Las escenas guardadas requieren el mismo numero
de entornos; no reinterpretar pesos entre formatos. Los nuevos entrenamientos usan NAVNN07/version 9; ver RANGO_RED.md.

## Escenarios y datos de entrada

Plan previo del curriculum solicitado: sustituir la mezcla inicial por cuatro
tandas estrictas (vacio, solo amarillos, solo rojas, solo blindadas), seguidas de
partidas normales con una semilla aleatoria persistida. Mantener cada condicion
durante toda su tanda, incluidos respawns, con 4096 decisiones por fase como
valor inicial configurable. El vacio usa episodios de dos segundos y conserva
municion/telemetria reales; gastar balas no da puntos ni recompensa de espera.
Guardar fase, progreso, escenas y RNG al pausar. Un checkpoint anterior conserva
pesos y replay y empieza el nuevo curriculum una sola vez. Validacion y holdout
siguen usando partidas normales y sus semillas reservadas.

El entrenador nativo sigue esta secuencia global para todos los entornos:

| Fase | Condicion durante toda la tanda |
| --- | --- |
| 1. Vacio | Ningun asteroide activo ni reapariciones; episodios de dos segundos |
| 2. Amarillos | Solo amarillos, con posiciones y tamanos aleatorios, tambien al reaparecer |
| 3. Rojos | Solo rojos aleatorios durante toda la tanda |
| 4. Indestructibles | Solo blindados aleatorios durante toda la tanda |
| 5. Mixto | Partidas normales, sin ejercicios forzados, con semilla aleatoria guardada |

Cada fase inicial recoge `curriculum_steps` decisiones; se redondea hacia
arriba al lote de entornos. Con los valores por defecto son 16384 decisiones
para las cuatro fases y despues continua el mixto hasta el limite solicitado.
Al cambiar de fase se reinician las escenas, sin sumar muertes ficticias.
Si se alcanza `--steps`, `--episodes` o se solicita parar antes, se conserva
la fase y su progreso; reanudar no repite las tandas ya terminadas.

En vacio, los rayos indican distancia libre (1), los tipos y objetivos ausentes
indican 0. Municion, posicion, vidas, recarga y accion anterior siguen siendo
datos reales; no se anulan las 32 entradas. Gastar las tres balas conserva las
penalizaciones de disparo sin objetivo y vaciado, no produce puntos y no recibe
la bonificacion por esperar de otras fases. Los episodios cortos permiten
recuperar pronto las tres balas mediante un nuevo episodio, sin alterar la
recarga normal de diez segundos del juego.

La fase mixta recibe una semilla nueva del sistema una sola vez, almacenada
en `STATUS.json` y `LAST.npz` junto con el estado RNG. Se conserva al reanudar.
El `seed` del INI sigue controlando la inicializacion y las fases preparatorias.
Las evaluaciones normales y el holdout mantienen sus semillas reservadas.

`projects/Arcade_IA/tools/ai/environment.py` conserva tambien los ocho escenarios
historicos para pruebas de fisica y sensores; el nuevo entrenamiento ya no
mezcla esos ejercicios despues de las tandas iniciales.

Mismas reglas que ARCADE: 20 ms por paso, seis pasos por decision, tres vidas,
100 puntos por roca, tres balas, recarga de diez segundos, amarillo que recarga,
blindada que absorbe balas, invulnerabilidad y colisiones barridas. La generacion
aleatoria de NumPy no pretende reproducir `rand()` de Turbo C; los estados
preparados se contrastan directamente en pruebas DOS.

Las 32 entradas de `projects/Arcade_IA/src/NAVFAST.H` y Python tienen este orden:

| Indices | Datos normalizados |
| --- | --- |
| 0..7 | Distancia de ocho rayos, incluyendo radio de nave/roca |
| 8..10 | Tipo central: roja, amarilla, blindada |
| 11..12 | Posicion X/Z de la nave |
| 13..15 | Municion, tiempo restante de recarga, espera entre disparos |
| 16..18 | Vidas, invulnerabilidad y velocidad de las rocas |
| 19..22 | Objetivo destructible: desplazamiento X/Z, amarillo y presencia |
| 23..28 | Movimiento anterior y disparo anterior |
| 29..31 | Blindada cercana: desplazamiento X/Z y presencia |

La red tiene dos capas de 16 neuronas y 970 parametros. La version 7 usa
softsign despues de cada suma completa y pesos/sesgos en [-1,+1]. Las entradas
y las activaciones de todas las capas quedan en ese mismo rango. El valor Q
se representa como h(Q/8), con h(s)=s/(1+abs(s)); el objetivo restaura Q antes
de combinarlo con la recompensa. Detalles y derivada en [RANGO_RED.md](RANGO_RED.md).
Seleccion determinista con margen inicial 0; el margen guardado se aplica igual
en Python y DOS. Durante entrenamiento se explora de 80 % a 5 % en 200000
decisiones; evaluar/jugar no agrega azar.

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
La fase vacia elimina el +0.002 por decision y trunca antes, segun el INI.

Validacion sobre partidas normales, sin ejercicios, con semillas 100000+i.
Se mide puntos, tiempo, muerte, municion, cambios de movimiento e inversiones.
Utilidad por partida: puntos/100 + 0.2*segundos - 5*muere.
Se sustituye el mejor ante mejora emparejada mayor que 1.96 errores estandar,
sin perder mas de 10 % de supervivencia media. Tambien puede ganar un candidato
con 25 % menos cambios de movimiento, sin perder mas de 5 % de utilidad media
ni de supervivencia. Es una regla practica sobre estas muestras, no una garantia
estadistica de comportamiento futuro. Ocho evaluaciones sin mejora detienen la tanda.
La parada por falta de mejora y el despliegue automatico se habilitan una vez
terminadas las cuatro fases iniciales; durante ellas se sigue validando y guardando.

Para desplegar debe superar quieto+disparo y azar tanto en validacion como en
100 semillas reservadas 900000+i, con utilidad mayor y al menos 90 % de su
supervivencia. El resultado del holdout se conserva por SHA-256; no se vuelve a
sortear ante un fallo. Las evaluaciones manuales usan 500000+i.

## Archivos y recuperacion

Todo resultado se escribe bajo `projects/Arcade_IA/logs/ai/`:

| Archivo | Uso |
| --- | --- |
| `native9/LAST.npz` | Ultimo aprendiz completo, replay y escenas |
| `native9/BEST.npz`, `BEST.PREV.npz` | Mejor validado y anterior |
| `native9/CANDIDATE.Q`, `BEST.Q` | Exportaciones compactas, no seleccionadas por si solas |
| `native9/METRICS.jsonl`, `STATUS.json` | Historial de calidad, contadores y rendimiento |
| `native9/stdout.log`, `stderr.log` | Salidas de consola y trabajos en segundo plano |
| `native9/HOLDOUT-*.json` | Prueba de promocion ligada al modelo |
| `NAVIA9.Q`, `NAVIA9.VAL` | Modelo desplegado y evidencia de holdout |
| `archive/` | Copias previas al despliegue |

`LAST.npz` incluye `extra.curriculum`: fase, decisiones de esa fase, parametros
y semilla mixta. STATUS y METRICS muestran el mismo progreso. Una continuacion
antigua sin ese campo conserva pesos, replay y optimizador, pero inicia la fase
vacia una sola vez y reinicia las escenas antiguas. Despues se reanuda exactamente.
No cambiar los parametros del curriculum dentro del mismo checkpoint; para
otro experimento usar otra carpeta. Cambiar la regla no modifica por si solo
el modelo desplegado ni garantiza que el siguiente candidato lo supere.

Un despliegue nuevo escribe 9 en `projects/Arcade_IA/config/NAVIA.CFG` para NAVNN07 y rayos de 180. Los valores 5/7 conservan NAVNN03/05 y rayos de 360. Es local y
esta excluido de Git, del mapa y de las exportaciones. `projects/Arcade_IA/config/navia.ini` es
compartido y publicable. La cabecera binaria NAVNN07/version 9 tiene 48 bytes,
dimensiones, contadores, margen en milesimas y FNV-1a; despues van los float32.
El juego rechaza tamanos/versiones/checksums invalidos y no cae silenciosamente
en otra red. Se escribe el marcador despues del modelo. Solo un proceso nativo
puede entrenar o desplegar en la misma carpeta.

`NET.CFG`, `S*.Q`, NAVIA5.Q y la carpeta native anterior se conservan.
Los nuevos entrenamientos usan native9 y rechazan LAST de versiones 5/7; no se convierten los pesos antiguos.
El snapshot incluye su version de sensores y rechaza reanudaciones mezcladas.
Los ocho raycasts se limitan a 180, normalizados por 180. Los canales de objetivo
lejano conservan sus unidades y alcance de 650; no son raycasts.
La variante visual de alcance corto escribe C*.Q/version 8. Para volver al formato
anterior, con el entrenamiento detenido, guardar otro valor en el marcador:

```powershell
Set-Content -LiteralPath projects/Arcade_IA/config/NAVIA.CFG -Value 4 -Encoding ascii
```

Recompilar ARCADE si procede y usar Configuracion > IA > Cargar modelo. El entrenador visual DOS es el predeterminado al ejecutar el CPP. Tambien se abre
con `projects/Arcade_IA/tools/windows/train_arcade_ai.py --legacy` y con `tools/build.py fuente
--legacy` (alias compatible del modo predeterminado); sus vistas/actores estan documentados en `projects/Arcade_IA/docs/IA_ARCADE.md`.

## Validacion y limites

`tests/test_navia_native.py` comprueba causalidad, distancias, recarga, corrupcion,
reanudacion exacta, sensores, predicciones y fisica contra
`tests/fixtures/FASTTEST.CPP`. `tests/fixtures/FASTEVAL.CPP` permite medir partidas
completas sin BGI en un montaje DOS aislado.
Tambien verifica ausencia persistente de obstaculos, penalizacion por vaciar
sin objetivos, colores durante respawn, orden de fases, semilla unica,
episodios vacios cortos, migracion y equivalencia de ejecucion seguida/reanudada.

```powershell
$env:VSBOX_TEST_DOSBOX='1'
.\tools\windows\run_python.ps1 -m unittest discover -s tests -v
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

Estas mediciones corresponden al modelo anterior al curriculum ordenado;
no validan un modelo entrenado con las nuevas cuatro fases.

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
