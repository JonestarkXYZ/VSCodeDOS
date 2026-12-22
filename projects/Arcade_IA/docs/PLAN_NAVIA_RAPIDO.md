# Plan de entrenamiento rapido y dirigido de NAVIA

Solicitud: ejecutar el aprendizaje sin ventanas, centralizar las experiencias,
ampliar la memoria y practicar encuentros controlados. No ejecutar pruebas,
compilaciones, benchmarks ni entrenamientos durante esta implementacion: la
validacion funcional y de comportamiento la realizara el usuario.

## Cambios previstos

1. Incorporar L/v11 al simulador y al aprendiz nativo existentes: 21 entradas,
   cinco teclas independientes y valor interno; sectores, vidas recuperables,
   puntuacion y recompensas compatibles con el entrenador DOS. Conservar los
   formatos anteriores y permitir importar explicitamente un L*.Q existente.
2. Usar un aprendiz central con simulacion numerica por lotes, replay amplio,
   actualizaciones ligadas a transiciones y evaluacion sin exploracion. Guardar
   pesos, red objetivo, memoria, RNG, escenas y progreso para reanudar.
3. Introducir ejercicios de paredes/esquinas, esquiva, punteria/recarga y mezcla,
   con posiciones variables y partidas mixtas presentes desde el inicio. Medir
   resultados de cada habilidad antes de progresar; mantener validacion normal
   y holdout independientes. Registrar bloqueo en paredes, inversiones y teclas.
4. Abrir el entrenador nativo por defecto al ejecutar NAVIA desde VSCode. Mantener
   --legacy para la interfaz DOS historica y --native-v9 para el flujo anterior.
   El entrenamiento nuevo no usa renderer ni limita su velocidad por observador.
   Las evaluaciones numericas son explicitas y usan epsilon cero.
5. Optimizar el flujo DOS conservado: nucleo dinamico solo en entrenamiento,
   trazas de actores solo al dibujar y geometria de sectores calculada una vez
   por observacion. Conservar bloqueos, transacciones y recibos existentes.
6. Actualizar guia, configuracion y mapa de archivos/conexiones verificadas.

## Criterios y limites

- Separar los resultados nuevos en logs/ai/native11; no reinterpretar v9/K/v10.
- Un cambio en la actualizacion por lotes no equivale a SGD online en el mismo
  orden. Mantener el objetivo Q, acotacion y coeficientes de L/v11 y documentar
  la diferencia. No prometer convergencia ni una multiplicacion de rendimiento.
- Ampliar replay en Python; no intentar reservar megabytes dentro de Turbo C.
- No premiar permanecer siempre en el centro ni imponer un piloto por reglas.
  Los ejercicios permiten aprender a salir de paredes sin sustituir la politica.
- Exportar con cabecera NAVNN09 y checksum existente. Desplegar solo un candidato
  aprobado por validacion y holdout, conservando respaldos del modelo anterior.
- No ejecutar comprobaciones funcionales por peticion del usuario. Publicar el
  mapa significa generar documentacion; no acredita pruebas aprobadas.

## Decision de compatibilidad del juego

La simulacion nueva cuenta cien puntos por roca, igual que ARCADE, de modo que
la velocidad de obstaculos progresa con el puntaje real del juego. El antiguo
NAVIA DOS contaba cien puntos cada diez rocas. Su recompensa espaciada de +2
cada diez destrucciones se conserva aparte del puntaje; el formato L/v11 no
cambia. Esta diferencia intencional requiere validacion manual contra ARCADE.

## Informe al finalizar

Mostrar y guardar un resumen de la red actual y del mejor candidato: puntaje
medio, mediana, minimo y maximo observados, cantidad de partidas, limite de
tiempo, supervivencia y bloqueo en paredes. Informar las habilidades pendientes,
la aprobacion de validacion/holdout y si ARCADE usa ese candidato. El maximo
observado no es un techo garantizado ni una prediccion para partidas ilimitadas.
Al parar antes de evaluar, indicar que los datos son anteriores o que faltan;
no atribuir al aprendiz actual los resultados del mejor historico. No ejecutar
pruebas ni entrenamientos durante esta modificacion.

## Progreso de consola sin acumulacion

Mostrar el step de esta ejecucion, objetivo y porcentaje, ademas de decisiones
historicas, episodios, velocidad, exploracion, fase y ultima evaluacion. Refrescar
un mismo panel como maximo una vez por segundo; indicar cuando se evalua o guarda.
Con --episodes, el porcentaje corresponde a episodios; con cero, indicar que no
hay limite. Separar el redibujado de consola del registro de texto cada cinco
segundos. En salidas redirigidas o ejecucion en segundo plano, escribir texto
normal sin controles de terminal. Conservar el informe final y los checkpoints.
No ejecutar pruebas ni entrenamientos durante este cambio.

## Siguiente tanda: ocho horas y recuperacion de habilidades

1. Aceptar steps=0 en native11 y --steps: sin limite de decisiones. Usar
   time_hours=8 para limitar por tiempo real de esta ejecucion, incluidos carga,
   evaluacion y guardado; time_hours=0 significa parada manual. Los pasos
   positivos y --episodes conservan sus limites. Mostrar cuenta regresiva.
   En modo por tiempo/manual, la paciencia no debe finalizar antes la tanda.
2. Atender Ctrl+C, --stop y vencimiento tambien durante evaluaciones. Conservar
   solo grupos completos de mediciones; guardar LAST atomico antes del informe.
   No iniciar holdout al detenerse por peticion o vencimiento del tiempo.
3. Reemplazar la barrera relativa que anclaba BEST a una red casi inmovil:
   permitir mejoras de utilidad con limite absoluto de bloqueo del 25 %,
   conservando supervivencia, comparaciones emparejadas y holdout. Dar prioridad
   a candidatos elegibles y con habilidades confirmadas, sin degradar uno aprobado.
4. Repartir ejercicios por deficit observado y exigir dos mediciones consecutivas
   satisfactorias de todas las habilidades antes de declarar dominio. Reforzar
   exploracion de ejercicios sin introducirla en evaluacion ni ARCADE.
5. Anadir senales cortas solo en entrenamiento: recuperar margen de pared y mover
   la nave hacia el pickup. Esperar inmovil o el movimiento del pickup no pagan.
   Conservar reglas, sensores y recompensas de partidas normales L/v11.
6. Versionar las reglas como lessons2. Al reanudar lessons1, respaldar archivos,
   conservar pesos, objetivo, RNG y contadores, y retirar del replay unicamente
   las experiencias de paredes/recuperacion cuya recompensa cambio. Reiniciar
   esas escenas y exigir evidencia nueva para desplegar; no convertir formatos DOS.
7. Actualizar guia, configuracion y mapa. No ejecutar pruebas, compilaciones,
   evaluaciones ni entrenamiento: el usuario realizara la comprobacion.

## Parada inesperada y ejecucion solicitada de ocho horas

El usuario autoriza ahora iniciar NAVIA durante ocho horas. La tanda anterior
guardo state=failed a los 147 segundos, con tiempo restante; no fue un limite.
Registrar excepcion y traceback dentro de la redireccion de stderr y en STATUS,
conservar el guardado final, y reanudar en segundo plano con captura permanente
de stdout/stderr. Revisar el error real si se repite, corregirlo y confirmar que
el proceso progresa con limite de 28800 segundos antes de terminar el chat.
No iniciar suites de pruebas ni compilaciones; esta es la ejecucion solicitada.
El proceso en segundo plano supero el millon de steps adicionales y los 147 s
del fallo anterior, sin excepciones registradas durante esa observacion inicial.
La causa exacta de la excepcion anterior no quedo registrada y no se atribuye
sin evidencia. La captura nueva permitira diagnosticar cualquier recurrencia.

## Fallo confirmado al revisar la tanda

El registro identifica PermissionError/WinError 5 al reemplazar STATUS.json.tmp
por STATUS.json desde cancelled/show/status. La tanda duro 1118 segundos y
guardo LAST con 59708544 decisiones; no completo ocho horas.
Antes de la proxima ejecucion: incorporar reintentos acotados para reemplazos
atomicos bloqueados por Windows (errores 5/32/33), comunes a JSON, modelos y
checkpoints. Si solo STATUS sigue bloqueado, conservar el estado en memoria,
avisar en stderr con frecuencia acotada y reintentar en el siguiente refresco;
ese archivo informativo no debe abortar aprendizaje ni guardado de LAST.
Mantener fallos de checkpoints y otros errores visibles; no escribir archivos
de destino a medias ni ocultar errores de disco. Actualizar guia y mapa.
No iniciar otra tanda ni ejecutar suites durante esta revision de resultados.

## Ajuste automatico acotado del feedback

Solicitud: entrenar bloques de muestras, evaluar varias rondas y ajustar poco
a poco feedback positivo/negativo segun mejore la politica. Implementar sin
iniciar entrenamiento ni suites durante esta modificacion.

- Mantener fisica, sensores, puntaje y utilidad de evaluacion fijos. Usar semillas
  de ajuste separadas de validacion y holdout, epsilon cero y comparaciones
  emparejadas; exigir mejora de utilidad y proteger puntos, vida, bloqueo y muertes.
- Bloques iniciales de 1000000 transiciones; tres rondas de 24 partidas. Ajustar
  un multiplicador cada vez un 10 %, en rango 0.5..3, conservando el signo de
  todas las recompensas y penalizaciones. Son parametros configurables en INI.
- Capturar pesos/objetivo aceptados. Si mejora, aceptar y seguir esa direccion;
  si no, recuperar la politica aceptada y probar direccion contraria. Tras dos
  rechazos, reducir el paso y cambiar de coeficiente. Contadores de trabajo no
  retroceden; las escenas/RNG siguen avanzando y las habilidades se remiden.
- Cada cambio de feedback o recuperacion vacia replay: sus recompensas escalares
  no se pueden reinterpretar como si se hubieran calculado con otros coeficientes.
  No borrar pesos ni contadores existentes al incorporar el ajuste al checkpoint.
- Guardar busqueda, limites, coeficientes y politica aceptada dentro de LAST,
  incluso en Ctrl+C durante una prueba. Mostrar resumen en STATUS/panel/informe
  y registrar decisiones de busqueda en FEEDBACK.jsonl. BEST conserva evidencia
  de los coeficientes usados y sigue requiriendo habilidades y holdout intactos.
- Distinguir esta busqueda heuristica de una demostracion causal o garantia de
  mejora: aprender durante el bloque tambien influye en el resultado observado.
  El ajuste tiene coste de evaluacion y no puede prometer mas velocidad bruta.

Aclaracion del usuario: ejecutar primero calibracion del feedback y despues
entrenamiento final con los coeficientes elegidos fijos. Limitar calibracion a
18 pruebas o una hora activa, lo que ocurra primero; las ocho horas totales
incluyen ambas fases. Conservar la mejor politica aceptada para iniciar la fase
final y escribir FEEDBACK_BEST.json. Al reanudar una fase final no recalibrar.
"Mejor" significa el mejor de los conjuntos probados, no un optimo garantizado.

## Revision de la tanda completa del 20 de diciembre: lessons4

Evidencia leida, sin ejecutar simulaciones: 28800 s, 175199360 transiciones
nuevas, 3500 evaluaciones y 7854 s midiendo (27 %). BEST obtuvo 462.5 puntos
y 52.19 s; la ultima medicion 278.125 puntos y 38.42 s. En esta ultima, el
70.82 % de acciones combina las dos direcciones verticales opuestas. Los siete
ajustes completos de feedback fueron rechazados; la busqueda redujo su paso
global al cambiar de factor y no recorrio todos los coeficientes.

1. Mantener formato NAVNN09, sensores, fisica y decodificador de modelos antiguos.
   En el aprendiz nuevo proyectar las filas de salida de cada eje a pesos
   opuestos. Los sesgos comparten un margen negativo minimo .02, conservando
   un desplazamiento aprendido: no pueden activar ambos sentidos y existe una
   zona de reposo. La misma red exportada conserva esta propiedad en ARCADE,
   sin cambiar su lector. Evitar opuestos sin eliminar quieto y movimientos axiales.
   Explorar solo las 18 combinaciones fisicas (nueve movimientos y disparo).
2. Versionar entrenamiento como lessons4. Antes de migrar respaldar checkpoints,
   informes y feedback; recuperar pesos/objetivo de BEST compatible si existe,
   conservar contadores historicos y RNG de LAST, proyectar controles y vaciar
   replay. Reiniciar mediciones, referencias y calibracion; no reutilizar como
   evidencia actual evaluaciones de pesos anteriores a la proyeccion.
3. Reducir tasa y reutilizacion de muestras por transicion; mantener tasa efectiva
   en checkpoint. Recuperar pesos/objetivo de BEST actual tras tres evaluaciones
   consecutivas de regresion significativa, reducir tasa hasta un minimo y
   vaciar replay. Conservar contadores y registrar recuperaciones en STATUS,
   checkpoint y registro. No retroceder a candidatos con otro perfil de feedback.
4. Evaluar cada 500000 transiciones, conservando 32 partidas y 16 por habilidad;
   no abaratar criterios de aprobacion ni ejecutar holdout al vencer ocho horas.
   Medir contradicciones de controles y mostrar recuperaciones/tasa efectiva.
5. Usar bloques de feedback de 250000 transiciones. Cada factor conserva un paso
   propio; reducirlo solo despues de probar ambas direcciones del mismo factor.
   Dar una primera vuelta completa antes de afinarlo. Registrar cobertura por
   factor; no confundir rechazos o ausencia de mejora con un optimo demostrado.
6. Actualizar guia, mapa principal y submapas mediante publicador/verificador.
   Revision estatica y de diferencias solamente: sin pruebas, compilacion DOS,
   evaluaciones ni entrenamiento, segun indicacion del usuario. Hacer commit
   de fuentes/configuracion/documentacion/mapas, conservando datos entrenados.

## Reanudacion de feedback sin reiniciar por una migracion

El arranque observado de lessons4 tiene fase calibration, mientras el LAST de
su respaldo before-lessons4-stability conserva phase=final y siete pruebas
rechazadas tras una hora. migrate_stability eliminaba feedback junto con las
mediciones. Corregir antes de modificar el controlador:

- Conservar coeficientes, fase, contadores, tiempo activo, coordenada/direccion
  y transiciones restantes de la prueba al convertir feedback format1 a format2.
  Usar parametros de busqueda guardados, sin reiniciar por los nuevos defaults.
- Final sigue final. Calibracion pendiente conserva LAST y su prueba, en lugar
  de tomar BEST ajeno a ella. Proyectar tambien su politica aceptada; si cambia
  el contrato de acciones, remedir solo la referencia antes de continuar el
  bloque restante. No comparar con metricas de pesos previos a la proyeccion.
- Reparar una sola vez la migracion ya realizada, usando su ruta de respaldo:
  si ese checkpoint tenia final y el actual sigue calibrando por el reinicio,
  recuperar politica aceptada actual, feedback final anterior y contadores.
  Respaldar antes; vaciar replay e invalidar mediciones de la prueba descartada.
- Guardar trazabilidad dentro de LAST y explicar fase/progreso al arrancar.
  No tocar checkpoints del proceso abierto ni detenerlo desde esta revision.
  Actualizar guia, mapas/submapas y commit. Sin ejecutar entrenamiento ni pruebas.

## Lessons5: salir de la inmovilidad y conservar habilidades

Primer commit solicitado: guardar el cambio del usuario time_hours=1 antes de
corregir. Evidencia: 519400448 pasos en ocho horas, 1048 evaluaciones con paredes
siempre 0 %, ultima politica sin movimiento 81.86 %, ocho vueltas al mismo BEST.

1. Mantener fisica, sensores, modelos DOS y evaluaciones. Solo en entrenamiento,
   penalizar tiempo y fracaso de ejercicios; recompensar progreso por cada eje de
   pared para que una esquina no oculte avances parciales. No penalizar esperar
   en una partida normal. Los cuatro ejercicios estaran disponibles desde el
   inicio, con cuota normal y prioridad por deficit/fase conservadas.
2. Anadir perdida auxiliar supervisada solo a muestras de paredes. Derivar el
   movimiento de las posiciones observables existentes, sin entradas ocultas:
   alejarse hasta 16 unidades de cada limite y dejar neutral el eje resuelto.
   Ajustar pesos durante fit; nunca sustituir acciones en evaluacion ni ARCADE.
   wall_guidance configurable, por defecto .5; conservar TD y proyeccion legal.
3. Separar SKILLS.npz de BEST de juego. Guardar progreso de habilidades tras dos
   mediciones mejores, paredes >=80 % y limites de utilidad/vida frente a BEST.
   Ordenar por habilidad mas debil, cantidad dominada y media. Recuperar solo
   desde esta ancla del mismo contrato/feedback, nunca desde un BEST con paredes
   0 %. No recuperar por una caida de puntaje moderada mientras hay progreso
   de habilidades; si se pierden habilidades o hay regresion sostenida, restaurar
   SKILLS y conservar hitos del curriculum. Reducir tasa solo por regresion de juego.
4. Versionar lessons5 y respaldar antes de migrar lessons1..4. Conservar politica,
   contadores/RNG y calibracion de LAST, incluida fase final; levantar una vez la
   tasa reducida para el nuevo metodo. Filtrar solo replay de ejercicios cuyas
   recompensas cambian; conservar experiencias normales. Invalidar seleccion y
   mediciones actuales, no desplegar con evidencia anterior. Guardar ancla y
   estado de seleccion en LAST; informar inmovilidad, guia y recuperaciones.
5. Actualizar guia, mapas y submapas, publicar/verificar y hacer segundo commit.
   No ejecutar suites, compilaciones, simulaciones, evaluaciones ni entrenamiento.
   Conservar time_hours=1 elegido por el usuario; medir resultados en su siguiente tanda.

## Panel visible y finalizacion explicita

STATUS conserva la cuenta regresiva, pero el panel de once filas ignora el alto
de la terminal. La tanda de una hora termino y guardo LAST y RESULTADO; el usuario
no distingue el cierre. El feedback guardado sigue final: 18 rechazos y nueve
coeficientes en 1. Conservar los cambios de color locales ya presentes.

1. Limitar el panel al alto disponible y reservar la fila del cursor. Priorizar
   tiempo, steps y feedback. Conservar todos los detalles sin ANSI en el log.
2. Mostrar coeficientes elegidos, aceptaciones/rechazos y ajuste activo, si existe.
   No reiniciar calibracion. Distinguir guardado en curso de cierre completado.
3. Actualizar guia y mapas/submapas; revision estatica sin pruebas ni ejecuciones
   del entrenador. No modificar checkpoints, modelos ni configuracion horaria.

## Adaptacion continua ante estancamiento

Solicitud: alternar bloques de aprendizaje, evaluacion y ajustes conservados o
revertidos, sin depender de revisar manualmente cada tanda. Mantener contratos
DOS, fisica y feedback inicial reanudable; no ejecutar pruebas ni entrenamiento.

1. Anadir un controlador versionado independiente en LAST, compatible con
   lessons5 existentes. Usar evaluaciones periodicas para detectar varias
   mediciones sin avance; primero reforzar ejercicios debiles sin eliminar repaso.
2. Si persiste el estancamiento, comparar control y candidato desde el mismo
   checkpoint completo: pesos/objetivo, replay, RNG, escenas y curriculum.
   Entrenar igual numero de transiciones y con igual exploracion; cambiar solo
   tasa o un factor de feedback. Si cambia feedback, vaciar replay en ambas
   ramas. Mantener contadores de trabajo auxiliar separados de la trayectoria
   principal y no confundirlos con pasos validados del aprendiz guardado.
3. Evaluar base y ambas ramas sin exploracion en semillas de ajuste separadas
   de validacion, calibracion inicial y holdout. Exigir progreso emparejado y
   conservar habilidades dominadas, vida, puntaje y bloqueo con limites fijos.
   Aceptar candidato si supera control; si falla, continuar control seguro;
   si ambos empeoran, conservar base. Nunca ajustar criterios para aprobar.
4. Guardar ramas atomicamente y registrar su identidad/estado antes de avanzar.
   Ctrl+C o limite horario conserva el experimento parcial y LAST; reanudar
   continua ese punto. Acotar intentos y tiempo auxiliar por ejecucion; agotar
   ese presupuesto cancela la prueba con seleccion segura y sigue aprendizaje.
5. Publicar decisiones, pasos auxiliares, coeficiente/tasa en prueba y presupuesto
   en STATUS, panel, ADAPTIVE.jsonl e informe. Adoptar feedback no repite su
   calibracion inicial y renueva anclas incompatibles solo tras medir de nuevo.
6. Documentar opciones INI y limites; actualizar mapa y submapas. Revision
   estatica y publicacion/verificacion del mapa, sin suites ni simulaciones.

## Tanda autorizada de ocho horas desde VSCode

El usuario solicita commit y ejecucion real, sin suites de pruebas. Configurar
steps=0/time_hours=8 y ampliar el presupuesto adaptativo a 1.2 horas (15% del
total), con hasta 96 comparaciones. Todo cuenta dentro de las ocho horas.
Crear tarea dedicada de VSCode usando el lanzador Python local, actualizar
guia/mapas, hacer commit y ejecutar esa tarea en una terminal del editor.
Verificar STATUS, PID y avance de steps/cuenta regresiva antes de finalizar;
no cerrar el proceso ni esperar a completar la tanda en esta conversacion.

## Lessons6 y selector de entrenamientos para ARCADE

Evidencia: tanda completa, 936 mediciones, esquiva 25% y recuperacion 6.25%
sin avance. Las 96 comparaciones insistieron en curacion/dano/muerte o el mismo
aumento de tasa. Cargar modelo en ARCADE solo relee NET.CFG; LAST no aprobado
no se despliega automaticamente, ni existe un listado de checkpoints DOS.

1. Crear lessons6 conservando sensores/controles y formato NAVNN09. Respaldar y
   continuar LAST y feedback final; filtrar replay de ejercicios, invalidar sus
   mediciones/anclas anteriores y recuperar una tasa util para el metodo nuevo.
   Esquiva usa obstaculos indestructibles; recuperacion exige alinearse con una
   vida desplazada lateralmente. Mantener validacion sin exploracion y holdout.
2. Ensenar movimiento solo al entrenar con las observaciones disponibles: ayuda
   de paredes limitada a ejes necesarios, esquiva hacia un lado libre y recogida
   de vida segun sectores. No introducir piloto automatico ni sensores ocultos.
3. Rotar habilidades debiles, ampliar propuestas de tasas/factores y bloques tras
   rechazos. Mantener comparaciones parejas, limites, persistencia y presupuesto
   dentro de las ocho horas. Reservar margen para una evaluacion del estado final
   sin rebasar el limite; interrupciones siguen priorizando el guardado.
4. Exportar catalogo DOS 8.3 independiente de NET.CFG: ultima red, BEST, SKILLS y
   tandas archivadas. Seleccion manual persistente, etiquetas experimentales y
   lista paginada en ARCADE. No sobrescribir el modelo aprobado al elegir otro.
   Publicar tambien los checkpoints actuales ya guardados sin entrenar/evaluar.
5. Actualizar guia y mapas/submapas. Solo revision estatica y mapa; sin pruebas,
   compilacion DOS ni inicio de otra tanda en esta revision.
   Incluir NAVCAT.H en las listas de copia de los arneses DOS existentes para
   mantener sus dependencias; no agregar casos ni ejecutar esos arneses.

## Tres frentes y diagnostico F3: M/v12

1. Conservar L/v11, ocho sectores y colisiones fisicas. Anadir dos sondas
   paralelas +Z desde las puntas nominales de alas (x=+/-14.56, z=-9.36,
   nave.obj por escala 5.2). Mantener distancia conservadora, radio de colision
   y margen de ocho unidades. Fisica y sensores Python/DOS deben coincidir.
2. M/v12 usa NAVNN10, 25 entradas y M*.Q en native12; L/K no cambian sus
   entradas ni protocolos DOS. Transferir explicitamente los pesos L al primer
   M con columnas nuevas cero, sin replay/escenas/metricas antiguas; conservar
   feedback y el original. Separar referencias y volver a medir habilidades.
3. F3 alterna diagnostico solo visual: sensores de la politica cargada, origen
   de sondas, sectores, esferas reales de colision y limites. Con persona sin
   politica, mostrar la geometria M identificada como previsualizacion.
   No cambiar colisiones, acciones ni aprendizaje al alternar F3.
4. Ampliar lectores/exportacion/catalogo a M y mantener seleccion de redes L.
   El entrenamiento habitual sera native12, ocho horas; --native-v11 conserva
   el flujo anterior. Mantener NAVIA DOS --legacy en L/v11, sin inventar un
   protocolo nuevo de experiencias o live. Actualizar guias/mapas, sin pruebas,
   compilacion DOS ni entrenamiento durante esta revision.

## Inicio elegido, nombres por fecha y reinicio de nueve horas

1. Antes de aprender, terminal elige continuar una IA guardada o crear una
   desde cero; mostrar modo, origen y fecha. --new/--resume permiten hacerlo
   explicitamente sin preguntas; sin terminal no asumir una respuesta.
   Retirar transferencia L->M automatica: solo se permite si elige continuar.
2. Catalogo visible solo por fecha/hora, sin BEST/SKILLS/EXP o jerarquia de
   calidad. Publicar LAST y una copia por tanda; mantener anclas tecnicas
   internas para el aprendizaje, sin ofrecerlas como IAs distintas al jugar.
3. Peticion explicita del usuario: respaldar el ultimo LAST completo con su
   exportacion e informes fuera de logs/ai, verificar copias y registrar hashes.
   Solo despues eliminar las otras IAs/estados de entrenamiento y selecciones
   obsoletas dentro de logs/ai, conservando fuentes, recursos, puntajes y EXE.
   Registrar rutas concretas antes de borrarlas y comprobar su contencion.
4. Publicar solo el respaldo ultimo con fecha/hora y seleccionarlo en ARCADE.
   Configurar native12 en steps=0, time_hours=9, inicio desde cero como opcion
   recomendada. No iniciar la tanda; el usuario la ejecutara. Mantener Ctrl+C,
   guardados y presupuesto adaptativo dentro del tiempo. Actualizar guias/mapas
   y revisar estaticamente; sin pruebas ni compilacion DOS.
   Resultado de la operacion: respaldo verificado; revision automatica rechazo
   tanto borrar carpetas como borrar solo archivos. No se ejecuto eliminacion.
   Se preparo script manual con hashes y lista concreta, y se redujo el catalogo
   a la ultima fecha sin afirmar que los pesos antiguos hayan desaparecido.
# Revision posterior a las nueve horas de M12

Plan autorizado: guardar primero el arbol vigente y terminar con otro commit.
No ejecutar pruebas, compilacion DOS ni entrenamiento durante esta revision.

- Crear N/v13 aislado en native13: siete rayos exactos, tres paralelos al frente
  (centro y alas), dos diagonales y dos laterales; sin sensores posteriores.
  Mantener el radio fisico de colision, distinguir en F3 la esfera de deteccion
  y unir cada impacto al objeto responsable. L/M conservan su interpretacion.
- Restringir N a izquierda, derecha, reposo y disparo en exploracion,
  aprendizaje, simulador e inferencia DOS. Adaptar ejercicios de paredes,
  punteria y recogida a esa libertad de movimiento. No convertir pesos M/L.
- Desactivar en N la calibracion y las ramas de ajuste costosas; conservar
  mediciones y repaso por deficit. Restaurar solo ante deterioro contrastado,
  con espera y limite por ancla; no reducir repetidamente la tasa por restaurar.
- Actualizar lectores, catalogo, documentacion y mapas/submapas manteniendo IDs.
  Comprobar solo sintaxis/configuracion, diferencias y coherencia del mapa.

## Laboratorio de rayos y contacto (revision siguiente)

El usuario autoriza ahora compilacion, escenas controladas y capturas reales.
Antes de modificar la fisica o reinterpretar redes, contrastar tres medidas:
rayo fino contra esfera del objeto, sensor predictivo contra esfera ampliada,
y contacto actual con sweptHit usando los radios fisicos conjuntos.

- F6 en partida/pausa alternara fondo negro con solo sensores e hitboxes.
- ARCADE --debug abrira un laboratorio congelado: nave desplazable en X,
  roca seleccionable/editable en XYZ, escala fisica coherente, recarga desde
  archivo y paso fisico manual. Nunca entrenara ni escribira puntajes/redes.
- --debug-capture cargara una escena y guardara BMP/mediciones del render BGI
  real antes de salir. Contrastar deteccion lejana, rayo que pasa fuera de la
  esfera visible, tangencia/contacto, separacion y limites de movimiento.
- Mantener el contrato N13 de anticipacion y los modelos M/L originales salvo
  que la evidencia demuestre un error geometrico. Identificar prediccion y
  contacto con colores/rotulos distintos; no llamar choque a una deteccion.
- Actualizar guias, mapas y submapas y hacer commit al terminar.

Resultado de la revision geometrica: la deteccion lejana del ala es la
interseccion predictiva ampliada, no contacto fisico. Se encontro y corrigio
ademas un falso libre en tangencia por direccion decimal/no unitaria. El
solucionador usa doble precision, norma explicita y origen dentro/en esfera,
con paridad NumPy. Se incorporaron laboratorio M/N, F6 y capturas BGI/LOG.
La validacion completa utiliza catorce escenas y cuadratica independiente;
las pruebas focalizadas cubren geometria N y F6/reglas del juego en DOS.

## Vista cenital del laboratorio

Cambiar solo la presentacion del laboratorio: proyeccion plana X/Z, igual
escala en ambos ejes y sin perspectiva. Mallas y sensores comparten esa
proyeccion. Sustituir el rectangulo de movimiento por el segmento X permitido
en el laboratorio/N; conservar el rectangulo solo en politicas anteriores
que realmente admiten Z. Revisar una captura de geometria y otra con mallas,
sin cambiar fisica, entradas de sensores ni aprendizaje.
