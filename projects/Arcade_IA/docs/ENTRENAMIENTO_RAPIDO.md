# NAVIA L/v11 sin ventanas

El flujo habitual entrena en Python/NumPy: un aprendiz central procesa 128
simulaciones numericas por lotes. No abre DOSBox, selector, paneles ni observador.
Los actores DOS y sus ventanas no intervienen. El juego ARCADE conserva su
ejecucion y selector habituales. Plan: projects/Arcade_IA/docs/PLAN_NAVIA_RAPIDO.md.

Esta implementacion no se ha ejecutado, compilado ni probado por peticion del
usuario. La velocidad, la paridad DOS y el comportamiento quedan por confirmar.
No se atribuyen al flujo nuevo las mediciones anteriores del entrenador v9.

## Arranque

Desde la raiz de VSBOX, abrir projects/Arcade_IA/src/NAVIA.CPP y pulsar
Ctrl+Shift+B inicia o reanuda logs/ai/native11 dentro de Arcade_IA. Sin un estado
nativo previo empieza una red nueva; no carga ni borra silenciosamente L316.Q.
Una sola ejecucion basta: abrir quince consolas no crea quince aprendices.

Para continuar explicitamente el modelo DOS anterior, cerrar antes sus ventanas
y ejecutar una sola vez, con native11 aun sin LAST.npz:

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --import-model projects/Arcade_IA/logs/ai/L316.Q --steps 500000 --no-deploy
```

Importar conserva la arquitectura, pesos y contadores del archivo original;
inicia replay, RNG NumPy, escenas, red objetivo y progreso de ejercicios nuevos.
El entrenamiento DOS no guarda su replay ni la red objetivo en L*.Q. No es una
reanudacion exacta de sus ocho horas. El archivo original no se modifica.
INITIAL.Q guarda una copia del modelo importado. Si se empieza desde cero y
NET.CFG ya selecciona una L/v11, guarda esa red como referencia anterior.
La validacion y el holdout tambien la comparan para rechazar regresiones.
Cambiar L316.Q por el L*.Q que corresponda si se selecciono otra arquitectura.

Para evaluar directamente ese modelo sin entrenarlo ni desplegarlo:

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --evaluate 100 --import-model projects/Arcade_IA/logs/ai/L316.Q
```

Continuar despues desde LAST, consultar y detener ordenadamente:

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --steps 500000 --no-deploy
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --status
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --stop
```

Ctrl+C guarda entre lotes. --background ejecuta sin ventana adicional y conserva
stdout.log/stderr.log. --episodes N cuenta episodios adicionales agregados de
todas las simulaciones; --episodes 0 continua hasta parada o falta de mejora.
--steps cuenta transiciones adicionales y redondea al lote de entornos.

Linux utiliza tools/linux/run_python.sh y la entrada
projects/Arcade_IA/tools/linux/train_arcade_ai.py con los mismos argumentos.
--folder permite separar experimentos; otra carpeta no despliega automaticamente.
--environments cambia el numero de partidas al crear una carpeta; un LAST con
escenas guardadas exige conservar ese numero y el resto del contrato entrenable.

## Aprendizaje y ejercicios

projects/Arcade_IA/config/navia.ini, seccion [native11], configura el flujo nuevo:
128 entornos, 65536 experiencias, lote 256 y cuatro ajustes por cada 32
transiciones, despues de 4096 transiciones de calentamiento. El muestreo reserva
parte de cada lote a las habilidades presentes sin recorrer toda la memoria.
La frecuencia de ajustes depende de experiencias, no del numero de entornos.

La red conserva L/v11: 21 entradas, cinco teclas W/A/S/D/Espacio y una cabeza
interna de valor. No agrega entradas, reglas de pilotaje ni un control automatico
para regresar al centro. Mantiene softsign, Q factorizado, gamma .995, pesos
[-1,+1] y copia de la red objetivo cada 1000 ajustes. SGD se aplica a la media
del lote, con tasa inicial .02 configurable: no equivale al SGD online DOS .002
en otro orden. Los estados de entrenamiento guardan tambien la memoria y el RNG.

| Fase | Encuentro y objetivo |
| --- | --- |
| Paredes | Empezar junto a una pared o esquina variable y recuperar 16 unidades de margen |
| Esquiva | Amenaza alineada, de tipo variable, pasar sin recibir impacto y registrar esquiva real |
| Punteria | Roja o amarilla cercana, una bala inicial y destruir el objetivo |
| Recuperacion | Pocas vidas, pickup recuperable y municion limitada; conseguir curacion efectiva |
| Mixto con repaso | Partidas normales y 20 % de reinicios con ejercicios de habilidades anteriores |

Antes de la fase final, 25 % de los reinicios son partidas normales de asteroides
mezclados. Las otras escenas duran entre cuatro y seis segundos y varian su
posicion y tipos. Al superar una habilidad se siguen repasando las anteriores.
No se mantiene una escena memorizada ni se exige terminar todos los ejercicios
para empezar a ver el juego completo. Las proporciones son de reinicios, no de
transiciones: los episodios normales duran mas.

Cada habilidad necesita al menos 20000 transiciones globales en su fase y
80 % de aciertos en 16 encuentros reservados sin exploracion. Si no alcanza el
umbral permanece en esa fase; terminar una tanda --steps no demuestra dominio.
Los objetivos del ejercicio pagan +.25 una sola vez y terminan esa escena.
No hay recompensa por permanecer en el centro ni por mover continuamente.

Las partidas normales conservan la recompensa DOS: dano -2, curacion efectiva
+1, muerte -5, pared bloqueada -.10 por segundo, vaciado sin recuperar tres
balas -.25 tras dos segundos, esquiva real +.05 y roca +.02. Cada diez rocas
dan +2 de recompensa de entrenamiento. El puntaje visible sube cien por roca,
como ARCADE, para que aumente la dificultad con las mismas unidades del juego;
el viejo NAVIA DOS subia cien cada diez. Disparo +.0001 y disparo sin oportunidad -.02.
El limite de episodio es terminal, igual que el entrenador L/v11 DOS.

La exploracion del nuevo aprendizaje baja por transiciones nuevas de 35 % a
3 % en 500000 decisiones. Importar un contador DOS alto no salta esa etapa.
Evaluar y jugar usan cero exploracion: observar acciones de entrenamiento no
permite juzgar por si solo la politica determinista.

## Evaluacion y modelo del juego

Cada 50000 transiciones se miden partidas normales y las cuatro habilidades.
Las semillas de entrenamiento, validacion, ejercicios y holdout estan separadas.
El registro incluye impactos, vidas, rocas, puntos, fraccion de tiempo bloqueado
y cerca de bordes, inversiones, cambios de movimiento, uso de cada tecla y
distribucion de las 32 mascaras. Estar cerca de un borde se mide, sin castigarlo
automaticamente cuando es una maniobra valida.

La seleccion compara utilidad emparejada y supervivencia. Utilidad por partida:
rocas + .2*segundos - 5*muere - .5*impactos - .2*segundos_bloqueado.
Se requiere mejora mayor que 1.96 errores estandar de diferencias, o 25 % menos
inversiones sin perder mas de 5 % de utilidad. Se tolera como maximo 5 % menos
supervivencia y dos puntos porcentuales mas de bloqueo. Esta regla practica no
garantiza generalizacion. Doce evaluaciones sin mejora despues de completar las
habilidades detienen la tanda.

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --evaluate 100
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --skills
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --deploy
```

--evaluate y --skills no ajustan pesos. Leen BEST.npz, o LAST.npz si aun no hay
mejor candidato. --deploy exige habilidades completas y validacion aprobada;
despues contrasta cien semillas reservadas contra quieto/disparo y azar.
Si existe una L anterior como referencia, tambien debe superarse antes de reemplazarla.
Un holdout fallido se conserva ligado al checksum y cantidad, no se vuelve a
sortear al repetir la orden.

El despliegue escribe L{capas}{ancho}.Q, NET.CFG y el marcador local NAVIA.CFG=11
en las rutas que ARCADE ya admite. Antes respalda modelo y selecciones en
logs/ai/archive. Rechaza desplegar mientras exista el bloqueo DOS NAVIA.LCK.
Para observar el resultado, abrir ARCADE y usar Configuracion > IA > Cargar
modelo. El juego no introduce exploracion aleatoria y no frena al aprendiz.
El auto despliegue solo se permite en la carpeta native11 habitual, al terminar
la tanda, tras cumplir todos los requisitos; --no-deploy lo deshabilita.

## Progreso en la terminal

El entrenador nativo L/v11 actualiza un mismo panel aproximadamente cada segundo,
entre lotes, sin acumular los mensajes periodicos en la terminal interactiva.
Redibuja sus propias filas; el historial anterior de la consola se conserva.
En Windows habilita los controles de terminal cuando estan disponibles; si no,
usa una sola linea. Las filas largas se recortan al ancho de la terminal.

- Step: decisiones individuales de esta ejecucion / objetivo y porcentaje.
- Total historico: decisiones y episodios acumulados, incluidas tandas anteriores.
- Velocidad, replay, exploracion, fase del aprendizaje y ultima evaluacion medida.
- Estado: entrenando, evaluando la red, evaluando habilidades o guardando.

Con --episodes N se muestran los steps realizados y el avance N de episodios;
con --episodes 0 se indica sin limite y no se inventa un porcentaje. Cada lote
contiene varias decisiones: el contador puede superar ligeramente el objetivo
al completar el ultimo lote. Durante una evaluacion los steps no avanzan.

stdout.log conserva texto normal aproximadamente cada cinco segundos y en los
cambios de estado, sin codigos de redibujado. En segundo plano o con stdout
redirigido se usa tambien texto normal. STATUS.json y --status incluyen
steps_completed, steps_target, episodes_this_run, episodes_target,
progress_percent y phase. El nuevo panel aparece al iniciar la siguiente
ejecucion del entrenador; un proceso ya abierto mantiene el codigo que cargo.

## Archivos y modos conservados

Al terminar una tanda aparece RESULTADO FINAL NAVIA L/v11. Distingue la ultima
red entrenada de BEST y muestra si quedan habilidades pendientes, si supera
las referencias, si aprobo la evaluacion final reservada y si ese BEST esta
seleccionado para ARCADE. La aprobacion se refiere a esos criterios medidos;
no garantiza un buen resultado en cualquier partida del juego.

Muestra cantidad de partidas sin exploracion, limite de tiempo, puntaje medio,
mediana, minimo y maximo observado, supervivencia, muertes y bloqueo en paredes.
El maximo observado no es un techo ni una prediccion para partidas ilimitadas:
las evaluaciones normales duran como maximo sesenta segundos por partida.
Tambien se conserva el puntaje de cada episodio en los datos de evaluacion.

Ctrl+C o --stop guardan sin iniciar una evaluacion extra: si el ultimo estado
todavia no se evaluo, el informe marca sus metricas como anteriores o ausentes.
Las evaluaciones antiguas no contienen extremos de puntaje; se muestran como
no registrados, sin inventarlos a partir de la media. La siguiente evaluacion
del flujo nuevo los registrara. El informe se imprime tambien en stdout.log.

En projects/Arcade_IA/logs/ai/native11:

- LAST.npz conserva el aprendiz, replay, RNG, escenas y progreso reanudable.
- BEST.npz y BEST.PREV.npz conservan el mejor y el anterior.
- CANDIDATE.Q y BEST.Q son exportaciones; no seleccionan por si solas el juego.
- INITIAL.Q conserva la referencia DOS anterior, importada o seleccionada al iniciar.
- STATUS.json y METRICS.jsonl muestran rendimiento, habilidades y calidad.
- RESULTADO.LOG y RESULTADO.json conservan el resumen de la ultima tanda;
  --status tambien incluye ese resultado al terminar.
- HOLDOUT-*.json conserva la evidencia de despliegue por checksum.

El replay L se guarda sin comprimir, aproximadamente 12 MB de matrices a plena
capacidad, mas escenas y metadatos. Evita dedicar CPU a compresion; el guardado
es atomico cada sesenta segundos y al parar. Abrir otra consola del mismo
aprendiz se rechaza mediante bloqueo del sistema operativo.

--native-v9 conserva el entrenador numerico anterior, su configuracion [training]
y native9. tools/build.py fuente --legacy abre el entrenador visual DOS antiguo.
En Windows, el modo DOS usa core=dynamic para entrenamiento y experiencias,
mantiene el observador historico y su limite 2x. Los actores calculan trazas
solo cuando toca dibujar. Los ocho sectores reutilizan geometria de objetos
dentro de una observacion y la invalidan antes del estado siguiente.

No se ejecutaron pruebas ni mediciones del nuevo flujo. La compatibilidad
funcional, el rendimiento real y el pilotaje deben comprobarse por el usuario.
