# IA limitada para NEON RAID

## Entrenamiento rapido N/v13

El modo habitual usa [native13], 19 entradas y siete rayos exactos sin traseros.
Solo controla izquierda/derecha y disparo. Las versiones M/L permanecen aisladas
con --native-v12/--native-v11. N requiere empezar desde cero; no reinterpreta pesos.
Conserva evaluaciones, guardado, contador de nueve horas y repaso por deficit.
Desactiva calibracion/ramas costosas y limita recuperaciones por ancla sin bajar tasa.
F3 identifica el objeto responsable y la envolvente de deteccion; los sectores
M/L muestran su deteccion hacia el objeto y su eje gris. Recompilar ARCADE para N.
Detalles en [ENTRENAMIENTO_RAPIDO.md](ENTRENAMIENTO_RAPIDO.md).
No se ejecutaron pruebas, compilacion ni entrenamiento de esta revision.

## Seleccion manual de entrenamientos

ARCADE incorpora Configuracion > IA > Elegir entrenamiento: lista paginada solo
por fecha y hora del guardado. BEST/SKILLS no aparecen como categorias ni nombres.
NAVCAT.H valida L/v11, M/v12 y N/v13
antes de reemplazar la politica; PLAY.CFG conserva la eleccion sin modificar
NET.CFG ni el despliegue aprobado. La fecha identifica una copia, no su calidad. El entrenador
publica el catalogo al guardar; --catalog exporta los checkpoints existentes sin
simular ni entrenar. Uso y limites en ENTRENAMIENTO_RAPIDO.md. Esta incorporacion
no se ha compilado ni probado en DOSBox por indicacion del usuario.

## Plan de sensores, paredes y vidas (2026-12-18)

El usuario eligio asteroides mezclados desde la primera partida. Los ocho
rayos finos actuales dejan huecos angulares; el cast incluye radios pero
no observa la vida. NAVIA tiene una vida, desactiva pickups y no premia curar.
El coste de pared V10 existe (-0.02/s), con exploracion aleatoria aun activa.

Crear L/version 11 sin reinterpretar K/version 10: ocho sectores de 45 grados
con cobertura circular y distancia a la esfera de colision mas margen de
seguridad de 8 unidades; alcance de 180 desde esa superficie. Mantener 21
entradas y cinco teclas. Tipos por sector: libre=-1, amarillo=-0.5, rojo=0,
indestructible=0.5, vida=1. Conservar rayos/formatos anteriores para K/C/B/S.

L entrena desde el principio con mezcla y tres vidas, y carga el pickup real.
Penalizar dano real -2 y muerte -5; recuperar una vida real da +1, sin premio
al tocarla con salud completa. Dano+curacion no permite acumular recompensa.
Insistir hacia el limite cuesta -0.10 por segundo simulado; teclas opuestas
que se cancelan o moverse hacia dentro no cuentan. Separar NAVCOOR7/NAVEXP06
de los lotes anteriores y transportar tambien la vida al observador sin
cambiar los 2114 bytes base de NAVLIVE1. Mantener menus/audio/intro/HUD.

Verificar geometria en todo el circulo, casos laterales pegados al limite,
choques barridos, paredes a todas las velocidades, recogida y dano reales,
aislamiento de versiones, actores y regresiones DOSBox. Estas pruebas no
demuestran que una politica entrenada juegue bien: requiere evaluacion sin
exploracion en semillas reservadas y comparacion con politica aleatoria.

Validacion realizada: 91 pruebas completas con DOSBox habilitado (157.971 s).
La regresion SECTEST adicional comprobo el formulario BGI L (2 ventanas x
3 muestras), los tres paneles y configuracion IA; captura de datos en
`logs/captures/navia-sectors-v11/SECTOR.BMP`. El caso geometrico barre 360
rumbos, rechaza objetos fuera de alcance/altura y verifica tipos separados,
contacto y el antiguo hueco lateral. Pruebas causales verifican dano/curacion,
muerte -7 con impacto final y preferencia Q de salir frente a insistir en pared.
Una experiencia L real cerro y fue reunida sin mezclar K. Se conservan los
modelos existentes; para aplicar los cambios hay que iniciar una L nueva.
Los ejes dibujados por el observador son el centro de cada sector, no toda
su anchura de 45 grados. Esto valida funcionamiento, no calidad de juego.

## Correccion del atajo de experiencias (2026-12-18)

Diagnostico: se comprobaba Shift al consumir Ctrl+N desde la cola BIOS.
Si el usuario ya habia soltado Shift, el formulario no se abria. Corregir
aceptando ASCII 14 sin consultar modificadores actuales: DOS entrega ese
codigo tanto para Ctrl+Shift+N como para Ctrl+N. Anadir F2 como alternativa
visible y avisar si la ventana es un actor o no esta entrenando. Probar
el recorrido por pollAIKeys con Shift ya liberado, ambos campos y F2 en
DOSBox, conservando lanzamiento, recibos y aprendizaje existentes.
La prueba detecto tambien falta de heap near al guardar desde el modal BGI.
Mover las activaciones de la red antigua a memoria far, como los otros
buffers neuronales, y adaptar su copia; conservar calculos y formatos.

Validacion: 89 pruebas correctas con DOSBox habilitado (151.365 s),
compilaciones NAVIA/ARCADE correctas y mapa verificado. El caso de regresion
recorre la cola BIOS con Shift libre, edita ambos campos, comprueba cantidades
y cancelacion mediante F2, y verifica que un actor no publique solicitudes.
Esto no verifica la entrega de la combinacion desde un teclado fisico Windows.

## Plan de sesiones y experiencias (2026-12-18)

Ampliacion solicitada durante la implementacion: cinco salidas independientes
W/A/S/D/Espacio; distancia y tipo por rayo, municion continua, penalizacion
aplazada dos segundos sin recarga completa y coste leve de insistir contra
paredes. Versionar modelos y experiencias para no reinterpretar las acciones
combinadas ni sus observaciones discretas. Conservar la inferencia antigua
para modelos anteriores; el entrenamiento nuevo usara el contrato revisado.

Antes de cambiar codigo: conservar BGI, curriculum, sensores C/version 8,
transacciones y ACK existentes. El inicio normal elegira continuar una red
guardada o empezar de cero; despues pedira muestras (episodios), capas y ancho.
Persistir la configuracion y respaldar modelo, copias, curriculum y metricas
antes de reiniciar. Cancelar no modifica aprendizaje.

Ctrl+Shift+N en el coordinador abrira un formulario DOS de cantidad de
experiencias y muestras por experiencia. El supervisor Windows reservara
todas las sesiones antes de lanzar NAVIA --experience, fijadas a la identidad
del coordinador. Los actores no podran convertirse en aprendices; cerraran
despues de confirmar el ultimo lote. Mantener el aprendiz mientras existan
solicitudes, lanzamientos o colas pendientes.

Contrastar por actor identidad, episodios, decisiones, ultima secuencia y ACK
contra un recibo del aprendiz. Guardar auditoria JSON y resumen legible en la
sesion principal; distinguir lo verificado, incompleto y fallido. El resumen
incluira rendimiento de las partidas propias y remotas, sin atribuir calidad
al mero numero de episodios. Verificar con montajes temporales DOSBox reales,
fallos de lanzamiento, colas pendientes y pruebas de regresion existentes.

Al ejecutar `projects/Arcade_IA/src/NAVIA.CPP` se abre el entrenador visual
DOS con formulario y paneles. V alterna datos/red/valores; Ctrl+V abre el
observador de la nave. El modo Python sin BGI se solicita expresamente con
`--native` en `tools/build.py`, o con los comandos de
[ENTRENAMIENTO_NAVIA.md](ENTRENAMIENTO_NAVIA.md). Los dos motores conservan
formatos de red diferentes; no se reinterpretan sus pesos.

## Inicio y experiencias desde NAVIA

El entrenamiento DOS actual usa **NAVNN09/version 11, L*.Q**. Sus cinco
salidas son W, A, S, D y Espacio: cada valor mayor que cero pulsa su tecla;
cero o negativo la suelta. Pueden activarse varias a la vez. W/S y A/D
opuestas se cancelan fisicamente, conservando ambas decisiones de la red.
Durante el entrenamiento epsilon puede probar una mascara aleatoria: el
panel indica EXPLORACION y resalta las teclas ejecutadas; los valores siguen
mostrando las salidas reales de la red. Sin exploracion se aplica el umbral cero.
Los modelos C/B/S y las tablas anteriores mantienen sus lectores y formatos;
no se convierten sus diez acciones a estas cinco teclas. Es necesario crear
una red L nueva la primera vez; K/v10 mantiene sus pesos y lectores. El motor Python `--native` sigue siendo un
entrenador distinto y conserva sus formatos anteriores.

Las 21 entradas permanecen en [-1,+1]: ocho parejas (cercania, tipo), cuatro
paredes y municion. Cada pareja pertenece a un sector de 45 grados, de 180
unidades desde la superficie de ambas esferas mas margen de 8. Los ocho
sectores cubren todo el contorno. Cercania es +1 en esa superficie conservadora
y -1 al alcance maximo/libre. Tipo: libre=-1, amarillo=-0.5, rojo=0,
indestructible=0.5, vida=1. K/v10 conserva su codificacion anterior.
Las paredes indican +1 al tocar
ese limite y -1 en el opuesto. Municion: 0=-1, 1=-1/3, 2=+1/3, 3=+1.

Al llegar a cero balas comienza una ventana de dos segundos simulados.
Recuperar las tres balas cancela el plazo; una recarga parcial no lo cancela.
Si vence, aplica -0.25 una sola vez hasta recuperar las tres. Insistir con
una direccion neta hacia una pared alcanzada cuesta -0.10 por segundo
simulado; moverse hacia dentro o cancelar teclas opuestas no recibe ese coste.
L usa mezcla desde el primer episodio y tres vidas. Dano real cuesta -2,
morir -5 adicionales y recuperar una vida da +1; salud completa no da premio.
Los pickups mantienen su frecuencia real de 35..60 s. K/v10 conserva el
coste anterior -0.02/s y sus tandas; `--train-v10 N` permite recuperarlo.

La red aprende Q factorizado con cinco ventajas por tecla y un valor de
estado interno: Q=(V+media(signo(tecla)*A))/2. Este valor interno no pulsa
ninguna tecla y permite representar costes comunes a todas las acciones.
Double DQN selecciona cada tecla por su signo y valora con pesos objetivo;
el TD actualiza conjuntamente las cinco contribuciones y V. Activaciones,
pesos, sesgos y Q se acotan a [-1,+1], con softsign despues de cada suma.
El replay V10/V11 guarda 64 vectores completos; no usa estados binarios por rayo.
En ARCADE, NET.CFG/version 11 selecciona esta misma politica, incluso si
quedo una seleccion nativa anterior en config/NAVIA.CFG.

El inicio normal ofrece **Usar IA guardada** (continuar entrenandola) o
**Entrenar desde cero**. Despues pide muestras adicionales (episodios), capas
ocultas y neuronas por capa. En guardada, capas/ancho seleccionan un L*.Q
existente; en cero configuran una nueva red de sensores cortos. Cero conserva
Q, BAK, BAD, LOG, CUR y CUB anteriores en un directorio exclusivo Rxxxxxxx.
Si hay experiencias o una transaccion pendientes, rechaza el reinicio.
`logs/ai/SETUP.CFG` recuerda la eleccion y el formulario. ESC cancela sin
guardar preferencias ni reiniciar modelos. `0` muestras mantiene al aprendiz
entrenando hasta ESC; las experiencias siempre requieren una cantidad positiva.

Con el lanzador Windows habitual de VSCode, **Ctrl+Shift+N**, **Ctrl+N** o **F2**
en la ventana **COORDINADOR / APRENDE**, mientras entrena (incluso en pausa),
abre el formulario de experiencias: cantidad de ventanas (1..15, sujeta a
sesiones libres) y muestras por ventana (1..1000000). TAB/flechas cambian el
campo, retroceso/digitos editan, ENTER crea y ESC cancela. El grupo usa la red
completa activa, con su arquitectura y aprendizaje actual; los actores
refrescan los pesos centrales al confirmar cada lote. No se promedian archivos
Q independientes. Solo puede existir un grupo automatico activo por aprendiz.
En un actor se muestra un aviso para usar el coordinador. El resumen final
ya no es una sesion de entrenamiento y solo permite cerrar con ENTER/ESC.

Windows reserva todas las sesiones antes de abrirlas y ejecuta el mismo EXE
con `--experience N` y `NAVIA_PARENT` fijado al token del aprendiz. Este modo
no puede asumir el puesto de coordinador si este desaparece. Cada ventana
muestra BGI, permite inspeccion/pausa/observador y se cierra automaticamente
tras enviar y confirmar el ultimo lote. Las partidas interrumpidas aportan
decisiones, pero no cuentan como muestras completas. ESC en el aprendiz pide
parar a todos; este sigue reuniendo lo publicado antes de guardar.

El aprendiz espera tanto a actores/colas como a `SPAWN.REQ`/`SPAWN.ON` durante
el arranque. `IMPORT.DAT` registra por actor las muestras y decisiones
comprometidas; `DONE.DAT` declara lo producido tras el ACK final. El host exige
igualdad de identidad, ultima secuencia, muestras y decisiones, ACK coincidente
y ninguna cola pendiente. Fallos de arranque, cierre por X, interrupciones,
recibos truncados y diferencias quedan sin verificar. Un codigo de salida cero
de DOSBox no acredita el aprendizaje.

La sesion principal conserva `logs/ai/WNN/GROUP001.json` (y grupos sucesivos),
`SUMMARY.DAT` (resumen con checksum para DOS) y `SUMMARY.LOG` (texto legible).
Al terminar relee y valida el modelo guardado y muestra muestras propias/remotas,
historico, experiencias verificadas/solicitadas y medias de rocas, puntos y
recompensa, junto con muertes/disparos/segundos simulados. Si falta una auditoria
o no coinciden las cantidades, muestra **INCOMPLETO / REVISAR INFORME**.
Esto verifica incorporacion de datos; no prueba que la politica juegue mejor.

El protocolo transaccional previo y la recuperacion de colas se conservan.
NAVCOOR7/NAVEXP06 identifican V11; NAVCOOR6/NAVEXP05 conservan V10.
Ambos transportan los dos vectores de 21 floats
por decision, mascara de teclas, recompensa y terminal. Se envian lotes de
100 decisiones incluso a mitad de partida; los finales de episodio viajan
por separado dentro del lote. Esto limita el buffer a menos de 64 KiB DOS.
No admite mezclar colas de versiones diferentes aunque tengan el mismo layout.
NAVTXN02 identifica transacciones L. El observador NAVLIVE2 anade un pickup
con serial/checksum propios despues de los 2114 bytes base, conservando NAVLIVE1.
Tras una caida del aprendiz se preservan lotes pendientes, pero la auditoria de
la sesion interrumpida puede quedar incompleta: no reconstruye recibos de otra
sesion como si el grupo original hubiese terminado normalmente.
`--train N` y `--train-ui N` mantienen el arranque directo y entrenan V11;
el asistente guardada/cero corresponde al inicio sin argumentos.
`--train-v8 N` permite recuperar expresamente un aprendizaje C/version 8
anterior y sus transacciones. No es el entrenamiento normal nuevo.

Validacion del 2026-12-18: 89 pruebas del proyecto con VSBOX_TEST_DOSBOX=1
superadas. KEYTEST verifica 32 mascaras, sensores por rayo, limites numericos,
plazo/recarga y paredes, gradientes por diferencias finitas, replay, cambio de
tanda y lote parcial de 100+3 decisiones con un episodio y dos ACK. Los dos
actores gestionados de cuatro muestras aportaron ocho al aprendiz y cerraron
automaticamente. Captura real BGI en logs/captures/navia-keys-v10/KEYUI.BMP.
NAVIA y ARCADE compilados mediante el lanzador habitual, RESULT.DAT=OK;
mapa/submapas publicados y comprobados. Estas pruebas funcionales no acreditan
calidad de una politica entrenada ni aprendizaje prolongado.

## Tandas anteriores: K/v10 y C/v8

L/v11 ya no usa estas tandas. Los modelos anteriores recorren una vez 4096 decisiones por tanda: vacio, solo amarillos,
solo rojos y solo indestructibles; despues sigue con mezcla aleatoria.
Las reapariciones respetan el tipo. En vacio las partidas duran 2 segundos:
conserva posicion y municion reales, no aparecen obstaculos y agotar/disparar
las balas sin objetivo tiene recompensa negativa; esperar no suma puntos.
El panel indica la tanda actual. Evaluar/observar no activa el curriculum.

El archivo lateral con el mismo nombre del modelo y extension `.CUR` guarda
el contador inicial y la semilla; `.CUT` es temporal y `.CUB` la copia anterior.
El avance se calcula con las decisiones del propio modelo. Un modelo antiguo
sin CUR conserva sus pesos y empieza las tandas una vez. Reanudar con CUR
continua donde iba. Los actores siguen el progreso publicado por el coordinador
al refrescar sus pesos; puede haber un desfase de un lote pendiente.
Los lotes ya pendientes al incorporar esta regla conservan sus experiencias.
La semilla mixta se genera al entrar y se conserva al guardar. Estos datos son
locales en `projects/Arcade_IA/logs/ai`, sin cambiar el formato de su modelo. La normalizacion nueva se versiona aparte.
Turbo C usa `-mm` para NAVIA y ARCADE: codigo far y datos near para superar 64 KiB
de codigo sin quitar paneles. Las pruebas automaticas estan en `tests/`.

## Rango neuronal y sensores vigentes (18/12/2026)

Los nuevos modelos visuales usan NAVNN06/version 8 y C*.Q; softsign conserva
entradas, activaciones, salidas, pesos y sesgos en [-1,+1]. Q se representa
como h(Q/8), restaurando la escala antes de combinar recompensa y bootstrap.
Los ocho rayos radiales ahora detectan hasta 180 unidades. El umbral binario
cercano sigue en 140. Ver [RANGO_RED.md](RANGO_RED.md).

NET.CFG guarda capas, ancho y version 8. Los lectores S*.Q/version 4 y
B*.Q/version 6 conservan 360 unidades y su calculo original. Entrenar crea C;
no reutiliza sus pesos o CUR. NAVCOOR5 y NAVEXP04 separan coordinador y
experiencias de alcance corto. Los actores nuevos rechazan coordinadores
neuronales anteriores. Las colas antiguas se conservan sin reinterpretarlas.

El modo numerico explicito usa native9, NAVNN07/version 9 y NAVIA9.Q. Mantiene
lectores 5/7, con su alcance original; sus snapshots/replay no se reanudan en 9.
Los canales nativos de objetivo lejano conservan 650 unidades; solo los ocho
raycasts cambian de alcance. No se inicio un entrenamiento ni se desplego
un candidato como parte de este cambio de interfaz/sensores.

ARCADE pregunta PERSONA/IA al iniciar. Configuracion > IA contiene control,
Cargar modelo e informacion. Tab y R ya no cambian nada en la partida; solo
el observador de entrenamiento dibuja rayos. El resto de ejemplos, atajos y
mediciones de las revisiones siguientes son historicos: el uso actual del
juego esta en [JUEGO_ARCADE.md](JUEGO_ARCADE.md).

## Revision historica de sensores y calidad de la politica

Diagnostico: N316.Q de 36558 episodios es valido pero elige quieto+disparo
en 456 de sus 504 estados y derecha+disparo en los 48 restantes. En 30
partidas de evaluacion produjo 1 roca y 0 puntos por partida, con 100% de
muertes. Su ultima capa oculta solo activa una de 16 neuronas para todos
los estados inspeccionados. Un contador alto no acredita que juegue bien.

Plan: ampliar a ocho rayos alrededor de la nave, distinguir 0/1/2+ balas y
conservar tipos y bordes. Usar 16 entradas y un formato neuronal nuevo en
S*.Q, conservando N*.Q y tablas antiguas. Estabilizar con Leaky ReLU y
objetivo Double DQN. Verificar sensores, penalizacion y decisiones reales
de ARCADE; evaluar la politica por supervivencia, impactos y puntaje.
Premiar esquivas de rocas que hayan amenazado la trayectoria de la nave,
no cualquier roca que pase lejos. Ensayar entrenamiento/evaluacion con
semillas separadas antes de sustituir cualquier modelo guardado.
Agregar una diferencia de potencial por peligro cercano para dar feedback
al alejarse de una amenaza, y un coste pequeno a disparos sin objetivo
destructible alineado. Conservar el premio minimo por disparo y -0.25 al
agotar balas. No insertar reglas que dirijan o disparen por el agente.
Inicializar las salidas Q a cero: las ocultas conservan inicializacion He,
pero ninguna accion recibe valor positivo aleatorio antes de tener experiencia.

Version anterior: NAVNN02 (version 4), S*.Q, 16 entradas y 27648 estados
neuronales. Los rayos apuntan a frente 0/+25/-25 grados, laterales +/-60,
diagonales traseras +/-120 y espalda 180, hasta 360 unidades. Se incorpora
el radio de la nave a cada prueba de colision; la amenaza binaria empieza
a 140 unidades. Entradas: ocho amenazas, tres tipos centrales, cuatro bordes
y municion normalizada 0/1/2+. La tabla antigua conserva sus 504 estados.
Leaky ReLU .01, tasa .0005, Double DQN y copia objetivo cada 1000 ajustes.
Las ocho lineas solo se dibujan en el observador del entrenamiento; ARCADE/BOT
usa los mismos sensores sin mostrarlos.

NAVCOOR3/NAVEXP03 impiden mezclar estas experiencias con las neuronales
anteriores. NAVEXP01/02 pendientes solo se admiten en el modo tabular.
La seleccion de red en NET.CFG exige el archivo S correspondiente: ARCADE
informa si falta, sin cargar silenciosamente la tabla NAVIA.Q.

Los formatos, contadores y mediciones V3/N*.Q que aparecen mas abajo son
historicos; sus pesos de 12 entradas no se aplican a estos sensores nuevos.

### Modelo validado el 2026-12-15

Se selecciono S116.Q, una oculta de 16 neuronas (442 parametros), entrenada
1000 episodios / 90492 decisiones. Se conservo N316.Q de 36558 episodios y
se respaldo NET.CFG y modelos en `projects/Arcade_IA/logs/ai/archive/20261215-102933-before-sensors`.
El modelo validado tambien queda en esa carpeta como VALIDATED-S116.Q.

Se entreno primero en datos aislados. Las candidatas se eligieron con 50
semillas de validacion; despues se evaluo la elegida en otras 100 semillas.
Las pruebas usan las reglas NAVIA: una vida y premio cada diez rocas.
ARCADE conserva sus reglas habituales de tres vidas y premio por roca.
La tanda posterior se detuvo a 1123 episodios y dio peor validacion, por lo
que se instalo la de 1000. Seguir entrenando puede empeorar la politica:
evaluar antes de sustituir este respaldo. No se agregaron reglas de pilotaje.

| Media en 100 partidas reservadas | Quieto + disparo (referencia) | Red seleccionada |
| --- | ---: | ---: |
| Segundos de supervivencia | 6.7326 | 24.2140 |
| Rocas destruidas | 0.95 | 1.40 |
| Disparos | 4.83 | 2.30 |
| Eventos de cargador vacio | 1.57 | 0.26 |
| Puntos | 0 | 0 |
| Fraccion que muere antes de 60 s | 1.00 | 0.90 |

Otra evaluacion del ejecutable normal en 50 partidas dio 25.615 segundos,
4.560 esquivas de amenazas reales, 1.700 disparos y 0.240 vaciados por partida.
Estos ensayos reproducen fisica/control; no son prueba visual humana. La red
todavia no aprende a acumular puntos: no confundir la mejora con dominio del
juego. Registro de seleccion/holdout en `projects/Arcade_IA/logs/ai/S116.VAL`; historial coherente
hasta el episodio 1000 en `projects/Arcade_IA/logs/ai/S116.LOG`. Recompilar ARCADE y activar BOT;
R permite recargar el archivo seleccionado. El nuevo contador muestra 1000,
no hereda los 36558 episodios del modelo de sensores distintos.

## Intercambio asincrono por lotes

1. Acumular al menos 100 decisiones por actor y enviar al terminar la partida
   actual. Conservar las metricas individuales de cada episodio del lote.
2. Dejar un lote publicado mientras el actor prepara el siguiente en memoria.
   Esperar solo si ambos espacios estan llenos o al finalizar el entrenamiento.
   Refrescar los pesos al recibir confirmacion, sin leerlos en cada partida.
3. Mantener transacciones y recibos por lote; validar todo antes de ajustar.
   Leer tambien los lotes antiguos y conservar un NEXT.DAT si desaparece el
   coordinador mientras quedan experiencias locales por publicar. Impedir que
   el host reutilice carpetas con cualquiera de esas colas pendientes.
4. Versionar el anuncio del coordinador para impedir mezclar ejecutables con
   protocolos distintos. Conservar el formato del modelo y los contadores.
5. Probar agrupacion, avance sin ACK, cierre con lote parcial, recuperacion,
   sumas exactas y seis procesos con la red maxima en datos temporales.
   Comparar tiempos/decisiones sin prometer una aceleracion proporcional.

Verificado con cinco pruebas reales DOSBox: grupos de varias partidas,
avance del actor sin ACK, lote final corto, NEXT al perder el aprendiz,
recuperacion de commits NAVEXP01/NAVEXP02 y duplicados sin reaprender.
Con seis procesos y red 3x16 se guardaron 30+60=90 episodios; con tres
procesos, 30+16=46. La parada compartida tambien dreno los buffers parciales
sin crear episodios incompletos. Los ensayos usan datos temporales.

Comparacion corta con seis DOSBox, red 3x16, 300000 ciclos y copias del mismo
checkpoint: anterior 55.886 s / 4472 decisiones (80.02/s), nuevo 52.107 s /
4426 decisiones (84.94/s). Los envios de actores bajaron de 60 a 21; el ritmo
observado aumento aproximadamente 6%. Las trayectorias cambian al sincronizar
en momentos distintos: esta medicion no prueba una aceleracion fija ni la
calidad del aprendizaje. El ajuste central sigue siendo secuencial.
Datos en `projects/Arcade_IA/logs/NAVIA_BATCH_BENCHMARK.json`. Tambien pasaron las seis pruebas
de `test_arcade_ai.py`: once pruebas en conjunto, incluida la penalizacion
por agotamiento y la persistencia tabular/neural. El modelo real se conserva.

## Inicio directo de lotes con panel

Permitir `NAVIA --train-ui N` para abrir el panel e iniciar N episodios sin
editar el formulario. Conservar la red seleccionada, las colas compartidas y
el resumen final abierto. Validar el argumento antes de abrir graficos y no
esperar un formulario si no es posible adquirir/unirse al coordinador.
El comando funciona dentro del DOSBox supervisado por `ParallelSession`;
no sustituye las variables NAVIA_SLOT/NAVIA_TOKEN del lanzador Windows.

Con seis procesos, DOSBox/Windows puede rechazar temporalmente renombrar o
borrar un checkpoint/recibo abierto por otro lector. Reintentar esas operaciones
durante un plazo acotado, y reintentar la lectura de pesos entre los renombres
del guardado. Mantener el error ante fallos persistentes y conservar las colas.
Verificado con cuatro pruebas de `test_arcade_parallel.py`: cinco actores de
12 episodios y un coordinador de 30 guardaron exactamente 90 episodios con
la red 3x16; el caso 30+8+8 guardo 46. El inicio `--train-ui 2` tambien guardo
dos episodios sobre datos temporales y mantuvo abierto el resumen.

## Plan: varias ventanas aportando experiencias

1. Conservar un unico escritor del modelo. La primera ventana sera coordinador
   y aprendiz; las siguientes seran actores que simulan partidas con semillas
   distintas, reciben pesos compartidos y envian transiciones completas.
2. Asignar a cada ejecucion Windows una carpeta W01..W16, con identificador
   de sesion, colas y observador 3D independientes. Aislar los archivos de
   compilacion de ejecuciones simultaneas sin cambiar el selector habitual.
3. Publicar lotes de al menos 100 decisiones al terminar la partida actual,
   mediante temporal/rename y checksum. Mantener un lote pendiente y otro en
   preparacion por actor. El coordinador valida arquitectura,
   aprende todas las transiciones y suma episodios/decisiones una sola vez.
4. Guardar el modelo antes de confirmar recepcion. Usar un registro de
   transaccion con checksum anterior/posterior para recuperar una interrupcion
   entre el guardado y la confirmacion sin duplicar episodios. Conservar lotes
   pendientes si una ventana se cierra inesperadamente.
5. Al completar su propio lote, el coordinador sigue atendiendo a los actores.
   Esc en un actor lo detiene; Esc en el coordinador pide parar a todos y drena
   las colas antes de guardar. P en el coordinador pausa el aprendizaje central.
6. Probar dos actores y un aprendiz, sumas exactas, pesos compartidos, sesiones
   y vistas independientes, validacion de lotes y recuperacion de transacciones.
   No usar ni reiniciar los modelos reales en estas pruebas. Actualizar el mapa.

## Uso paralelo en Windows

Cerrar y guardar las ventanas de la version anterior una vez para actualizar
el ejecutable. Abrir `projects/Arcade_IA/src/NAVIA.CPP` y ejecutar **Ctrl+Shift+B**.
La primera ventana que inicia entrenamiento muestra **COORDINADOR / APRENDE**.
Configurar su arquitectura y cantidad de episodios propios (0 = continuo).
Repetir **Ctrl+Shift+B** para abrir mas ventanas: al iniciar muestran
**ACTOR / EXPERIENCIAS** y adoptan automaticamente la arquitectura del
coordinador, aunque el formulario indicase otra. El limite es 16 sesiones
simultaneas, contando al coordinador; VSCode permite 16 instancias de la tarea.

Cada cantidad corresponde a esa ventana. Por ejemplo, 1000 episodios propios
del coordinador y 1000 de un actor aportan 2000 al total compartido. El
coordinador sigue atendiendo a los actores al terminar sus propios episodios.
Los actores agrupan al menos 100 decisiones (no 100 partidas) por envio,
sin cortar una partida por la mitad. `PAR_SYNC_DECISIONS` en `NAVPAR.H`
define ese umbral. Cada decision contiene estado, accion, recompensa,
estado siguiente y fin de episodio. El ultimo envio puede ser mas corto.
Los actores refrescan pesos al confirmar cada lote y conservan su
generador aleatorio propio. El panel del actor muestra predicciones y
experiencias; solo el coordinador realiza los ajustes de pesos/sesgos.
Mientras un lote espera confirmacion, cada actor puede preparar el siguiente;
espera si llena ese segundo espacio o al finalizar. Los pesos se actualizan
cuando llegan los recibos, sin una barrera que obligue a esperar a todos los
actores. El panel muestra buffer, envios y sincronizaciones de cada actor.

**P** en el coordinador congela los ajustes centrales; los actores pueden
preparar el siguiente lote y esperar si se llenan ambos espacios.
**P** en un actor pausa su propia partida. **Esc** en un actor detiene solo
ese actor. **Esc** en el coordinador solicita detener a todos, incorpora los
lotes pendientes y guarda. Si hay un lote esperando y el coordinador esta
pausado, reanudarlo para que lo incorpore. **Ctrl+V** en cada ventana abre
su propio ARCADE; el limite 2x afecta solo a esa partida.

Las sesiones usan `projects/Arcade_IA/logs/ai/W01` a `W16`: `HOST.LCK`, `ACTOR.ON`, `READY.DAT`,
`ACK.DAT`, `NEXT.DAT` de recuperacion y archivos LIVE independientes. `COORD.DAT` publica la arquitectura
activa y la parada; `NAVIA.LCK` mantiene un solo escritor. `APPLY.TXN`
relaciona el checksum anterior/posterior del modelo con el lote confirmado.
Tras una interrupcion, el siguiente coordinador recupera el lote o confirma
el commit ya hecho. Nunca se reutiliza una carpeta con `READY.DAT` pendiente.
Los anuncios NAVCOOR3 impiden unirse a un entrenador anterior. Los lotes
NAVEXP03 conservan las metricas de cada partida; NAVEXP01/02 pendientes
solo se leen en tabular. La arquitectura debe coincidir con el modelo que se reanuda;
una cola incompatible o corrupta se conserva y detiene el aprendizaje.
Los checkpoints NAVIA02/NAVNN01 existentes no cambian de formato.

Si se cierra el coordinador por X, los actores conservan su lote publicado y
se detienen; abrir de nuevo NAVIA permite recuperar las colas. Las transiciones
de un episodio aun no publicado pueden perderse al cerrar su proceso por X.
Tambien puede perderse el buffer local aun no publicado. Si el actor detecta
que desaparecio el coordinador al intentar enviar, conserva ese buffer en
NEXT.DAT; el siguiente aprendiz incorpora primero READY y despues NEXT.
Los contadores/recibos del modelo son la referencia; el LOG de metricas puede
omitir la ultima fila si el proceso cae despues del commit y antes de registrarla.

Tambien se puede ejecutar varias veces el comando `--episodes N --background`.
Cada trabajo tiene JSON y salida propios en `projects/Arcade_IA/logs/ai/jobs`; `--status` lista
ventanas/trabajos y `--stop` solicita detener al coordinador y sus actores.
Los EXE DOS directos sin el supervisor Windows conservan el modo de escritor
unico. La compilacion Windows se serializa solo mientras actua Turbo C; despues
cada ventana ejecuta una copia privada del EXE. No sumar ni mezclar archivos Q.

Mas actores aportan experiencias diferentes, pero no garantizan multiplicar
la velocidad: el aprendiz central y la CPU pueden ser el limite. Empezar con
2 o 3 ventanas permite comparar el ritmo de episodios compartidos.

Verificacion del 2026-12-15: pasaron 42 pruebas. Dos actores de ocho episodios
aportaron 16 al aprendiz de 30, quedando exactamente 46 episodios; todos los
registros del LOG fueron consecutivos y cada experiencia recibida fue contada.
PARTEST verifico duplicados actuales y antiguos, caidas antes/despues del
commit, lote siguiente publicado tras ACK y episodios incompletos sin inflar
el total. Los casos se ejecutaron con Turbo C/DOSBox sobre datos temporales.

Tambien se lanzaron dos compilaciones normales concurrentes en un proyecto
temporal, con dos paneles y dos ARCADE independientes. Capturas y resultado
en `projects/Arcade_IA/logs/captures/20261215-011650-navia-parallel/`. Se comprobaron ambos roles,
pausa, cierre del actor con lote pendiente y posterior incorporacion por el
coordinador. El ejecutor CLI produjo 30+8=38 episodios con dos JSON de trabajos
finalizados; referencia en `projects/Arcade_IA/logs/NAVIA_PARALLEL_CLI.TXT`. Los modelos reales
no se usaron en estas verificaciones.

## Plan: observador externo y entrenamiento rapido

1. Verificar el evento de agotamiento y su recompensa -0.25 con la simulacion
   real, sin borrar aprendizaje. La exploracion actual sigue siendo aleatoria
   en aproximadamente 38.3% de decisiones al llegar a 1000 episodios.
2. Sacar la nave del ciclo V; conservar panel, diagrama y valores numericos.
   Ctrl+V solicita una segunda ventana ARCADE --live a traves del lanzador
   Windows. Esta ventana solo lee posiciones del entrenador: no juega otra
   partida, no ajusta pesos ni escribe puntajes/checkpoints.
3. Compartir cuadros acotados y verificados mediante dos archivos alternos.
   Publicar solo mientras exista un observador; limitar a 2x y recuperar la
   velocidad anterior al cerrar. El host supervisa y cierra solo su ventana.
4. Empezar el entrenamiento interactivo en MAX, actualizar el panel a 2 Hz
   en MAX y evitar forwards redundantes para las trazas. Mantener todos los
   pasos fisicos, decisiones, ajustes y guardados. Medir rendimiento sin
   prometer una aceleracion fija ni iniciar 10000 episodios sobre el modelo real.
5. Probar castigo, sincronizacion de cuadros, controles, restauracion de
   velocidad, persistencia y ambas ventanas en montajes temporales.

## Plan de vista numerica completa

Anadir una cuarta vista al ciclo V: tabla, nave, diagrama y valores de todas
las neuronas. Listar capa/indice, activacion y sesgo, incluyendo entradas,
ocultas y salidas; las entradas no tienen sesgo entrenable y deben indicarlo.
Mostrar nueve cifras significativas de float32, sin graficas. Paginar a 24
neuronas por pantalla con RePag/AvPag o Arriba/Abajo, manteniendo P/N y velocidad.
Verificar cobertura de todas las capas, limites de pagina y ausencia de cambios
en los parametros al consultar. Actualizar documentacion y mapa.

## Verificacion del observador y rendimiento

Pruebas del 2026-12-15: 39 pruebas del proyecto pasaron. La regresion DOS
comprueba que agotar produce -0.2499 (-0.25 mas 0.0001 del disparo) y que
ese objetivo reduce Q; esperar en cero no repite el castigo. Con y sin trazas
se obtuvieron los mismos pesos, RNG y ajustes, incluyendo sincronizacion de
red objetivo y replay. El arnes completo usa codigo medium (-mm) para alojar
sus comprobaciones adicionales; los EXE normales siguen compilando en small.

Se abrieron las dos ventanas en un montaje temporal: Ctrl+V abre/cierra,
Esc en el observador devuelve MAX, pausa mantiene las posiciones y continuar
las cambia. No se escribieron puntajes arcade. Capturas de dibujo y controles
en `projects/Arcade_IA/logs/captures/20261215-004145-navia-live/`; la fluidez percibida queda para
la evaluacion del usuario.

Lotes temporales de 100 episodios, sin BGI, modelo nuevo y mismo generador:

| Red | Ciclos DOSBox | Segundos de reloj del lote | Tiempo simulado / real |
| --- | --- | --- | --- |
| 2 x 12 | 100000 | 28.360 | 18.78x |
| 2 x 12 | 1000000 | 27.047 | 19.70x |
| 3 x 16 | 1000000 | 45.359 | 10.33x |

El reloj incluye arranque, logs y guardados; referencia en `projects/Arcade_IA/logs/NAVIA_BENCH.TXT`.
Son mediciones locales, no una aceleracion garantizada ni una estimacion fija
para 10000 episodios: la duracion de cada partida cambia al aprender. Elevar
ciclos puede aportar poco cuando la CPU del host ya limita. El modelo real
no se utilizo ni se reinicio en estas pruebas.

## Correccion prevista: navegacion y bloqueo pendiente

Aceptar Arriba/Abajo, Tab y Shift+Tab para cambiar de campo. Si Enter encuentra
un bloqueo, conservar los datos y volver al formulario con una indicacion.
En Windows, recuperar NAVIA.LCK antes de abrir el entrenador solo si no hay
procesos DOSBox activos y el archivo no cambio durante la comprobacion.
Aplicar la misma comprobacion al lanzador de fondo: el JOB antiguo no basta
para decidir si existe un entrenador visual. No tocar checkpoints al recuperar.

## Plan previo: velocidad y red neuronal real

1. Mantener una ventana; V recorre panel, nave 3D, red y valores completos. R aumenta y L
   reduce velocidades 1,2,3,4,5,6,8,10,12,16,20x y MAX. Medir segundos
   simulados/segundo real sin contar pausas; MAX depende de CPU y dibujo.
2. Incorporar un perceptron multicapa que aproxime Q: doce entradas derivadas
   del mismo estado, una a tres capas ocultas de cuatro a dieciseis neuronas
   cada una y diez salidas. Configurar episodios/capas/ancho al iniciar.
3. Aprender pesos y sesgos reales con retropropagacion, objetivo TD, red
   objetivo y memoria de experiencias acotada. Mantener recompensas y fisica.
4. Guardar cada arquitectura en un checkpoint neuronal independiente con
   dimensiones/version/checksum. Conservar el modelo tabular y permitir
   elegirlo; ARCADE debe usar el modelo seleccionado, sin entrenarlo al jugar.
5. Dibujar conexiones con color por signo del peso y neuronas por activacion;
   permitir seleccionar una neurona para ver su activacion, sesgo y ajuste.
6. Verificar gradientes, inferencia compartida, persistencia y velocidad;
   probar las cuatro vistas con montajes temporales sin tocar el modelo real.

## Uso actual: velocidad, capas y neuronas

Abrir `projects/Arcade_IA/src/NAVIA.CPP` y pulsar
**Ctrl+Shift+B**. La configuracion comienza en **RED NEURONAL**. Con **Tab**
o **Arriba/Abajo** se recorre cantidad de episodios adicionales, capas ocultas (1..3) y neuronas
por capa (4..16, iguales en todas las ocultas). Escribir digitos y corregir con
Backspace. **M** permite entrenar la tabla anterior. Enter inicia; Esc cancela.
**Shift+Tab** tambien vuelve al campo anterior. Si existe un coordinador nuevo,
la ventana se une como actor; un bloqueo de una version anterior no se ignora.
Si no puede unirse, conserva los valores para permitir reintentar.
En Windows, el build recupera un NAVIA.LCK antiguo antes de ejecutar, solo
si no hay ninguna ventana DOSBox y el archivo sigue siendo el mismo tras la
consulta. Si sigue otro entrenador, se conserva el bloqueo. Un JOB.JSON antiguo
por si solo no autoriza a quitar el bloqueo de una ejecucion visual.

**V** recorre panel de entrenamiento, red y tabla numerica completa.
**Ctrl+V** abre/cierra una segunda ventana **ARCADE en vivo**. El lanzador
Windows debe permanecer abierto (flujo normal Ctrl+Shift+B). El observador
recibe la misma partida, con rayos, posiciones, municion, puntaje, accion y
agotamientos; no ejecuta otra politica ni modifica aprendizaje o puntajes.
**Esc** en ARCADE cierra solo el observador; Esc en NAVIA guarda y termina.
Mientras se solicita/abre la vista, la velocidad queda limitada a **2x**
(puede quedar por debajo si la CPU no alcanza). Al cerrar recupera el nivel
previo. Sin observador no se serializan posiciones ni se dibuja la nave.
Los cuadros usan `projects/Arcade_IA/logs/ai/WNN/LIVE0.BIN` y `LIVE1.BIN`, con serial y checksum;
`LIVE.REQ` y `LIVE.ON` coordinan apertura/cierre con `projects/Arcade_IA/tools/windows/live_arcade.py`.
Si se ejecuta el EXE directamente sin supervisor Windows, Ctrl+V no puede
abrir otro proceso del host; tras ocho segundos recupera la velocidad previa.

La segunda vista muestra la arquitectura
real: conexiones cian positivas y magenta negativas, neuronas coloreadas por
activacion, salidas con la accion elegida, pesos y sesgos aprendidos. Las
flechas eligen capa/neurona y **W** recorre sus pesos de entrada; se muestran
activacion, sesgo y cambios desde la ultima decision. No hay masas fisicas.

La **tercera vista** contiene solo una tabla de valores: capa, indice de neurona,
activacion actual y sesgo. Incluye las doce entradas, todas las ocultas y las
diez salidas. Un unico forward por cuadro garantiza que las filas corresponden
al mismo estado y a los mismos pesos. Los float32 se presentan con nueve cifras
significativas y notacion cientifica cuando corresponde. `--` en las entradas
indica que no tienen sesgo entrenable. Cada pagina contiene hasta 24 neuronas;
**RePag/AvPag** o **Arriba/Abajo** cambian pagina y **Inicio/Fin** van a los
extremos. **P** congela el aprendizaje y **N** avanza una decision.

**R** aumenta y **L** reduce la velocidad solicitada entre
1,2,3,4,5,6,8,10,12,16,20x y **MAX**. **F** alterna MAX y el nivel previo.
`OBJ` es la velocidad solicitada; `REAL` son segundos simulados por segundo
de reloj durante decisiones activas, incluyendo inferencia/aprendizaje/dibujo.
Se excluyen pausas, configuracion y guardados entre episodios. 1x equivale a
tiempo real; MAX quita las esperas y depende de DOSBox, arquitectura y vista.
El entrenamiento interactivo comienza en **MAX**. En MAX el panel se muestrea
a **2 Hz**; a otras velocidades, hasta 10 Hz. Los ajustes internos continuan
en cada decision. Las trazas graficas solo calculan los valores adicionales
al presentar una muestra, y se evita un forward redundante por ajuste neuronal.
El flujo normal de NAVIA usa al menos 100000 ciclos DOSBox sin cambiar
`config/settings.ini`; los otros juegos conservan su presupuesto configurado.
Si la CPU o el dibujo no alcanzan el objetivo, REAL queda por debajo de OBJ.
**P** pausa, **N** avanza una decision y vuelve a pausar, **Esc** guarda y sale.
El modo rapido muestrea cuadros; no omite decisiones ni aumenta el paso fisico.
La grafica representa los cambios de las ultimas 60 muestras presentadas;
con N se puede inspeccionar una decision individual.

La red usa doce entradas binarias derivadas del mismo estado observado:
amenaza izquierda, presencia/cercania central, amenaza derecha, tipo central
rojo/verde/gris, cuatro bordes y municion vacia. Tiene diez salidas Q para las
acciones existentes, ocultas ReLU y salidas lineales. Aprende con gradiente
de perdida Huber, tasa 0.002 y objetivo TD de descuento 0.995. Conserva hasta
128 transiciones; por decision ajusta la actual y hasta tres de memoria.
Una red objetivo se sincroniza cada cien ajustes. Se acotan objetivos a
[-20,20], gradientes por parametro a [-5,5] y pesos/sesgos a [-8,8] para evitar desbordes. No es garantia de
una politica experta; las recompensas y la fisica no cambian.

Cada arquitectura tiene archivos independientes: por ejemplo, dos capas de
doce neuronas usan `projects/Arcade_IA/logs/ai/N212.Q`, `.BAK`, `.LOG`, `.TMP` y `.BAD`.
El checkpoint **NAVNN01/version 3** conserva contadores, RNG, dimensiones,
pesos, sesgos y checksum. Al reanudar, la red objetivo copia los pesos guardados
y la memoria de experiencias comienza vacia. `NET.CFG` selecciona el modelo
para ARCADE y los comandos de entrenamiento/observacion. ARCADE carga la red
seleccionada sin aprender; si no hay red valida, puede usar `NAVIA.Q` anterior.
La tabla y sus partidas se conservan; no equivalen a pesos neuronales. Una
arquitectura nueva empieza con parametros nuevos; la misma continua su archivo.

`projects/Arcade_IA/src/NAVNET.H` comparte inferencia y formato con el arcade.
Los buffers grandes residen fuera del segmento de datos cercano para dejar
memoria al controlador BGI. Los limites de arquitectura se fijan por memoria,
coste de calculo y legibilidad de esta implementacion DOS.

## Ajuste previsto: agotamiento de municion

Contar cada disparo que agota el cargador y dar -0.25 de refuerzo una sola vez
por agotamiento. Mantener ese evento aunque una verde recargue durante la misma
decision; no repetir la penalizacion por esperar en cero ni por intentos sin
balas. Conservar NAVIA02 y los valores aprendidos para continuar ajustandolos.

## Plan de configuracion y panel 2D

1. Al abrir NAVIA sin argumentos, mostrar un formulario BGI para introducir
   episodios adicionales (0..1000000), con Enter para entrenar y Esc para cancelar.
   Cancelar no toma el bloqueo ni cambia los archivos del aprendizaje.
2. Mostrar entradas capturadas al decidir (rayos/tipos, bordes, municion y
   estado), las diez salidas con sus valores Q, la accion aplicada y el calculo
   antes/objetivo/despues de cada ajuste. Graficar los cambios recientes.
3. Conservar Q-learning y NAVIA02. No dibujar una red neuronal ficticia:
   esta IA no tiene neuronas, pesos de red ni masas; los parametros aprendidos
   son los valores de la tabla Q. El panel debe indicarlo expresamente.
4. Ofrecer pausa, avance de una decision, modo rapido y alternancia con la
   vista 3D existente. Mantener --train/--eval/--random/--watch y los checkpoints.
5. Probar cantidad/cancelacion, trazas matematicas y persistencia; ejecutar
   el main normal en un montaje temporal y revisar capturas del formulario,
   panel, pausa y final de lote. Actualizar el mapa con relaciones verificadas.

## Plan de rocas, municion y esquiva

1. Compartir las nuevas reglas entre ARCADE y NAVIA: rojas destructibles,
   verdes destructibles que recargan, grises indestructibles que absorben balas.
   Distribuir al reaparecer 40% rojas, 20% verdes y 40% grises.
2. Empezar con tres disparos disponibles; gastar solo al emitir una bala.
   Una verde repone hasta tres. Si quedan cero, reponer tres tras diez segundos
   de simulacion; pausa y cambio de controlador no alteran ese temporizador.
3. Contar una esquiva una sola vez cuando una roca completa pasa por detras
   de la nave sin tocarla; premiar +0.05 en NAVIA. Mantener las otras recompensas.
4. Versionar la observacion: rayos laterales de amenaza cercana, rayo central
   con distancia y tipo, bordes X/Z y municion agotada. Usar 504 estados para
   mantener la tabla dentro del segmento de datos de Turbo C.
5. Detener con guardado el entrenador antiguo, conservar sus archivos aparte
   y entrenar una politica V2 nueva: las reglas y el significado de los estados
   ya no coinciden con V1. Verificar y reanudar en segundo plano.
6. Probar impactos por tipo, recarga, tiempo/pausa, esquiva sin duplicados,
   sensores y checkpoint; mostrar municion y colores en la interfaz y actualizar
   documentacion/mapa con relaciones comprobadas.

## Plan de control manual e IA en ARCADE

1. Mantener el entrenamiento rapido activo y comprobar progreso/checkpoint.
2. Integrar el selector en `projects/Arcade_IA/src/ARCADE.CPP`, manteniendo NAVIA como
   entrenador. Extraer la politica y lectura del checkpoint a `NAVPOL.H`,
   compartido por el arcade y el entrenador, sin duplicar el algoritmo.
3. Anadir boton de control con clic y Tab para alternar manual/IA durante la
   misma partida, sin reiniciar nave, vida, rocas ni puntaje. La IA de prueba
   usa epsilon cero y no actualiza ni guarda Q con movimientos humanos.
4. Mostrar episodios del modelo cargado; R recarga el checkpoint disponible.
   Conservar menu, vidas, puntajes, pausa y salida del arcade, sin tomar el
   bloqueo del entrenador de fondo ni escribir la tabla Q.
5. Probar controles, ausencia de aprendizaje al jugar y transiciones reales
   por teclado/clic en DOSBox. Compilar el arcade y actualizar el mapa.

## Plan previo

1. Crear `projects/Arcade_IA/src/NAVIA.CPP`, que incluya el juego real `ARCADE.CPP`.
   Parametrizar por macros vidas y rocas por premio, manteniendo los valores
   del juego humano. Contar las balas emitidas para premiar disparos reales.
2. Entrenar con Q-learning tabular: 504 estados en V2, diez acciones, alpha 0.15 y
   gamma 0.995. Usar raycasts central y laterales sobre las esferas de las
   rocas; discretizar sus distancias y detectar los limites de X y Z.
3. Combinar cinco movimientos (quieto, izquierda, derecha, adelante, atras)
   con disparar/no disparar. Mantener cada accion durante seis pasos reales
   del juego (120 ms); no copiar ni simplificar la fisica del entrenamiento.
4. En esta variante, morir al primer contacto y ganar 100 puntos cada diez
   rocas. Recompensar una bala real con 0.0001, una roca con 0.02 y un premio
   de puntos con 2.0; restar 5.0 al morir. Limitar cada episodio a 60 segundos.
5. Guardar tabla, episodios, decisiones y generador aleatorio en
   `projects/Arcade_IA/logs/ai/NAVIA.Q`, con version, dimensiones y checksum; escribir primero
   un temporal y conservar copia anterior. Anexar metricas a `NAVIA.LOG`.
6. Ofrecer entrenamiento visual continuo, entrenamiento rapido por episodios
   y evaluacion sin aprendizaje con semillas fijas. Comparar contra acciones
   aleatorias sobre las mismas semillas, sin afirmar mejora antes de medirla.
7. Crear lanzador Windows para entrenar, consultar estado y pedir parada con
   guardado. Ejecutar varios episodios reales y dejar un lote entrenando.
8. Probar sensores, recompensas, terminales, actualizacion Q, persistencia,
   reanudacion y reglas del juego humano con Turbo C/DOSBox; actualizar mapa.

## Limites de la version tabular anterior

Es una tabla de decisiones con observacion parcial, sin red neuronal.
No conoce la posicion completa de todas las rocas ni predice sus giros.
El premio positivo al disparo favorece disparar siempre; solo cuenta una
bala emitida y su recompensa es mucho menor que la de una destruccion.
El episodio terminado por tiempo no recibe castigo de muerte. El aprendizaje
no garantiza que cada lote mejore ni que la politica llegue a ser experta.

## Implementacion tabular previa (referencia)

Abrir `projects/Arcade_IA/src/NAVIA.CPP` y pulsar **Ctrl+Shift+B** muestra ahora un
formulario grafico en DOSBox. Escribir la cantidad de episodios adicionales
(predeterminado 100); Backspace corrige, **Enter** inicia y **Esc** cancela
sin modificar el modelo. Se acepta 0 para continuo y hasta 1000000 episodios.
El entrenamiento continua desde `projects/Arcade_IA/logs/ai/NAVIA.Q`; no reinicia la tabla.

La vista inicial es un **panel 2D** con tres rayos y sus tipos, bordes X/Z,
municion y estado codificado; diez acciones y sus valores Q; movimiento y
solicitud de disparo; recompensa, Q anterior, maximo siguiente, objetivo,
Q nuevo y diferencia. La grafica conserva los ultimos sesenta cambios.
Las entradas corresponden al instante de decidir, no al final de la accion.
Son valores aprendidos de Q-learning, no pesos o masas de neuronas.

| Tecla durante el entrenamiento visual | Accion |
| --- | --- |
| P | Pausar o continuar |
| N | Avanzar una decision (hasta seis pasos, 120 ms simulados) y quedar en pausa |
| F | Alternar presentacion de cada decision y modo rapido con muestreo a 10 Hz |
| V | Alternar el panel 2D y la vista 3D con rayos |
| Esc | Guardar y terminar |

Al terminar la cantidad elegida se guarda y aparece un resumen; Enter/Esc
cierra la pantalla. El bloqueo se libera antes de esperar el cierre del resumen.
Si otro entrenador usa el archivo, el programa informa el bloqueo sin tocarlo.
La configuracion grafica solo aparece sin argumentos: los modos de linea de
comandos conservan su funcionamiento. `--watch` comienza en 3D y **V** abre
su panel de solo lectura.

Para probar el modelo con manejo humano, abrir `projects/Arcade_IA/src/ARCADE.CPP` y
pulsar Ctrl+Shift+B. PLAY comienza en manual: el boton superior y **Tab**
alternan MANUAL/IA sin reiniciar la partida; **R** carga el checkpoint mas
reciente y muestra sus episodios. La partida no aprende ni escribe la tabla.
El entrenamiento de NAVIA permanece independiente en segundo plano.
La politica y el lector de checkpoint se comparten en
`projects/Arcade_IA/src/NAVPOL.H`. La version actual usa NAVIA02 y rechaza NAVIA01:
las entradas y las reglas de V1 tienen otro significado.

`projects/Arcade_IA/src/NAVIA.CPP` incluye `projects/Arcade_IA/src/ARCADE.CPP`: usa las mismas
mallas, reservas, movimiento, disparos, colisiones barridas y reciclaje.
Las macros `ARCADE_START_LIVES=1` y `ARCADE_ROCKS_PER_AWARD=10` solo se
aplican al entrenador. El arcade humano conserva tres vidas y cien puntos
por roca. `shotsFired` cuenta balas realmente emitidas, no intentos fallidos.
El entrenador no escribe partidas artificiales en `projects/Arcade_IA/logs/ARCADE.DAT`.

Rocas rojas (40%) y verdes (20%) se destruyen con una bala y cuentan para
puntaje; las grises (40%) absorben la bala y permanecen activas. Todos los tipos
hacen dano por contacto. Cada aparicion elige su tipo sin crear otra malla.
La nave empieza con tres balas disponibles. Destruir una verde repone a tres,
sin acumular mas; destruir una roja no recarga. Tras diez segundos simulados
con cero balas se reponen tres automaticamente. La pausa congela la espera.
El HUD muestra municion/recarga y la leyenda de colores.

Tres rayos consultan las esferas de las rocas activas, con alcance de 360
unidades. El central apunta a +Z y los laterales se abren aproximadamente
12.4 grados. Cada lateral distingue amenaza a menos de 140 unidades o ninguna
amenaza cercana. El central distingue nada o el tipo del primer obstaculo
(rojo/verde/gris) combinado con cerca [0,140) o lejos [140,360): siete valores.
Ademas hay tres estados por eje: interior, borde inferior/izquierdo y borde
superior/derecho; y dos estados de municion: disponible o agotada.
Resultado: 2*7*2*3*3*2 = 504 estados (20 160 bytes de tabla).
Cada uno tiene diez acciones: cinco movimientos por dos opciones de disparo.

Se actualiza la tabla con:

```text
Q(s,a) <- Q(s,a) + 0.15 * [r + 0.995 * max Q(siguiente,a) - Q(s,a)]
```

En una transicion terminal se omite el valor futuro. El tiempo maximo de
episodio es de 3000 pasos de 20 ms. El final por tiempo tambien es terminal,
pero no recibe la penalizacion de muerte. La exploracion baja con el numero
acumulado de episodios: `epsilon = 0.05 + 0.75/(1 + episodios/800)`.

| Evento | Refuerzo |
| --- | ---: |
| Bala emitida | +0.0001 |
| Roca destruida | +0.02 |
| Roca esquivada sin contacto | +0.05 |
| Disparo que deja el cargador en cero | -0.25 |
| Premio de 100 puntos, cada diez rocas | +2.0 |
| Muerte por contacto | -5.0 |

La esquiva se cuenta una sola vez por aparicion cuando toda la esfera de la
roca pasa detras de la esfera de la nave. Un contacto incluso durante la
invulnerabilidad invalida ese premio. Destruir una roca no suma una esquiva.
La esquiva afecta al refuerzo, no al marcador de puntos.

El agotamiento se cuenta una vez al disparar la ultima bala, incluso si una
verde recarga dentro de la misma decision. Esperar en cero o intentar disparar
sin municion no repite el castigo. Una recarga permite otro evento al agotar
el nuevo cargador. La penalizacion se suma a los otros refuerzos de la decision
y aparece en el valor `r` del panel. Se conserva NAVIA02 y el modelo existente.

Las constantes `rewardShot`, `rewardRock`, `rewardPoints`, `rewardDodge`, `rewardDeath`,
`rewardEmptyAmmo`, `aiAlpha` y `aiGamma` estan al comienzo de NAVIA.CPP. La observacion no incluye
el detalle de balas en vuelo, el resto de rocas fuera de los rayos ni la
posicion exacta dentro de una misma franja, numero de balas entre una y tres
ni tiempo restante de recarga. Es una representacion parcial,
por lo que estados numericamente iguales pueden requerir decisiones distintas.

## Archivos del aprendizaje

| Archivo en `projects/Arcade_IA/logs/ai/` | Contenido |
| --- | --- |
| `NAVIA.Q` | Checkpoint principal: tabla Q float32 y cabecera |
| `NAVIA.BAK` | Checkpoint anterior verificado al recuperar |
| `NAVIA.TMP` | Escritura temporal antes de reemplazar el principal |
| `NAVIA.BAD` | Principal corrupto conservado al recuperar una copia valida |
| `NAVIA.LOG` | Metricas por episodio, en texto |
| `NAVIA.LCK` | Bloqueo para evitar dos entrenadores escribiendo a la vez |
| `STOP.AI` | Solicitud de parada al terminar el episodio actual |
| `JOB.JSON` | Estado y procesos del lanzador Windows |

El checkpoint V2 ocupa **20 200 bytes**: cabecera de 40 bytes y 5040 floats
de 32 bits. Guarda version, dimensiones, episodios completos, decisiones,
generador aleatorio y mejor cantidad de rocas. El checksum FNV-1a cubre
cabecera y tabla. La lectura rechaza truncados, dimensiones incompatibles,
valores no finitos o checksum incorrecto; intenta la copia anterior antes de
fallar. No reinicia silenciosamente una tabla corrupta.

Se guarda cada 25 episodios y al salir normalmente. Si se cierra DOSBox a
la fuerza, se conserva el ultimo checkpoint; el LOG puede contener episodios
posteriores que no llegaron a guardarse en Q. El checkpoint es la referencia
para reanudar. Un bloqueo restante tras un cierre anormal se recupera con el
lanzador cuando comprueba que sus procesos anteriores ya terminaron.

Las columnas del LOG, separadas por comas, son:

```text
episodio,rocas,puntos,balas,refuerzo,segundos,muerte,epsilon,decisiones_acumuladas,esquivas,municion_final
```

## Comandos desde PowerShell en la raiz

El lanzador usa Python local, compila con Turbo C/DOSBox y conserva el EXE
en `projects/Arcade_IA/logs/ai/NAVIA.EXE`. No cambia `config/settings.ini` ni el selector habitual.
Por defecto usa 100000 ciclos DOSBox, configurables con `--cycles`.

```powershell
# Continuar desde el checkpoint con otras 5000 partidas en segundo plano.
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --episodes 5000 --background

# Lote de 10000 episodios sin BGI, con mas CPU emulada; reanuda el modelo seleccionado.
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --episodes 10000 --cycles 1000000 --background

# Consultar procesos, checksum, episodios guardados y ultimas metricas.
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --status

# Ver una copia de la politica aprendida; Escape cierra solo esa vista.
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --watch

# Terminar el episodio en curso, guardar y detener el entrenamiento.
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 projects/Arcade_IA/tools/windows/train_arcade_ai.py --stop
```

`--watch` verifica y copia el checkpoint a un montaje temporal, de modo que
puede observarse mientras el entrenamiento continua. La vista congela la tabla
al abrirse; abrirla de nuevo muestra un checkpoint mas reciente. **P** pausa
la vista y **F** alterna tiempo real y ejecucion rapida.

Para entrenar sin limite de episodios usar `--episodes 0 --background`.
Para entrenamiento visual directo, abrir NAVIA.CPP y pulsar Ctrl+Shift+B;
introducir la cantidad en el formulario. Comienza en MAX; **F** alterna la
velocidad y **Esc** detiene. Un entrenamiento de fondo puede actuar como
coordinador de las ventanas visuales adicionales.

Con el entrenamiento detenido pueden ejecutarse `--evaluate 32` y
`--random 32` en el lanzador. Usan las mismas semillas de mundo: la primera
ejecuta la politica sin actualizarla y la segunda elige acciones aleatorias.
No modifican la tabla Q ni el historial arcade.

## Verificacion y mediciones

Vista numerica completa (2026-12-14): AITEST recorre las 70 neuronas de una
red 3x16, sin duplicados, incluyendo ultima salida/sesgo; compara activaciones
con el forward, sesgos con parametros reales y conserva RNG al consultar.
Verifica las tres paginas y el ciclo de cuatro vistas. Las cuatro pruebas
de IA pasaron. El main real mostro las dos paginas de una red temporal 1x8
(30 neuronas), en pausa y solo con valores numericos. Capturas revisadas en
`projects/Arcade_IA/logs/captures/20261214-233318-navia-panel/05d_valores_neuronas_p1.png` y
`05e_valores_neuronas_p2.png`. Su lote de dos episodios se guardo con checksum
valido y conservo la tabla de origen. No acredita manejo con teclado fisico.

Navegacion/bloqueo (2026-12-14): AITEST verifica Arriba/Abajo y Shift+Tab
sin alterar otros campos. Las pruebas Python conservan un bloqueo activo,
uno recreado durante la consulta y los checkpoints; un fallo de consulta no
se interpreta como ausencia de escritor. Se recupero el bloqueo local antiguo
tras verificar ausencia de DOSBox; NAVIA.Q conserva 7075 episodios y checksum valido.
La prueba UI edito los tres campos con flechas, mantuvo el formulario ante
un bloqueo simulado y reintento conservando los valores; entreno dos episodios
de una red 1x8 temporal. Capturas revisadas en
`projects/Arcade_IA/logs/captures/20261214-232422-navia-panel/`. Falta valoracion de teclado fisico.

Red y velocidad (2026-12-14): AITEST comparo el gradiente de una conexion
oculta con diferencias finitas (-0.004), verifico disminucion de perdida,
inferencia determinista sin consumir RNG, persistencia neuronal y seleccion
compartida con ARCADE. Probo las arquitecturas 1x4 y 3x16, validacion de capas,
R/L, MAX/restauracion y calculo de presupuesto/velocidad real. Python verifico
el checksum de NAVNN01 generado por Turbo C.
La suite completa paso 34 pruebas con integraciones DOSBox activadas.
La prueba local `projects/Arcade_IA/logs/verify_navia_ui.py` entreno una red temporal 2x8 en dos
episodios, guardo sus 266 parametros con checksum valido y conservo la tabla
de origen. Se inspeccionaron configuracion, velocidades, 3D y conexiones/
activaciones/sesgos en `projects/Arcade_IA/logs/captures/20261214-231456-navia-panel/`.
La medida MAX vario con la vista y el calculo; no se declara un limite fijo
de velocidad. Estas capturas no son una prueba de fluidez con teclado fisico.

Penalizacion por cargador vacio (2026-12-14): las dos integraciones de arcade
y NAVIA pasaron. AITEST comprueba ultimo disparo, espera e intentos en cero
sin doble castigo, recarga y segundo agotamiento, y verde que recarga dentro
de la misma decision sin perder el evento. No se escribio el modelo real.

Panel 2D (2026-12-14): AITEST comprueba edicion, cantidad vacia/invalida,
limite y cancelacion, captura de entradas antes de mover la nave, trazas
del ajuste terminal/no terminal y controles sin cambios en Q.
La suite completa paso las 34 pruebas con las integraciones DOSBox activadas.
La prueba local `projects/Arcade_IA/logs/verify_navia_ui.py` compilo el main normal y ejecuto
dos sesiones en un montaje temporal: cancelar sin cambiar archivos y entrenar
dos episodios adicionales. La copia paso de 5000 a 5002 episodios, con checksum
valido y bloqueo liberado; el checkpoint real quedo byte a byte identico.
Se revisaron formulario, panel, avance de una decision (361230 a 361231)
y resumen en `projects/Arcade_IA/logs/captures/20261214-224902-navia-panel/`.
Son pruebas por mensajes a DOSBox; no acreditan teclado fisico ni fluidez percibida.

Reglas V2 (2026-12-14): las 34 pruebas pasaron con integraciones DOSBox.
ARCTEST comprueba cargador de tres, intento sin municion, absorcion de la gris,
recarga por verde, espera de diez segundos, pausa y esquiva unica sin contactos.
AITEST comprueba tipos del rayo central, municion en la observacion, premio
de esquiva, rechazo de NAVIA01 y checkpoint NAVIA02 de 20 200 bytes con checksum
comprobado tambien en Python. Las reservas y las 378 caras se conservan.

El entrenamiento V1 termino con guardado normal en 4747 episodios. Su carpeta
completa se conserva en `projects/Arcade_IA/logs/ai-v1-20261214-223736/`. Se inicio una tabla V2
nueva para 5000 episodios: no se trasladan valores entre estados distintos.
Las metricas V1 que siguen son historicas y no evalúan las nuevas reglas.

Turbo C++ 3.00 compilo NAVIA y el arnes `tests/fixtures/AITEST.CPP`.
`tests/test_arcade_ai.py` comprobo sensores centrales/laterales, bordes,
acciones, recompensas, una vida, cien puntos cada diez rocas, actualizacion
Q terminal y no terminal, roundtrip exacto, checksum compartido C++/Python,
recuperacion de copia, bloqueo y evaluacion reproducible sin aprendizaje.
La suite completa paso **34 pruebas** con las integraciones DOSBox activadas.

Primer lote real: cien episodios, 25732 decisiones guardadas y checksum valido.
Se verifico reanudacion y parada por STOP.AI: alcanzo 247 episodios y 61602
decisiones. El segundo inicio leyo esos valores antes de continuar. Las
evaluaciones iniciales sobre las mismas 32 semillas dieron:

| Politica | Rocas medias | Puntos medios | Proporcion de muertes |
| --- | ---: | ---: | ---: |
| Acciones aleatorias | 20.938 | 171.875 | 0.906 |
| Tabla tras 100 episodios | 17.938 | 131.250 | 0.562 |
| Tabla tras 247 episodios | 13.750 | 96.875 | 0.906 |

Estos resultados todavia no demuestran superioridad en puntaje; tampoco
demuestran mejora monotona. Se deja otro lote de 5000 episodios adicionales
en segundo plano, con progreso comprobable mediante `--status` y `NAVIA.LOG`.

Se inspeccionaron dos capturas de la vista con rayos en
`projects/Arcade_IA/logs/captures/20261214-124800-navia/`. La prueba de vista uso un checkpoint
copiado: su contenido permanecio identico y no se escribio ARCADE.DAT.
Las capturas y las pruebas programaticas no acreditan fluidez percibida.
