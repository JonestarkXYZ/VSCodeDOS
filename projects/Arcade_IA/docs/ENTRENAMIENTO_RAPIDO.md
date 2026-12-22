# NAVIA R/v15: proximidad y continuaci?n de P14

El perfil habitual ahora es [native15] en config/navia.ini, con 51 entradas:
conserva las 48 de P14 y a?ade X/Y/Z relativos del asteroide m?s pr?ximo que
intersecta una esfera de radio 3 * 11. Es un detector, no una colisi?n nueva.
Su gu?a e incentivo ense?an separaci?n X/Z debida al movimiento de la nave.

Elegir **Continuar una IA guardada** aprovecha la ?ltima pol?tica. Al ampliar
P14, los pesos nuevos empiezan en cero y se conserva el resto; replay y m?tricas
se renuevan. Las siguientes continuaciones recuperan R15 completo. No hace falta
comenzar desde cero. `--native-v14` conserva P14 y su carpeta anterior; los otros
perfiles siguen accesibles con sus flags. Nueve horas y Ctrl+C/--stop se mantienen.

Detalle, l?mites y comprobaciones: projects/Arcade_IA/docs/PROXIMIDAD_IA.md.

---

# NAVIA P/v14 anterior: --native-v14

El flujo anterior usa [native14] de config/navia.ini y logs/ai/native14.
W/A/S/D controlan X/Z, Y es profundidad. Son 17 rayos 3D de alcance 360,
48 entradas y seis controles (incluido G). No se convierten pesos de N/M/L.
Para estrenarlo, ejecutar NAVIA y elegir **Desde cero**. El INI conserva nueve
horas con steps=0. Ctrl+C o --stop guarda pesos, replay, escenas y curriculum.

Se alternan partidas mixtas y ejercicios de borde circular, evasi?n, punter?a
X/Z y recogida de vidas. Cada evaluate_every muestras se eval?an puntuaci?n,
vida, impactos, escudo, tiempo en borde y distribuci?n de acciones sin
exploraci?n, y se ajusta el reparto de ejercicios por d?ficit. Los feedback son
fijos: P no hereda calibraciones ni b?squedas costosas del modo anterior.
La terminal muestra step y tiempo restante; REPORT.txt/REPORT.json indican
el step de la ?ltima evaluaci?n. Un m?ximo observado en episodios de 60 s
no garantiza el puntaje de otra partida.

La ?ltima tanda se publica en MODELS por fecha y hora y queda seleccionada
si auto_deploy=true. ARCADE muestra IA (VUELO 3D) al cargar P. Las redes N/M/L
siguen disponibles como IA cl?sica; la pausa rechaza mezclar reglas incompatibles.
No hay observador visual P en vivo: F3/F6 del juego muestran sus sensores.

Entrada directa desde la ra?z (usa el Python local):

```powershell
.\environments\windows\venv\Scripts\python.exe -I -B projects/Arcade_IA/tools/ai/train.py --new
```

`--resume` contin?a P; `--status`, `--stop`, `--evaluate 16` y `--skills`
consultan/controlan P. `--native-v13`, `--native-v12`, `--native-v11` y
`--native-v9` eligen los entrenadores anteriores en sus carpetas separadas.

Detalle del contrato: projects/Arcade_IA/docs/VUELO_3D_IA.md.

---

# NAVIA N/v13 anterior: --native-v13

## Perfil actual: siete rayos y movimiento horizontal

El flujo anterior usa [native13] de config/navia.ini y logs/ai/native13.
Conserva nueve horas, steps=0, 128 simulaciones y una sola red central.
La terminal pregunta desde cero o continuar; --new elige pesos y memoria nuevos.
N no convierte pesos ni replay de M/L: para estrenar este contrato elegir desde cero.
Solo se ofrecen para continuar redes compatibles; --native-v12 y --native-v11
permiten seguir las anteriores en sus carpetas originales.

Los siete rayos de alcance 180 son: diagonal izquierda, central, diagonal derecha,
lateral izquierda, lateral derecha y dos frontales desde las alas. Los tres
frontales son paralelos +Z; las alas nacen en X=+/-14.56, Z=-9.36 respecto al centro.
No hay rayos posteriores. Todos usan interseccion exacta con esfera de radio
objeto+radio_nave (11), sin el margen adicional de ocho ni abanicos de M/L.
Esto anticipa el volumen de la nave: un rayo puede tocar la envolvente de
colision sin cruzar la malla dibujada. No se modifica la colision fisica real.

N usa 19 entradas: siete parejas distancia/tipo (0..13), posicion/municion (14..18).
NAVNN11/version 13 conserva cinco salidas reservadas por compatibilidad del lector,
pero W/S estan fijas negativas. Solo admite reposo, izquierda y derecha, con/sin
disparo: mascaras 0/2/8/16/18/24. Exploracion, replay, simulador y DOS cumplen
el mismo contrato; Z inicial es cero como ARCADE. Persona y modelos anteriores
mantienen su control original. Paredes se practica solo en X; punteria y vida
usan guias de alineacion durante aprendizaje, nunca reglas de pilotaje en juego.

## Aprendizaje estable, sin busqueda costosa

En N, feedback_enabled=false conserva factores base 1.0 sin calibracion inicial.
adaptive_enabled=true conserva el repaso por deficit; adaptive_probes=false
impide abrir ramas de comparacion o cambiar tasas/feedback. No se eliminan
los modulos anteriores ni se alteran los perfiles L/M guardados.
La tasa inicial y minima es .003. Cada 500000 transiciones se evalua sin
exploracion: 32 partidas normales y 64 por habilidad. El coste de aumentar
las muestras de habilidades queda dentro del plazo total de nueve horas.

Perder una habilidad aislada refuerza su repaso, sin restaurar pesos. Una
restauracion requiere regresion significativa del juego durante seis mediciones,
con diez millones de transiciones entre restauraciones y maximo dos por ancla.
No divide la tasa. La evidencia, los limites consumidos, el replay y el contador
se conservan en LAST. Se refuerza la recogida de vida con progreso horizontal,
independiente de la distancia que todavia falte en Z.

## F3 y uso

Recompilar ARCADE para incorporar el lector N y el diagnostico actualizado.
F3 muestra siete rayos en N o en la previa sin politica. El cian identifica
el rayo contra la hitbox real; amarillo punteado/cruz identifica la prediccion.
Rojo se reserva al contacto fisico actual. F6 deja solo sensores e hitboxes.
La esfera gris adicional es la envolvente objeto+nave usada para la deteccion.
En M/L, el eje de cada sector es gris y la deteccion coloreada apunta al objeto
real: un centro marcado ya no se presenta como un rayo fino. Los abanicos y
las alas punteadas de modelos anteriores conservan su significado.

Desde la raiz, iniciar cuando se quiera (estos comandos no se ejecutaron):

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/ai/train.py --new --steps 0
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/ai/train.py --status
```

El selector ARCADE conserva nombres por fecha y hora. Los checkpoints y resultados
M de la tanda anterior permanecen intactos. La revision inicial N fue estatica.
La revision geometrica siguiente compila ARCADE y contrasta escenas/capturas DOS,
sin entrenar. El laboratorio y las medidas reproducibles estan en
[DEPURACION_GEOMETRIA.md](DEPURACION_GEOMETRIA.md). La calidad de N sigue pendiente.

## Referencia de M/v12 conservada (--native-v12)

La seccion siguiente describe el perfil anterior: sus cifras, configuracion,
transferencia L y calibracion corresponden a M, no al N habitual descrito arriba.


## Elegir como empezar: nueve horas

Antes de entrenar, la terminal ofrece 1) continuar una IA guardada, 2) desde
cero (Enter elige 2). start_mode=ask en [native12] controla esta pregunta.
Despues imprime el modo elegido y su origen antes de aprender. --new inicia
pesos, memoria y calibracion nuevos; --resume continua el estado completo de
la carpeta actual o la IA mas reciente del catalogo, sin preguntar.
Sin terminal interactiva se exige una eleccion explicita con esos argumentos.
--import-model y --resume-from tambien son elecciones explicitas.

Al elegir otra fecha, un NPZ disponible conserva pesos/feedback, pero empieza
memoria, escenas y referencias nuevas; un Q conserva solo sus pesos y contadores.
Una L elegida se convierte explicitamente a M; nunca se transfiere por detectar
automaticamente native11. Empezar desde cero con un LAST existente respalda su
estado antes de reiniciarlo. BEST/SKILLS siguen siendo anclas internas, no nombres
de IAs distintas en el catalogo.

La tarea con --native-v12 usa [native12], steps=0 y time_hours=9. Calibracion, aprendizaje,
evaluaciones y ajustes entran dentro del plazo. adaptive_hours=1.35 limita las
comparaciones a 81 minutos, como maximo el 15% de la tanda. El usuario iniciara
la ejecucion; esta revision no la lanza.

Se conservo la ultima IA de 2026-12-21 09:10:29 en
logs/backups/IA-2026-12-21_09-10-29, con LAST.npz, exportacion e informes y hashes
en MANIFEST.json. La eliminacion automatica de otras IAs fue bloqueada por la
revision de herramientas: no se afirma que hayan sido borradas. El catalogo conserva el respaldo y las tandas posteriores. ELIMINAR_ANTERIORES.ps1, en ese respaldo,
permite ejecutar manualmente la lista registrada; valida el respaldo y conserva
archivos que hayan cambiado desde el inventario. No borra directorios ni el
modelo nuevo. Su sintaxis se reviso, pero no se ejecuto. Los registros y las
capturas se conservan; LIMPIEZA_ARCHIVOS.json identifica las copias antiguas.

## Tres frentes y diagnostico F3

El flujo --native-v12 usa [native12] en config/navia.ini, nueve horas y la
carpeta logs/ai/native12. M/v12 conserva los ocho sectores L y agrega dos rayos
paralelos hacia +Z desde las puntas nominales de las alas. El frente tiene tres
origenes: centro y alas x=+/-14.56, z=-9.36 respecto al centro; nave.obj usa
x=+/-2.8,z=-1.8 con escala 5.2. El banking de la malla es visual y no gira
estas sondas ni las colisiones esfericas.

Los sectores mantienen cobertura de 360 grados y alcance 180. Las sondas de
alas intersectan esferas de radio objeto+radio_nave+8 unidades; no consultan
solo el centro del obstaculo. M conserva las parejas de los ocho sectores en
entradas 0..15, agrega las parejas de alas izquierda/derecha en 16..19 y mueve
las cinco entradas de posicion/municion a 20..24. Son 25 entradas y cinco teclas,
cabecera NAVNN10/version 12, M*.Q. L/v11 y K/v10 conservan su contrato anterior.

Solo al elegir continuar una L, transfiere explicitamente politica y feedback.
Las columnas de
alas se inicializan en cero; se conservan sectores/posiciones, capas restantes,
RNG y contadores historicos. Los sensores nuevos necesitan entrenamiento.
No convierte replay ni escenas ni aprueba mediciones antiguas: crea referencias
y habilidades nuevas, y guarda INITIAL.Q como copia L. Una calibracion terminada
no se repite; una parcial conserva su estado y remide la referencia compatible.
El respaldo L permanece intacto. Al elegir desde cero empieza una M nueva,
independientemente de que existan IAs guardadas.

La variante --native-v12 usa M. --native-v11 selecciona explicitamente native11
y [native11], para seguir trabajando con L. --native-v9 y --legacy conservan
sus variantes; DOS --legacy sigue en L y no intercambia experiencias M por
NAVEXP06. --import-model admite M, o transfiere una L al iniciar una carpeta M.
--status/--stop/--catalog consultan N por defecto; anadir --native-v12 para M o --native-v11 para L.
No cambiar --folder para reetiquetar un checkpoint L como M.

En ARCADE, recompilar con Ctrl+Shift+B y pulsar F3 durante partida o pausa:
alterna diagnostico, apagado al iniciar. NAVDBG.H dibuja las esferas reales de
colision (nave de radio 11, rocas, balas y pickup), limites de movimiento y los
sensores de la politica cargada. Rojo indica deteccion, verde libre, verde claro
vida, cian sondas de alas libres y gris los bordes de sectores. Cruces blancas
marcan origenes. El centro de un sector no es un rayo fino; por eso se muestran
sus dos bordes. La deteccion incluye el margen conservador; las esferas de
colision dibujadas no lo incluyen. Las alas visuales sobresalen de la esfera
fisica existente; esta revision no cambia colisiones ni recompensa.

Una L cargada muestra sus ocho sensores; elegir una M entrenada muestra diez.
Con una red anterior, tambien dibuja las alas propuestas en cian punteado,
rotuladas como previa M: permite inspeccionarlas antes de entrenar y no se
presentan como entradas utilizadas por L.
Sin politica disponible, F3 identifica ahora una previsualizacion N. Alternarlo no
cambia pesos, acciones ni RNG; solo tiene coste de dibujo cuando esta activo.
El catalogo muestra solo fecha y hora, sin etiquetas de calidad. Esta revision tiene solo
revision estatica, sin compilacion DOS, pruebas, evaluacion ni entrenamiento.

## Base L/v11 conservada

El detalle siguiente documenta la base L y sus ejercicios, compartidos por M.
Sus referencias a native11 y [native11] corresponden a --native-v11.

El flujo habitual entrena en Python/NumPy: un aprendiz central procesa 128
simulaciones numericas por lotes. No abre DOSBox, selector ni observador grafico.
Los actores DOS y sus ventanas no intervienen. El juego ARCADE conserva su
ejecucion y selector habituales. Plan: projects/Arcade_IA/docs/PLAN_NAVIA_RAPIDO.md.

La ultima tanda lessons5 completo ocho horas y 455991424 pasos principales nuevos,
a unos 15833 pasos/s de tiempo total. Sus 936 mediciones mantuvieron paredes y
punteria al 100%, recuperacion al 6.25% y esquiva casi siempre al 25%. Hubo 39
recuperaciones y ninguna promocion de BEST. No se aprobo ni desplego.
El contrato actual lessons6 corrige encuentros y guias, rota las habilidades
debiles y amplia la busqueda adaptativa. Esta revision no se ha entrenado ni probado.

## Arranque

Presentacion de terminal: aplicar colores ANSI al panel de progreso existente,
con titulo y rendimiento en cian, avance y aciertos en verde, tiempos y ancla
en amarillo, y fases en magenta. Recortar las filas antes de colorearlas y
restablecer el color en cada fila. Conservar el texto de los registros y la
salida sin colores cuando la terminal no admita ANSI. Los colores no intervienen
en el aprendizaje.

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
Antes de aprender, lessons6 proyecta las salidas opuestas de la politica nueva;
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
final_evaluation_seconds=30 reserva el cierre para medir el estado final de LAST
con los mismos 32 encuentros normales y 16 por habilidad. Si completa antes,
cierra hasta 30 segundos antes del plazo; si no alcanza, interrumpe la medicion,
guarda y conserva la etiqueta de evaluacion anterior. No agrega holdout fuera
del presupuesto. En tandas cortas la reserva nunca supera el 5% de su duracion.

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

wall_guidance=.25 agrega una perdida auxiliar a las muestras de paredes del lote.
El objetivo sale de las entradas de posicion que ya observa la red: x=-108*i16,
z=60*(i18+1)-20. En x>92 se ensena izquierda, x<-92 derecha, z>84 atras y z<-4
adelante. Solo se supervisa el eje que necesita recuperar margen; no ensena
reposo constante en el resto de las muestras. Ese eje tiene objetivo +.25 para
el sentido necesario y -.25 para el opuesto.
Esto ajusta pesos durante fit y conserva TD. No sustituye la accion del agente,
no agrega sensores y no existe un piloto automatico al evaluar o jugar.
STATUS separa wall_guidance_loss de la perdida TD; ninguna demuestra calidad por si sola.
dodge_guidance=.25 ensena a alejarse lateralmente de una roca indestructible
frontal observada; recovery_guidance=.25 ensena a alinearse horizontalmente con
una vida observada, dejando que se acerque. Ambas usan distancia/tipo por sector
y posicion de la nave de las mismas 21 entradas, nunca posiciones ocultas ni
salud no observada. Solo actuan en replay de su ejercicio; no en ARCADE ni al evaluar.

| Fase | Encuentro y objetivo |
| --- | --- |
| Paredes | Empezar junto a una pared o esquina variable y recuperar 16 unidades de margen |
| Esquiva | Roca indestructible alineada, pasar sin impacto y registrar esquiva real; disparar no resuelve el ejercicio |
| Punteria | Roja o amarilla cercana, una bala inicial y destruir el objetivo |
| Recuperacion | Pocas vidas, pickup desplazado 35..60 unidades lateralmente; alinearse y conseguir curacion efectiva |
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
esperar quieto hasta el limite ya no ofrece retorno cero. En lessons6, los
multiplicadores de feedback descritos mas abajo se aplican solo al entrenar.

Al reanudar lessons1..5, copia checkpoints, informes, SKILLS, ramas y feedback a
native11/archive/*-before-lessons6-observable. Conserva pesos/objetivo, progreso de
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
actual. BEST activo se sustituye solo con nuevas mediciones de lessons6;
el lector de despliegue rechaza entretanto su contrato anterior. No cambia el
modelo seleccionado en ARCADE ni escribe sobre L*.Q al migrar. Tambien invalida
referencia/prueba adaptativa y refuerzos antiguos, conservando los contadores
historicos y su respaldo: las escenas nuevas no son comparables a las anteriores.

Las recompensas base antes de aplicar los multiplicadores son: dano -2, curacion efectiva
+1, muerte -5, pared bloqueada -.10 por segundo, vaciado sin recuperar tres
balas -.25 tras dos segundos, esquiva real +.05 y roca +.02. Cada diez rocas
dan +2 de recompensa de entrenamiento. El puntaje visible sube cien por roca,
como ARCADE, para que aumente la dificultad con las mismas unidades del juego;
el viejo NAVIA DOS subia cien cada diez. Disparo +.0001 y disparo sin oportunidad -.02.
El limite de episodio es terminal, igual que el entrenador L/v11 DOS.

La exploracion normal baja por transiciones nuevas de 35 % a 3 % en 500000
decisiones. Los ejercicios tienen un suelo lesson_exploration=.25 para seguir
descubriendo acciones despues de una tanda larga. Importar un contador DOS alto
no salta la etapa inicial de exploracion.
Evaluar y jugar usan cero exploracion: observar acciones de entrenamiento no
permite juzgar por si solo la politica determinista.

## Primero calibracion de feedback, despues entrenamiento final

El flujo lessons6 usa dos fases automaticas. No cambia sensores, fisica, puntaje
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
Al terminar la calibracion conserva el feedback, salvo mejoras aceptadas por el
controlador adaptativo. La validacion sigue y BEST se selecciona solo en fase final.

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

Despues de la calibracion inicial, el controlador adaptive format2 vigila las
evaluaciones normales cada evaluate_every (500000 decisiones). Los pesos siguen
aprendiendo por SGD; el controlador modifica la practica y prueba configuraciones,
sin tocar sensores, fisica, objetivos de evaluacion ni lector DOS. Los checkpoints
lessons5 existentes pasan una vez a lessons6 con respaldo, pesos y feedback conservados.

```ini
adaptive_enabled = true
adaptive_patience = 3
adaptive_cooldown_steps = 1500000
adaptive_steps = 500000
adaptive_episodes = 32
adaptive_trials = 96
adaptive_step = 0.20
adaptive_hours = 1.2
adaptive_time_fraction = 0.15
```

Primero registra una referencia. Tres mediciones sin avance y al menos 1500000
decisiones desde la intervencion anterior refuerzan una habilidad debil: suma
.75 a su peso de practica, hasta 3, sin quitar la cuota base de las otras ni la
de partidas normales. Si persiste el estancamiento durante otro bloque de espera,
programa una comparacion. Rota entre deficits para no insistir siempre en
recuperacion y omitir esquiva. Los refuerzos anteriores decaen al rotar y al
medir progreso real; registrar una referencia nueva no los borra. Mientras
falten habilidades, una fluctuacion de puntos sin mejora de habilidad no
reinicia la deteccion de estancamiento.

Cada comparacion guarda la base completa y entrena dos ramas desde los mismos
pesos/objetivo, RNG, escenas, replay, curriculum, exploracion y credito de SGD.
Control usa la configuracion elegida; candidato cambia solo la tasa o un factor
de feedback un 20% inicial, con limites originales. Tras rechazos repetidos puede
ampliarlo hasta 50%. Las tasas exploran multiplicadores x2, x.5, x4, x.25,
x1.5 y x.75, limitados a .0005..005, en lugar de repetir siempre x1.1.
Si cambia una recompensa, ambas ramas
inician con replay vacio para no favorecer al control con experiencias anteriores.
Cada rama entrena adaptive_steps, redondeados al lote de entornos; tras cuatro
rechazos seguidos duplica el bloque y tras ocho lo cuadruplica (maximo 10000000).
Una de cada tres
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
Mientras falten habilidades exige mejora emparejada de habilidad. La utilidad
sola permite adoptar un cambio cuando el control ya domina las cuatro.
Si el candidato falla, se conserva el control cuando cumple esos limites frente
a base; si tampoco es seguro, permanece la base. Adoptar una rama incorpora su
replay, escenas y RNG; un feedback nuevo invalida el ancla SKILLS anterior y exige
medir y confirmar otra. Las mediciones de ajuste no sustituyen validacion/holdout.

El presupuesto por ejecucion es el menor entre adaptive_hours y
adaptive_time_fraction del limite horario. El INI para esta tanda de ocho horas
admite hasta 72 minutos (15% del total) y 96 comparaciones. En modo manual/steps
rige solo adaptive_hours. adaptive_trials limita las comparaciones por ejecucion,
contando una pendiente al reanudar. Al agotar presupuesto se conserva un control
seguro ya medido o la base y continua el entrenamiento principal. El refuerzo
barato sigue rotando entre deficits aunque ya no haya presupuesto de ramas.
No se inician
comparaciones con un objetivo positivo de episodios ni si los steps disponibles
no alcanzan para una rama; un limite nuevo insuficiente cancela la pendiente.

Ctrl+C, STOP o vencimiento horario guardan LAST y la rama parcial. La reserva
de evaluacion final cierra una comparacion con control seguro o base para medir
LAST antes del plazo. Al reanudar una comparacion aun pendiente,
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
la version corregida de este controlador; su mejora real queda por medir.

## Elegir un entrenamiento en ARCADE

Recompilar/ejecutar projects/Arcade_IA/src/ARCADE.CPP con Ctrl+Shift+B. Ir a
Configuracion > IA > Elegir entrenamiento. Flechas/Enter o clic; cuatro modelos
por pagina. Cada nombre es exclusivamente YYYY-MM-DD HH:MM:SS, hora local del
guardado. No se muestran ULTIMA/BEST/SKILLS/EXP ni clasificaciones de calidad.

model_catalog.py exporta LAST.npz y mantiene una copia por tanda. Durante la
ejecucion actualiza esa copia; las anteriores conservan sus pesos. Los anclajes
internos no se publican como IAs distintas. MODELS.json formato 2 conserva
identidad, fecha, huella y origen; MODELS.IDX muestra hasta 512 entradas recientes.
Los nombres de archivo Nxxxxxxx.Q son internos y compatibles con DOS.

--catalog incorpora solo los respaldos LAST expresamente conservados en
logs/backups/IA-*/LAST.npz y el LAST de la carpeta solicitada. No importa las
anclas ni los viejos directorios archive. --new/--resume no intervienen al exportar:

```powershell
.\tools\windows\run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --catalog
```

La carga valida formato, dimensiones, pesos y checksum antes de cambiar politica.
PLAY.CFG conserva el archivo elegido; si no es valido, ARCADE recurre al modelo
de NET.CFG. Seleccionar otra fecha no modifica pesos ni aprueba su calidad.
Un fallo auxiliar al publicar el catalogo avisa y no cancela el guardado de LAST.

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
