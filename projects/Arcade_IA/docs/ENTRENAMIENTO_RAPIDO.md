# NAVIA L/v11 sin ventanas

El flujo habitual entrena en Python/NumPy: un aprendiz central procesa 128
simulaciones numericas por lotes. No abre DOSBox, selector ni observador grafico.
Los actores DOS y sus ventanas no intervienen. El juego ARCADE conserva su
ejecucion y selector habituales. Plan: projects/Arcade_IA/docs/PLAN_NAVIA_RAPIDO.md.

La ultima tanda lessons4 completo ocho horas y 519400448 pasos nuevos, a 18035
pasos/s. El ejercicio de paredes tuvo 0 % en las 1048 evaluaciones; la politica
final no se desplazaba en el 81.86 % de sus decisiones. Ocho recuperaciones al
BEST del juego no corrigieron ese estancamiento. No se aprobo ni desplego.
El contrato actual lessons5 incorpora guia de paredes durante el aprendizaje y
un ancla separada de habilidades. Esta revision no se ha ejecutado ni probado.

## Arranque

Presentacion de terminal: aplicar colores ANSI al panel de progreso existente,
con titulo y rendimiento en cian, avance y aciertos en verde, tiempos y ancla
en amarillo, y fases en magenta. Recortar las filas antes de colorearlas y
restablecer el color en cada fila. Conservar el texto de los registros y la
salida sin colores cuando la terminal no admita ANSI. El cambio solo afecta
la presentacion; no modifica entrenamiento, modelos ni configuracion.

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
Antes de aprender, lessons5 proyecta las salidas opuestas de la politica nueva;
INITIAL.Q conserva los pesos originales y su decodificacion anterior.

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

Ctrl+C solicita parada entre lotes y tambien durante evaluaciones; guarda LAST.npz
con pesos, objetivo, memoria, RNG, escenas y contadores antes de imprimir el
informe. Esperar a que termine el guardado y vuelva el prompt. No reinicia la red.
Cerrar la terminal a la fuerza o cortar energia no equivale a Ctrl+C: en ese caso
se recupera el ultimo guardado periodico, configurado cada sesenta segundos.
--background ejecuta sin ventana adicional y conserva stdout.log/stderr.log;
detenerlo desde otra consola con --stop.
Si falla dentro del aprendizaje, STATUS.json conserva tipo, mensaje y traceback
en error. stderr.log captura la excepcion antes de restaurar la salida de consola;
la ejecucion en segundo plano captura tambien errores de inicio y salida.

Una tanda anterior fallo a los 18 min 38 s por WinError 5 al
reemplazar STATUS.json, conservando LAST con 59708544 decisiones. No se atribuye
ese bloqueo a un programa concreto porque el registro no identifica al titular.
La correccion posterior incorpora ocho intentos de reemplazo atomico en Windows
para errores 5/32/33, con espera total maxima de 2.25 s. JSON, exportaciones y
checkpoints usan el mismo mecanismo. Los demas errores siguen propagandose.
Si STATUS permanece bloqueado, el aprendiz continua, reintenta en el siguiente
refresco y avisa en stderr como maximo una vez por minuto; status_write_failures
cuenta los intentos fallidos y status_write_pending marca publicacion pendiente.
Los errores persistentes al guardar checkpoints no se ocultan. Esta correccion
no se ha ejecutado ni probado en otra tanda durante la revision de resultados.

--steps N positivo cuenta transiciones adicionales y redondea al lote de entornos.
Con steps=0 en [native11], o --steps 0, time_hours limita el tiempo real de esta
ejecucion. La configuracion preparada es:

```ini
[native11]
steps = 0
time_hours = 8
save_seconds = 60
```

Cuenta carga, simulacion, evaluacion y guardados. Al vencer solicita parada y
guarda; el ultimo guardado/informe pueden prolongarse unos segundos. La cuenta
regresiva aparece en la consola. time_hours=0 significa sin limite automatico:
parar con Ctrl+C o --stop. Reanudar inicia un presupuesto nuevo de horas, sin
borrar el aprendizaje acumulado. Con steps positivo, time_hours no interviene.

En VSCode, Terminal > Ejecutar tarea > NAVIA: entrenar (tiempo del INI) abre
una terminal dedicada usando el Python local. Esta tarea fuerza --steps 0 y
respeta time_hours; actualmente ocho horas para simulacion, evaluacion y ajustes
incluidos. Al vencer guarda el aprendizaje y escribe el informe. Mantener VSCode
abierto y el equipo encendido para completar la tanda.

--episodes N tiene prioridad: cuenta episodios adicionales agregados de todas
las simulaciones e ignora steps/time_hours. --episodes 0 continua hasta parada.
El modo por tiempo o sin limite ignora la paciencia para no terminar antes de
el plazo configurado; los limites positivos conservan la parada por falta de mejora.
Al parar por peticion/tiempo no se inicia holdout ni se despliega sin validarlo:
--deploy permite solicitarlo despues, si el candidato completo es elegible.

Linux utiliza tools/linux/run_python.sh y la entrada
projects/Arcade_IA/tools/linux/train_arcade_ai.py con los mismos argumentos.
--folder permite separar experimentos; otra carpeta no despliega automaticamente.
--environments cambia el numero de partidas al crear una carpeta; un LAST con
escenas guardadas exige conservar ese numero y el resto del contrato entrenable.

## Aprendizaje y ejercicios

projects/Arcade_IA/config/navia.ini, seccion [native11], configura el flujo nuevo:
128 entornos, 65536 experiencias, lote 256 y dos ajustes por cada 128
transiciones, despues de 4096 transiciones de calentamiento. El muestreo reserva
parte de cada lote a las habilidades presentes sin recorrer toda la memoria.
La frecuencia de ajustes depende de experiencias, no del numero de entornos.

La red conserva L/v11: 21 entradas, cinco teclas W/A/S/D/Espacio y una cabeza
interna de valor. No agrega entradas, reglas de pilotaje ni un control automatico
para regresar al centro. Mantiene softsign, Q factorizado, gamma .995, pesos
[-1,+1] y copia de la red objetivo cada 1000 ajustes. SGD se aplica a la media
del lote, con tasa inicial .005 configurable: no equivale al SGD online DOS .002
en otro orden. Los estados de entrenamiento guardan tambien la memoria y el RNG.

Los pesos de salida W/S y A/D se mantienen opuestos mediante SGD proyectado.
Sus sesgos comparten un margen negativo minimo .02 y un desplazamiento aprendido:
la suma de las dos preactivaciones es negativa para cualquier entrada. Como
softsign conserva el signo, nunca se pulsan ambas direcciones de un eje y existe
una zona de reposo para quedarse quieto o mover solo el otro eje. Esto elimina
acciones contradictorias tanto en Python como al exportar al lector DOS
existente. Espacio sigue siendo independiente. La exploracion usa solamente
18 combinaciones reales: nueve movimientos con/sin disparo. NAVNN09, L*.Q y
el decodificador de modelos antiguos conservan su contrato.

wall_guidance=.5 agrega una perdida auxiliar a las muestras de paredes del lote.
El objetivo sale de las entradas de posicion que ya observa la red: x=-108*i16,
z=60*(i18+1)-20. En x>92 se ensena izquierda, x<-92 derecha, z>84 atras y z<-4
adelante; el eje que recupero 16 unidades queda neutral. Las cuatro salidas de
movimiento tienen objetivo +.25 para el sentido necesario y -.25 para los demas.
Esto ajusta pesos durante fit y conserva TD. No sustituye la accion del agente,
no agrega sensores y no existe un piloto automatico al evaluar o jugar.
STATUS separa wall_guidance_loss de la perdida TD; ninguna demuestra calidad por si sola.

| Fase | Encuentro y objetivo |
| --- | --- |
| Paredes | Empezar junto a una pared o esquina variable y recuperar 16 unidades de margen |
| Esquiva | Amenaza alineada, de tipo variable, pasar sin recibir impacto y registrar esquiva real |
| Punteria | Roja o amarilla cercana, una bala inicial y destruir el objetivo |
| Recuperacion | Pocas vidas, pickup recuperable y municion limitada; conseguir curacion efectiva |
| Mixto con repaso | Partidas normales y 20 % de reinicios con ejercicios de habilidades anteriores |

Antes de la fase final, 25 % de los reinicios son partidas normales de asteroides
mezclados. Las otras escenas duran entre cuatro y seis segundos y varian su
posicion y tipos. Los cuatro ejercicios estan disponibles desde el inicio,
con mas peso para el deficit y la fase actual; no quedan tres sin practicar
si paredes se atasca. Al superar una habilidad se siguen repasando las anteriores.
No se mantiene una escena memorizada ni se exige terminar todos los ejercicios
para empezar a ver el juego completo. Las proporciones son de reinicios, no de
transiciones: los episodios normales duran mas.

Cada habilidad necesita al menos 20000 transiciones globales en su fase y
80 % de aciertos en 16 encuentros reservados sin exploracion, en dos mediciones
consecutivas. El repaso se reparte entre habilidades disponibles segun su deficit
observado, con refuerzo de la fase actual si aun falla. La graduacion exige que
las cuatro habilidades mantengan esas dos mediciones; si luego alguna empeora,
vuelve a aumentar el repaso y no se declara dominio actual. Terminar una tanda
--steps no demuestra dominio.

Los objetivos del ejercicio pagan +.25 una sola vez y terminan esa escena.
Solo al entrenar paredes se suma .08 por recuperar las 16 unidades de margen,
proporcional al avance y descontando retrocesos. En esquinas se promedia el
margen de los ejes activos para reconocer avances parciales. Recuperacion suma .04 por cada
12 unidades de acercamiento controlado por la nave, acotado a +/- .04 por step.
Se mide contra la posicion anterior del pickup: su movimiento automatico no paga,
ni esperar inmovil. No hay premio por permanecer en el centro. Evaluacion y
partidas normales no reciben estas ayudas de ejercicio. Entrenar cualquier
ejercicio cuesta .005 por decision y fallarlo por tiempo/muerte cuesta .5;
esperar quieto hasta el limite ya no ofrece retorno cero. En lessons5, los
multiplicadores de feedback descritos mas abajo se aplican solo al entrenar.

Al reanudar lessons1..4, copia checkpoints, informes, SKILLS y feedback a
native11/archive/*-before-lessons5-skills. Conserva pesos/objetivo, progreso de
exploracion, hitos, contadores y RNG de LAST. Fija una vez la tasa inicial .005
para el metodo nuevo; retira solo muestras de ejercicios con recompensas viejas
y mascaras antiguas que activaban opuestos. Conserva las experiencias normales
legales. Reinicia escenas y mediciones actuales, referencias y seleccion de ancla.
Conserva el feedback guardado: fase, factores, tiempo activo, pruebas, direccion
y transiciones restantes. Una calibracion finalizada no vuelve a empezar.
Si faltaba vincular controles, proyecta tambien la politica aceptada y remide
solo su referencia antes de continuar ese bloque. Si ya era lessons4, no modifica
los pesos para esta conversion ni vuelve a medir una referencia identica.
Las mediciones antiguas siguen respaldadas y no aprueban la politica
actual. BEST activo se sustituye solo con nuevas mediciones de lessons5;
el lector de despliegue rechaza entretanto su contrato anterior. No cambia el
modelo seleccionado en ARCADE ni escribe sobre L*.Q al migrar.

Las recompensas base antes de aplicar los multiplicadores son: dano -2, curacion efectiva
+1, muerte -5, pared bloqueada -.10 por segundo, vaciado sin recuperar tres
balas -.25 tras dos segundos, esquiva real +.05 y roca +.02. Cada diez rocas
dan +2 de recompensa de entrenamiento. El puntaje visible sube cien por roca,
como ARCADE, para que aumente la dificultad con las mismas unidades del juego;
el viejo NAVIA DOS subia cien cada diez. Disparo +.0001 y disparo sin oportunidad -.02.
El limite de episodio es terminal, igual que el entrenador L/v11 DOS.

La exploracion normal baja por transiciones nuevas de 35 % a 3 % en 500000
decisiones. Los ejercicios tienen un suelo lesson_exploration=.15 para seguir
descubriendo acciones despues de una tanda larga. Importar un contador DOS alto
no salta la etapa inicial de exploracion.
Evaluar y jugar usan cero exploracion: observar acciones de entrenamiento no
permite juzgar por si solo la politica determinista.

## Primero calibracion de feedback, despues entrenamiento final

El flujo lessons5 usa dos fases automaticas. No cambia sensores, fisica, puntaje
ni la formula de evaluacion para aprobar un feedback. El contrato versionado
impide reutilizar como actuales las mediciones previas a la migracion.
El controlador esta en projects/Arcade_IA/tools/ai/feedback.py.

```ini
feedback_enabled = true
feedback_steps = 250000
feedback_episodes = 24
feedback_rounds = 3
feedback_step = 0.10
feedback_min = 0.5
feedback_max = 3.0
feedback_trials = 18
feedback_hours = 1
```

1. Calibracion: mide el punto de partida en tres rondas de 24 partidas normales,
   sin exploracion, antes de aprender el primer bloque. Despues modifica un solo
   multiplicador un 10 % y entrena 250000 transiciones antes de comparar. Las semillas
   300000, 310000 y 320000 son propias del ajuste; validacion y holdout siguen
   separados. Los multiplicadores permanecen entre .5 y 3 y conservan el signo
   de los premios/castigos. Los grupos son pared, impacto, muerte, destruccion,
   curacion, esquiva, municion vacia, disparos y objetivo/ayudas del ejercicio.
2. Si mejora la utilidad media emparejada por encima de 1.96 errores estandar,
   conservo los nuevos pesos/objetivo y coeficientes y paso al siguiente factor.
   Exijo como minimo 95 % del puntaje y vida anteriores, como maximo dos puntos
   porcentuales adicionales de bloqueo y cinco de mortalidad. Si no cumple,
   recupero la politica aceptada y pruebo la direccion contraria. Tras dos
   rechazos reduzco solo el paso de ese factor y paso al siguiente. Cada factor
   comienza con 10 %, aunque otros hayan fallado; su siguiente visita afina su
   propio paso. La cobertura indica cuantos factores se probaron. Esto es una busqueda
   heuristica: el aprendizaje del bloque tambien influye, no prueba causalidad.
3. Al completar 18 pruebas o una hora activa de calibracion, al siguiente punto
   seguro, fijo el mejor conjunto aceptado y comienzo entrenamiento final desde
   esa politica. Una prueba inconclusa no sustituye a la aceptada. Con time_hours=8,
   ambas fases comparten las ocho horas; la fase final usa el resto. No se reinicia
   la calibracion inicial al reanudar la fase final. Los ajustes posteriores
   pertenecen al controlador adaptativo descrito abajo. feedback_hours=0 quita
   solo el limite horario de calibracion; sigue vigente el limite de pruebas.

Cada cambio de coeficientes o recuperacion de politica vacia replay porque sus
recompensas escalares pertenecen al perfil anterior. Se conserva la politica
aceptada; los contadores de muestras, episodios y actualizaciones no retroceden,
pues cuentan trabajo realizado incluso en pruebas descartadas. Tras recuperar
pesos se invalidan las mediciones de la politica descartada y se remiden habilidades.
Al terminar la calibracion no vuelve a cambiar el feedback durante el aprendizaje
final. La validacion sigue ejecutandose y BEST se selecciona solo en esa fase.

LAST guarda fase, coeficientes, referencia, prueba pendiente y politica aceptada.
Ctrl+C conserva todo eso para continuar. FEEDBACK.jsonl registra los intentos;
FEEDBACK_BEST.json exporta el perfil elegido y su medicion de referencia. El uso
automatico al reanudar lee LAST, que incluye ese mismo perfil, no requiere copiar
valores a mano. Si no se completo ninguna comparacion, conserva el feedback base
y lo indica. El mejor es el mejor de los probados, no un optimo garantizado.
feedback_enabled=false fija el ultimo perfil aceptado y omite nuevas busquedas;
si habia una prueba pendiente, recupera su politica aceptada. Los parametros
se leen de LAST al reanudar: los valores del INI inicializan solamente
busquedas nuevas. Cambiar defaults no elimina una calibracion ni su avance.

La primera migracion lessons4 eliminaba el feedback de lessons3. Si ese arranque
ya ocurrio y LAST sigue calibrando, el siguiente inicio consulta el LAST del
respaldo registrado en migration.backup. Si alli habia fase final, respalda el
estado actual, descarta solo su prueba inconclusa, conserva la politica aceptada
actual y recupera los coeficientes/fase/contadores de la calibracion terminada.
Marca feedback_preserved en LAST para hacerlo una sola vez. Si la busqueda nueva
ya termino, no retrocede su resultado. La reparacion se hace al iniciar bajo
el bloqueo del aprendiz; no modifica archivos de un proceso en ejecucion.
El mensaje inicial indica fase reanudada y pruebas/tiempo activo conservados.
El formato anterior no tenia conteo por factor: se indica como historico no
registrado. FEEDBACK_BEST separa quality actual de historical_quality anterior;
conservar los coeficientes no aprueba automaticamente una politica nueva.

Los numeros durante calibracion corresponden a pruebas. No hay promocion de
BEST ni despliegue desde esa fase. La aprobacion final sigue exigiendo todas las
habilidades y holdout con criterios fijos. Calibrar consume tiempo de evaluacion;
no se ha medido una mejora de pilotaje ni de velocidad con esta implementacion.

## Adaptacion continua al detectar estancamiento

Despues de la calibracion inicial, el controlador adaptive format1 vigila las
evaluaciones normales cada evaluate_every (500000 decisiones). Los pesos siguen
aprendiendo por SGD; el controlador modifica la practica y prueba configuraciones,
sin tocar sensores, fisica, objetivos de evaluacion ni lector DOS. Los checkpoints
lessons5 existentes se reanudan con sus pesos y feedback, sin migrarlos ni borrarlos.

```ini
adaptive_enabled = true
adaptive_patience = 3
adaptive_cooldown_steps = 1500000
adaptive_steps = 250000
adaptive_episodes = 32
adaptive_trials = 96
adaptive_step = 0.10
adaptive_hours = 1.2
adaptive_time_fraction = 0.15
```

Primero registra una referencia. Tres mediciones sin avance y al menos 1500000
decisiones desde la intervencion anterior refuerzan la habilidad mas debil: suma
.75 a su peso de practica, hasta 3, sin quitar la cuota base de las otras ni la
de partidas normales. Si persiste el estancamiento durante otro bloque de espera,
programa una comparacion. El refuerzo disminuye cuando se mide progreso.

Cada comparacion guarda la base completa y entrena dos ramas desde los mismos
pesos/objetivo, RNG, escenas, replay, curriculum, exploracion y credito de SGD.
Control usa la configuracion elegida; candidato cambia solo la tasa o un factor
de feedback un 10%, con limites originales. Si cambia una recompensa, ambas ramas
inician con replay vacio para no favorecer al control con experiencias anteriores.
Cada rama entrena adaptive_steps, redondeados al lote de entornos. Una de cada tres
propuestas ajusta tasa; las demas exploran factores relacionados con la habilidad
mas debil. feedback_enabled=false limita las propuestas a tasa y cancela una
comparacion de feedback pendiente, conservando su base.

Se miden base/control/candidato sin exploracion: 32 partidas normales y 32 por
habilidad en cada caso. Los bancos rotan entre 96 grupos: normales desde
400000+grupo*512 y habilidades desde 600000+grupo*512+habilidad*60000. No usan
semillas de calibracion inicial, validacion normal, habilidades normales ni
holdout. Las diferencias por episodio se comparan con 1.96 errores estandar;
es una regla heuristica, no una garantia estadistica tras multiples intentos.

El candidato debe mejorar frente al control, conservar >=80% en cada habilidad
dominada al comenzar y no retroceder en el rango de habilidades. Frente a base y
control, puntos y vida no pueden caer mas del 10%, muertes no aumentan mas de cinco
puntos porcentuales y bloqueo no supera max(25%, referencia+2 puntos porcentuales).
Si el rango de habilidades es igual, la utilidad tampoco puede disminuir.
Solo una mejora emparejada de habilidad o utilidad permite adoptar el cambio.
Si el candidato falla, se conserva el control cuando cumple esos limites frente
a base; si tampoco es seguro, permanece la base. Adoptar una rama incorpora su
replay, escenas y RNG; un feedback nuevo invalida el ancla SKILLS anterior y exige
medir y confirmar otra. Las mediciones de ajuste no sustituyen validacion/holdout.

El presupuesto por ejecucion es el menor entre adaptive_hours y
adaptive_time_fraction del limite horario. El INI para esta tanda de ocho horas
admite hasta 72 minutos (15% del total) y 96 comparaciones. En modo manual/steps
rige solo adaptive_hours. adaptive_trials limita las comparaciones por ejecucion,
contando una pendiente al reanudar. Al agotar presupuesto se conserva un control
seguro ya medido o la base y continua el entrenamiento principal. No se inician
comparaciones con un objetivo positivo de episodios ni si los steps disponibles
no alcanzan para una rama; un limite nuevo insuficiente cancela la pendiente.

Ctrl+C, STOP o vencimiento horario guardan LAST y la rama parcial. Al reanudar,
se completa primero la comparacion; una medicion interrumpida se repite completa.
Una prueba parcial conserva sus parametros; entre pruebas se aplican los del INI.
adaptive_enabled=false impide nuevas comparaciones, pero completa una pendiente.
El paso entre decision y adopcion queda registrado en LAST: un cierre en ese punto
no declara aplicado un cambio cuyos pesos aun no se hayan incorporado.

STATUS y el panel muestran fase, estancamiento, cambios, propuesta y steps de rama.
ADAPTIVE.jsonl registra intervenciones y las tres mediciones; LAST conserva todo
el controlador. ADAPT-{id}-{base|control|candidate}.npz conserva ramas pendientes;
se retiran despues de confirmar la seleccion en LAST para no acumular cientos de
megabytes por tanda. El informe separa transiciones de comparaciones y las que
se incorporaron a la trayectoria principal: estas ultimas tambien estan dentro
del contador principal y no se suman dos veces. No se ha ejecutado ni probado
este controlador; su mejora real debe comprobarse en las tandas del usuario.

## Evaluacion y modelo del juego

Cada 500000 transiciones se miden 32 partidas normales y 16 por habilidad.
Durante calibracion tambien se miden despues de cada bloque de feedback.
Las semillas de entrenamiento, validacion, ejercicios y holdout estan separadas.
El registro incluye impactos, vidas, rocas, puntos, fraccion de tiempo bloqueado
y cerca de bordes, inversiones, cambios de movimiento, uso de cada tecla y
distribucion de las 32 mascaras, fraccion de controles opuestos y tasa efectiva.
Las 32 posiciones permiten comparar historicos; la nueva exploracion usa 18.
Estar cerca de un borde se mide, sin castigarlo
automaticamente cuando es una maniobra valida.

La seleccion compara utilidad emparejada y supervivencia. Utilidad por partida:
rocas + .2*segundos - 5*muere - .5*impactos - .2*segundos_bloqueado.
Se requiere mejora mayor que 1.96 errores estandar de diferencias, o 25 % menos
inversiones sin perder mas de 5 % de utilidad. Se tolera como maximo 5 % menos
supervivencia. Una mejora significativa de utilidad admite bloqueo hasta el
mayor entre 25 % y el bloqueo anterior mas dos puntos porcentuales; una mejora
solo de estabilidad mantiene el margen de dos puntos. Ser elegible exige siempre
bloqueo <=25 %, mejor utilidad que todas las referencias y al menos 90 % de su
supervivencia. Se priorizan candidatos elegibles y con habilidades confirmadas,
sin reemplazar uno completo aprobado por otro incompleto. Esta regla practica
no garantiza generalizacion. Doce evaluaciones sin mejora despues de confirmar
las habilidades detienen solo las tandas con limite positivo de steps/episodios.

BEST conserva el candidato de juego. SKILLS.npz es un ancla independiente para
seguir aprendiendo: exige paredes >=80 % y dos mediciones consecutivas mejores
que el ancla anterior. Ordena por la habilidad mas debil, cantidad con >=80 % y
media de las cuatro; con igual rango acepta mejora de calidad emparejada. Admite
solo candidatos que mantienen >=80 % en cada habilidad que el ancla ya dominaba.
Exige vida >=75 % de BEST, utilidad no inferior a BEST menos max(2,40 % de su valor
absoluto) y bloqueo <=35 %. Son limites de entrenamiento; desplegar sigue
exigiendo todos los criterios normales y holdout. Sin paredes dominadas no
se crea SKILLS ni se vuelve al BEST inmovil por perder puntaje.

En la fase final se detecta regresion frente a SKILLS con diferencias emparejadas:
perdida de utilidad mayor que 1.96 errores estandar, .5 y 25 % de la utilidad de
referencia, junto con puntos inferiores al 80 %, vida inferior al 90 %, bloqueo
superior en ocho puntos porcentuales o mas de 10 % de controles contradictorios.
Se tolera esa caida mientras mejora el rango de habilidades dentro de los
limites de entrenamiento. Tambien detecta perder mas de 25 puntos porcentuales
de una habilidad que el ancla dominaba. Tres mediciones consecutivas de regresion
(recovery_patience) recuperan pesos/objetivo de SKILLS del contrato/feedback
actuales, vacian replay y reinician escenas y confirmaciones. Conservan los
hitos alcanzados y contadores/progreso/RNG. Solo una regresion de juego reduce
la tasa a la mitad, hasta recovery_min_rate=.0005; perder habilidades no reduce
automaticamente la tasa necesaria para aprenderlas. Una medicion sin regresion
reinicia la cuenta de caidas.
LAST conserva tasa efectiva, contador y ultimo evento; RECOVERY.jsonl registra
la evidencia. Tras recuperar pesos se invalidan las metricas de la red rechazada.
No garantiza progreso: es una proteccion ante degradaciones grandes sostenidas.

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
El panel tambien se limita al alto disponible, reservando una fila para el
cursor. Prioriza tiempo restante, step y feedback; los detalles que no caben
siguen disponibles en stdout.log y STATUS.json. Conserva los colores del panel
sin introducirlos en el registro.

El feedback muestra coeficientes elegidos y pruebas aceptadas/rechazadas. Si
la calibracion sigue pendiente, muestra el factor probado, valor anterior/nuevo,
steps del bloque restantes y tiempo de calibracion, si tiene limite. Si ya
termino, indica feedback elegido guardado; reanudar no reinicia la calibracion.

- Step: decisiones individuales de esta ejecucion / objetivo y porcentaje.
- Total historico: decisiones y episodios acumulados, incluidas tandas anteriores.
- Velocidad, replay, exploracion, fase del aprendizaje y ultima evaluacion medida.
- Estado: entrenando, evaluando la red, evaluando habilidades o guardando.

Con --episodes N se muestran los steps realizados y el avance N de episodios;
con --episodes 0 se indica sin limite y no se inventa un porcentaje. Con steps=0
y time_hours positivo, el porcentaje corresponde al tiempo y se muestran horas,
minutos y segundos restantes; ambos limites a cero indican parada manual. Cada lote
contiene varias decisiones: el contador puede superar ligeramente el objetivo
al completar el ultimo lote. Durante una evaluacion los steps no avanzan.

stdout.log conserva texto normal aproximadamente cada cinco segundos y en los
cambios de estado, sin codigos de redibujado. En segundo plano o con stdout
redirigido se usa tambien texto normal. STATUS.json y --status incluyen
steps_completed, steps_target, episodes_this_run, episodes_target,
progress_percent, phase, mode, time_limit_seconds, elapsed_seconds y
time_remaining_seconds. Durante evaluaciones tambien se comprueba la parada y
se actualiza la cuenta regresiva una vez por segundo. El nuevo panel aparece al iniciar la siguiente
ejecucion del entrenador; un proceso ya abierto mantiene el codigo que cargo.
Tras guardar el aprendizaje y escribir el informe aparece una ultima linea
NAVIA FINALIZADO, con el motivo de parada y la ruta de LAST.npz. El estado
finished en STATUS.json confirma finalizacion normal; stopped indica una parada
solicitada. La finalizacion no implica que la red este aprobada para ARCADE:
el informe conserva por separado ese resultado.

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
- RECOVERY.jsonl registra recuperaciones; LAST/STATUS incluyen tasa efectiva y contador.
- BEST.npz y BEST.PREV.npz conservan el mejor y el anterior.
- SKILLS.npz conserva el progreso de habilidades y es la unica fuente de recuperacion.
- CANDIDATE.Q y BEST.Q son exportaciones; no seleccionan por si solas el juego.
- INITIAL.Q conserva la referencia DOS anterior, importada o seleccionada al iniciar.
- STATUS.json y METRICS.jsonl muestran rendimiento, habilidades y calidad.
- RESULTADO.LOG y RESULTADO.json conservan el resumen de la ultima tanda;
  --status tambien incluye ese resultado al terminar.
- HOLDOUT-*.json conserva la evidencia de despliegue por checksum.
- FEEDBACK.jsonl conserva las decisiones de calibracion; FEEDBACK_BEST.json el
  conjunto elegido, tambien guardado en LAST para la fase final y reanudaciones.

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

No se ejecutaron pruebas, evaluaciones ni entrenamiento de lessons5. Se revisaron
fuentes, configuracion y checkpoints, y se
actualizaron/verificaron mapa y submapas. La siguiente tanda debe medir su efecto
real; las mejoras de puntaje, estabilidad y velocidad aun no estan demostradas.
