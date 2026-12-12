# Actualización del entorno DOSBox

## Alcance y pasos

1. Unificar la preparación y ejecución en Python compartido; ofrecer entradas
   separadas en `tools/windows/` y `tools/linux/`, conservando las rutas antiguas.
2. Corregir la tarea de VSCode para preparar `ACTIVE.C`/`ACTIVE.CPP` y `RUN.BAT`
   antes de abrir DOSBox. Detectar DOSBox por PATH, ruta habitual o argumento.
   Conservar el selector DOS FSSEL: abrir el ejecutable preparado, guardar la
   elección en `TURBOC3/FULLSCR.CFG` y después compilar/ejecutar el fuente activo.
   Si falta el EXE, generarlo desde un fuente propio versionado.
3. Mejorar la reinstalación local desde ZIP/carpeta con validación previa y
   reemplazo recuperable. Ejecutarla en Windows con el ZIP de Descargas.
4. Añadir `tools/reset_project.py`: vista previa predeterminada mediante Git y
   borrado con `--apply`; preservar archivos del índice, cambios versionados y Git.
   Incluye archivos ignorados: sin commit o `git add`, los archivos nuevos se borran.
5. Actualizar README e ignorados. Crear `.agents/` siguiendo la guía de Descargas:
   inventario, conexiones con evidencias, contratos, dinámicos, huellas y revisión.
   Los generadores y pruebas permanecen fuera del mapa.
6. Verificar en repositorios temporales el reinicio, instalación y preparación;
   compilar realmente `src/main.c` con Turbo C dentro de DOSBox en Windows.
   Distinguir esta comprobación de interacción gráfica y de ejecución en Linux.

## Diagnóstico inicial

La tarea original invoca directamente DOSBox y llama `RUN.BAT` sin instalarlo
en `TURBOC3/BIN`; el directorio BIN actual no contiene el archivo. Los lanzadores
alternativos preparan RUN.BAT pero exigen `projects/FSSELECT/FSSEL.C`, ausente.
DOSBox está instalado en la ruta habitual de Windows y no está en PATH.
No existe mapa previo. `TURBOC3/` contiene diez archivos heredados versionados:
ignorar el directorio no los retira del índice, y el reinicio debe conservarlos.

La prueba de compilación con errores detectó otro defecto en RUN.BAT: las rutas
usaban `%2%.EXE` y `%2%.OBJ` en lugar de `%2.EXE` y `%2.OBJ`. Se corrigen para
eliminar la salida anterior y ejecutar el nombre real. Se comprueba el código
de error de TCC antes de aceptar la existencia del ejecutable como éxito.

## Límites

La compilación admite una unidad C/C++ activa, no enlaza automáticamente varios
fuentes. Se conserva la tabla 3D compartida y los modelos. Las guías históricas
BGI enumeran ejemplos ausentes y no constituyen prueba del árbol actual.
No se ejecutará el reinicio destructivo sobre el trabajo actual.

## Corrección del selector de pantalla

La primera actualización omitió por error el selector al encontrar su fuente
ausente. Los lanzadores anteriores sí tenían el flujo selector -> configuración
-> compilación -> ejecución. Actualmente no hay `FSSEL.EXE` ni `FSSEL.C` en el
árbol o en el historial disponible; se reconstruye el selector en
`projects/FSSELECT/FSSEL.C`, conservando las rutas `TURBOC3/BUILD/FSSEL.EXE` y
`TURBOC3/FULLSCR.CFG` y el formato `1` completa / `0` ventana.

La ejecución normal reutiliza el EXE, lo compila solo si falta o si su fuente es
más reciente, espera la selección y luego abre la sesión del programa con el
modo elegido. Una marca local confirma que se guardó una selección nueva; cerrar
el selector sin confirmar cancela la compilación, evitando reutilizar un dato
viejo. `--compile-only` y los modos explícitos `--fullscreen`/`--windowed` permiten
trabajar sin interacción. Se actualizarán README, pruebas y mapa.

Validación de esta corrección: `FSSEL.C` y `main.c` compilan con Turbo C en DOSBox
sin errores; una segunda preparación del selector conserva el EXE sin
recompilarlo. Trece pruebas automatizadas cubren también elecciones 0/1,
cancelación y orden selector -> compilación. La interacción real con el menú
y la ejecución en Linux siguen pendientes; las elecciones automatizadas usan
sesiones simuladas, no teclas enviadas al DOSBox real.

## Cuenta regresiva y presentación del selector

Antes de modificar FSSEL se revisó su fuente y se buscaron copias por nombre en
las carpetas vecinas de DOSBox; no se localizó el diseño original. Se añadirá
un cuadro centrado con borde, sombra, opciones resaltadas y estado visible.
Se usará una espera de cinco segundos, definida por `AUTO_SECONDS` en el fuente:
sin teclado se aceptará el modo leído de FULLSCR.CFG; cualquier tecla detendrá
la cuenta y dejará la selección manual. Si no hay configuración válida, se
mantiene el valor previo por defecto: pantalla completa.

El tiempo se medirá con el reloj DOS y se tratará el cruce de medianoche. El
bucle esperará entre consultas y redibujará solo al cambiar estado, evitando
espera activa y parpadeos. Se comprobará la aceptación automática real en
DOSBox para ambos valores guardados y se actualizarán README y mapa.

Se ejecutaron catorce pruebas con `VSBOX_TEST_DOSBOX=1`: la integración real
abrió copias del selector en dos montajes temporales, esperó sin teclado y
comprobó el resultado y la marca para 0 y 1. La configuración de este proyecto
no se modificó. La estética se cambió mediante código de texto DOS; no se ha
recuperado ni afirmado reproducir exactamente el diseño antiguo.

## Redibujado al cambiar de opción

Se verificó que cada tecla activaba `changed` y volvía a llamar `draw_menu`,
incluyendo `clrscr` y la reconstrucción completa del marco. Se separarán las
opciones: el marco se dibujará solo al iniciar, las flechas repintarán sus dos
filas únicamente si cambia la elección y el estado conservará su actualización
independiente. Se añadirá una prueba DOS con teclas simuladas que ejecute el
fuente real y cuente las limpiezas de pantalla; debe haber exactamente una.

Validación: quince pruebas correctas con `VSBOX_TEST_DOSBOX=1`. La prueba DOS
compila el fuente real incluido por `tests/fixtures/SELKEY.C`, simula Abajo,
Arriba, Arriba y Enter y registra una limpieza y seis filas de opciones
repintadas: dos iniciales y dos por cada cambio efectivo. La flecha repetida
no redibuja. Las pruebas reales de aceptación automática 0/1 también pasan.
El teclado de esta regresión está simulado dentro del programa DOS; no se
afirma una comprobación manual de las teclas en la ventana de Windows.

## Mapa del estado y flujo de ejecución actual

Se contrastaron la tarea de VSCode, las entradas por sistema, `tools/build.py`,
FSSEL, RUN.BAT, DOSDATE y el ejemplo principal. Se ampliará el mapa vigente
con el recorrido ordenado desde Ctrl+Shift+B hasta la comprobación final del
resultado, incluyendo selector, cancelación, rutas locales, flags y errores.
Estos datos se mantendrán en el generador para no perderlos al republicar.
Los archivos generados e instalados seguirán separados del inventario de fuentes
y descritos mediante contratos. No se modificará la lógica de ejecución.

## Configuración, licencias y salidas

Antes de modificar se revisaron las entradas Python, el selector DOS, el
instalador, la exportación y las pruebas. Se creará `config/settings.ini` con
selector activable, plazo de espera y ruta DOSBox opcional. La preferencia local
pasará de TURBOC3 a `config/FULLSCR.CFG`, migrándose si existe; no se publicará.
Los procesos DOSBox trabajarán desde logs para que stdout/stderr de SDL y las
salidas de compilación se generen allí. Los registros viejos de la raíz se
conservarán en un subdirectorio de logs.

Se moverán íntegros los textos legales a licenses. La versión y el historial
se integrarán en README; la exportación leerá la versión de ese documento.
Se actualizarán referencias, mapa, pruebas y la copia pública preparada.

Validación de esta organización: diecinueve pruebas correctas con DOSBox,
incluidas migración de preferencia, selector desactivado y captura de salidas.
Se compiló main.c con la nueva disposición; las cuatro salidas se verificaron
en logs y no reaparecieron en la raíz. Los textos legales se movieron sin
alterar el contenido del usuario.

## Validación realizada en Windows

- Reinstalación desde el ZIP local de Descargas con `--force`.
- Compilación real de `src/main.c` con Turbo C dentro de DOSBox, sin errores.
- Un fuente deliberadamente erróneo devuelve fallo, elimina el EXE anterior y
  no deja marca `OK`.
- Un programa C++ temporal con nombre y carpeta con espacios incluye un header
  local, se compila, se ejecuta y escribe una marca comprobada desde Python.
- El lanzador BAT anterior también compila `src/main.c` mediante la entrada nueva.
- Las pruebas de limpieza utilizan repositorios temporales; en este proyecto
  únicamente se ejecutó la vista previa. No se comprobó interacción gráfica del
  visor ni se ejecutó el entorno en una máquina Linux.
