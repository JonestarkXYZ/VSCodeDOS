# Objetos 3D en movimiento con Turbo C, BGI y DOSBox

## Prueba perceptual 2: esperar antes de reutilizar la pagina anterior

Resultado comunicado de la prueba 1: persiste el defecto. El usuario describe
poses que parecen alternar entre avanzar y retroceder en todas las caras
visibles. Esto orienta la siguiente prueba hacia la presentacion de paginas;
no demuestra por si solo que el reloj o la geometria retrocedan.

Plan: conservar 30000 ciclos, 25 FPS, velocidad angular y renderer. Despues de
`setvisualpage`, esperar al siguiente retrazo antes de reutilizar la pagina
anterior. Mantener el instante de presentacion y su plazo antes de esa espera
para que esta consuma el presupuesto existente de 40 ms.

Fundamento: la direccion de inicio VGA se aplica en un limite de cuadro;
escribirla despues de ese limite puede aplazar el cambio. Reutilizar antes
la pagina anterior puede alterar una imagen que aun se esta mostrando.
Referencia: [Michael Abrash, capitulo 23, Page Flipping](https://github.com/jagregory/abrash-black-book/blob/master/src/chapter-23.md).
Es una hipotesis sobre esta ejecucion: no se ha inspeccionado internamente
la rutina BGI para afirmar que esa sea la causa concreta.

Verificacion prevista: compilacion real con Turbo C, mapa actualizado y
evaluacion visual del usuario. No hacer otro cambio hasta recibir su respuesta.

Estado: espera adicional aplicada en `COLOR.CPP`; compilacion real completada
sin errores. Pendiente de evaluacion perceptual: compilar no demuestra que
desaparezca la alternancia de poses ni el parpadeo.

## Prueba perceptual 1: presupuesto de CPU

El usuario distingue saltos de fluidez de una reduccion de velocidad angular.
La ejecucion a 3000 ciclos conserva la relacion angulo/tiempo, pero tarda en
actualizar y dibujar 47.32 ms con una cara, 71.30 ms con dos y 85.71 ms con
tres, frente al presupuesto de 40 ms. Es insuficiencia de CPU emulada para
sostener la cadencia objetivo, aunque el delta temporal sea correcto.

Plan de esta prueba: cambiar unicamente el presupuesto a 30000 ciclos mediante
`dosbox.cycles` en `config/settings.ini`, aplicado por `tools/build.py` a su
sesion de compilacion/ejecucion. Mantener el perfil `vgaonly`, 25 FPS objetivo,
velocidad angular y renderer. Verificar configuracion y compilacion; despues
esperar la evaluacion visual del usuario antes de hacer otro ajuste.

Estado: evaluacion recibida, los saltos persisten. Las capturas anteriores y los
tiempos internos no sustituyen esa evaluacion de movimiento en pantalla.
Observacion adicional del usuario: parpadeo intermitente, mas frecuente con
la cara amarilla. Se registrara por separado de la fluidez; no se cambia el
renderer durante esta primera prueba de CPU ni se da por resuelto el parpadeo.

## Revision de franjas negras durante el movimiento

El usuario aporta capturas con bandas negras horizontales anchas dentro de
las caras a 3000 ciclos. No son los pequenos dientes del borde rasterizado.
Plan de diagnostico: reproducir con la configuracion normal y con capturas
controladas, comprobar si las bandas existen en la memoria grafica o solo al
presentar, aislar relleno y cambio de pagina, y corregir solo la causa que se
pueda verificar. Mantener el control temporal y la geometria persistente.

### Causa aislada y correccion

Las bandas se reprodujeron con `machine=svga_s3`, a los mismos 3000 ciclos de
las capturas del usuario. No basta con que la animacion compile ni con medir
sus FPS: la comprobacion visual anterior no detecto este defecto intermitente.

Pruebas que separan geometria, memoria y presentacion:

- Paginas de color diferente: pagina 0 conserva RED y pagina 1 conserva su
  propio GREEN/BLUE. Dibujar en la pagina oculta no modifica la otra pagina.
- Alternar paginas de colores ya terminadas no reproduce por si solo las bandas.
- Animacion con sondeo de tres columnas interiores: los 80 frames tienen cero
  huecos en la memoria grafica terminada, mientras 12 de 60 capturas de ventana
  muestran cortes horizontales. El sondeo incrementa la frecuencia del defecto.
- Sustituir el cambio de pagina BGI por INT 10h/AH=05 no corrige los cortes.
  Quitar el reloj PIT tampoco los elimina.
- Repetir la misma prueba de memoria, con los mismos 3000 ciclos y el perfil
  `vgaonly`, produce 60 capturas sin las bandas anchas detectadas con `svga_s3`.

Estos resultados localizan el defecto observado en la presentacion de DOSBox
con ese perfil, y no en un poligono que falte en la pagina terminada. No se
atribuye a una instruccion interna concreta de BGI sin haberla comprobado.
El [manual de DOSBox 0.74-3](https://www.dosbox.com/DOSBoxManual.html) describe
`vgaonly` como una emulacion VGA de mayor precision, que desactiva SVGA y puede
ser mas lenta. Por ello se conserva una opcion para programas que necesiten VESA.

Correccion aplicada en `config/settings.ini`:

```ini
[dosbox]
machine = vgaonly
```

`tools/build.py` pasa ese perfil al DOSBox de compilacion/ejecucion mediante
`-machine`, sin cambiar la preferencia de ventana/pantalla completa ni el flujo
del selector. `tools/windows/capture_dosbox.py` usa el mismo perfil, lo registra
en `sequence.json` y admite `--machine svga_s3` para comparaciones controladas.
Cambiar el INI a `svga_s3` permite usar SVGA/VESA, con el riesgo de reproducir
las bandas de esta prueba. La configuracion del usuario en AppData no se modifica.

Evidencia local:

| Sesion | Resultado |
| --- | --- |
| `logs/captures/20261213-001000-713177-glitch_3000` | Bandas similares a las del usuario, por ejemplo `frame_0001.png`. |
| `logs/captures/20261213-001701-742737-memoria_scan` | Memoria completa; bandas visibles en 12/60 capturas con S3. |
| `logs/captures/20261213-002043-207311-vgaonly_test` | Misma instrumentacion; 60 capturas sin bandas anchas con VGA. |
| `logs/captures/20261213-002219-613628-vgaonly_completo` | Animacion de 1000 frames, salida normal y 100 PNG sin bandas anchas, a 3000 ciclos con el perfil definitivo. |

Suite final: 26 pruebas correctas con integraciones DOSBox activas. La relacion
angular por tiempo se mantiene en los 1000 registros. Comparacion visual
[antes a la izquierda y despues a la derecha](../logs/captures/franjas_antes_despues.png);
las poses y colores corresponden a momentos diferentes de la animacion.

La deteccion busca al menos cuatro filas negras consecutivas entre filas con
contenido coloreado en el cubo convexo. Detecta las franjas aportadas por el
usuario; no es una certificacion de ausencia de cualquier artefacto de un pixel.

## Ampliacion: tiempo y poligonos persistentes

Plan previo a la implementacion:

1. Sustituir el avance angular por frame por tiempo transcurrido, con objetivo
   de 25 FPS. Leer el PIT 8254 y el contador BIOS sin reprogramar el temporizador.
   `clock()` de este Turbo C solo tiene 18.2 ticks por segundo; una prueba con
   `gettime()` tambien mostro saltos de 50/60 ms y frames con delta cero.
2. Crear `src/paint_polygons.c` y `src/paint_polygons.h`: escena persistente,
   IDs estables, actualizacion de puntos XY, traslacion, mostrar/ocultar,
   color, profundidad opcional y descarte por recorrido horario.
3. Preparar alias DOS 8.3 `PPOLY.C` y `PPOLY.H` en BUILD y enlazar el modulo
   solo cuando el fuente incluya `PPOLY.H`, conservando los otros builds.
4. Integrar el cubo, validar API y rasterizado en DOSBox, medir tiempos por
   numero de caras y actualizar el mapa.

Los vertices y colores pueden quedar cargados durante toda la ejecucion.
Los pixeles no son objetos movibles en BGI: al rotar o deformar una figura
hay que rasterizar su nueva proyeccion. Una traslacion sin deformacion podria
usar una imagen almacenada con `getimage`/`putimage`, a costa de memoria y de
restaurar el fondo; no resuelve por si sola rotacion, perspectiva u ocultacion.
La implementacion conservara geometria y evitara repintar una pagina cuya
escena no haya cambiado, sin almacenar bitmaps por cada orientacion.

### Tiempo independiente del dibujo

La configuracion esta al comienzo de `projects/3D/Cubo/COLOR.CPP`:

```text
targetFPS = 25
angularSpeed = 1.5 rad/s
presupuesto_frame = 1000 / targetFPS = 40 ms
delta_time = tiempo_actual - tiempo_anterior
angulo = angularSpeed * tiempo_transcurrido_en_segundos
```

El angulo absoluto equivale a integrar `velocidad * delta_time`, evitando error
acumulado. Se prepara la pagina oculta inmediatamente despues del frame anterior
y se espera hasta el plazo antes de presentarla. El trabajo de transformacion
y relleno consume parte de los 40 ms; solo se espera el tiempo restante.
Despues se sincroniza con el retrazo. El proximo plazo parte de la presentacion
real anterior, evitando intervalos inferiores al presupuesto y rafagas para
recuperar frames atrasados. Si falta CPU, bajan los FPS, pero no la velocidad
angular. El retrazo puede reducir el valor efectivo por debajo del limite.

El reloj combina los ticks de BIOS en `0040:006C` con estado y cuenta fijados
del canal 0 del PIT. En el modo BIOS 3 se reconstruyen las dos medias ondas.
Tambien se comprueba IRQ0 pendiente para no mezclar un tick BIOS antiguo con
una cuenta recargada. Se ignoran lecturas regresivas en el limite de recarga,
y la diferencia modular permite el desbordamiento del contador bruto.
No se instala una ISR ni se cambia la frecuencia del reloj BIOS.

Esta lectura presupone un PC compatible con 8254 y configuracion BIOS normal
(modo 2 o 3); se verifica en DOSBox, no en una maquina DOS fisica. La espera
es por sondeo y consume ciclos emulados; los ciclos fijos de DOSBox siguen
limitando la carga del emulador. Un objetivo de FPS no garantiza el mismo
numero de presentaciones efectivas en el monitor del host.

Referencias del hardware: [temporizadores 8254 de Intel](https://edc.intel.com/content/www/us/en/design/platforms/core-processor-series-3-datasheet-volume-1-of-2/002/8254-timers/)
y [referencia tecnica IBM PC/AT](https://bitsavers.trailing-edge.com/pdf/ibm/pc/at/1502494_PC_AT_Technical_Reference_Mar84.pdf).

### API de poligonos

`src/paint_polygons.c` y `src/paint_polygons.h` se compilan como C independiente
del programa C++. El header tiene enlace C para poder llamarlo desde ambos.
Turbo C necesita nombres DOS 8.3: `tools/build.py` prepara los alias `PPOLY.C`
y `PPOLY.H` en BUILD al detectar `#include "PPOLY.H"` en el fuente elegido.
`tools/RUN.BAT` enlaza solamente ese modulo optativo, ademas de GRAPHICS.LIB.

| Funcion | Uso |
| --- | --- |
| `pp_init` | Inicializar una escena con fondo de color uniforme. |
| `pp_add` | Copiar un poligono y obtener su ID estable; hacerlo una vez. |
| `pp_set_points` | Cambiar la proyeccion XY, conservando ID, color y visibilidad. |
| `pp_set_visible` | Mostrar u ocultar sin liberar los puntos. |
| `pp_set_position` | Cambiar la traslacion absoluta respecto a los puntos guardados. |
| `pp_set_color` | Cambiar relleno y borde. |
| `pp_set_depth` | Dar profundidad media para ordenar de lejos a cerca. |
| `pp_is_front` | Comprobar el recorrido horario en coordenadas de pantalla. |
| `pp_paint` | Actualizar una pagina oculta; devuelve la cantidad de caras habilitadas y frontales. |
| `pp_invalidate` | Forzar una actualizacion de las dos paginas. |

La escena admite 64 poligonos de 3 a 16 vertices, con colores BGI 0..15.
Reservar `PPScene` como global o `static` (unos 5 KiB en Turbo C), evitando
la pila pequena habitual de DOS.
Las coordenadas originales y trasladadas deben estar en [-4095,4095], para
evitar desbordamientos de `int` de 16 bits y del area acumulada en `long`.
`pp_add` devuelve -1 en un error; los setters devuelven 0. Los puntos se
copian: el llamador puede reutilizar su array temporal. No hay malloc ni
lecturas de disco durante el dibujo.

Ejemplo completo de uso de la escena dentro de un programa BGI ya inicializado:

```c
#include "PPOLY.H"

static PPScene figures;
static int square_id;

void create_figures(void) {
    PPPoint square[4] = {{20,20},{80,20},{80,80},{20,80}};
    pp_init(&figures, 0);
    square_id = pp_add(&figures, square, 4, 4, 15);
}

int update_figures(int hidden_page, int x, int y, int shown) {
    if (square_id < 0) return -1;
    if (!pp_set_position(&figures, square_id, x, y)) return -1;
    if (!pp_set_visible(&figures, square_id, shown)) return -1;
    return pp_paint(&figures, hidden_page);
}
```

El llamador debe limpiar ambas paginas al iniciar, usar el viewport completo
y presentar la pagina terminada con `setvisualpage`. `pp_init` reinicia los
datos, no borra una escena que ya estuviera dibujada. No escribir directamente
en los campos de la escena: los setters mantienen sus revisiones.

Para puntos `(x,y)` con Y hacia abajo, el area doble es:

```text
area2 = suma(x[i]*y[i+1] - x[i+1]*y[i])
area2 > 0: horario, pintar
area2 < 0: antihorario, descartar
area2 = 0: degenerado, descartar
```

Usar poligonos simples con vertices consecutivos de una misma cara. El renderer
no reordena vertices ni corrige poligonos cruzados. Las caras ocultas por
recorrido siguen guardadas. La comprobacion usa los puntos enteros que recibe:
una cara subpixel puede degenerar al redondearla. Una reflexion de la geometria
tambien invierte el recorrido y exige ajustar los indices.

La revision de escena y dos revisiones de pagina permiten omitir el relleno
si una pagina ya tiene esa escena. Si cambia algun poligono, se restaura el
rectangulo anterior y se redibujan las caras habilitadas/frontales. Una figura
completamente fuera de pantalla puede contarse como frontal aunque BGI la
recorte por completo. Ordenar por profundidad media no resuelve superficies
intersectadas ni sustituye un z-buffer.

### Validacion del modulo y control temporal

- Turbo C compila y enlaza el cubo C++ con `src/paint_polygons.c` como unidad C.
  Se acortaron rutas de RUN.BAT para evitar truncamiento de argumentos DOS y
  se agrego BIN al PATH de la sesion para localizar TLINK.
- Suite con `VSBOX_TEST_DOSBOX=1`: 25 pruebas correctas. Incluye
  `tests/fixtures/POLYTEST.C`, que comprueba pixels BGI en ambas paginas,
  ocultar/mostrar sin perder puntos, traslacion, descarte antihorario,
  limites, orden de profundidad, cambios de color y omision de repintado.
  Una primera ejecucion tuvo un fallo del selector de pantalla en modo 1;
  su repeticion aislada y la suite completa posterior fueron correctas.
- Registro final `logs/COLORFINAL.CSV`: 1000 frames; ningun intervalo entre
  presentaciones inferior a 40 ms. Intervalos observados de 42 a 43 ms,
  media 42.811 ms, equivalentes a 23.359 FPS internos con sincronizacion VGA.
- Media de presentacion segun caras: una, 42.816 ms; dos, 42.800 ms;
  tres, 42.810 ms. Dibujar mas caras aumenta el trabajo (7.05/10.87/12.78 ms
  medios de actualizacion y dibujo), pero no reduce la cadencia en esta prueba.
- En todos los frames `angulo = 1.5 * elapsed_ms / 1000`, con diferencia
  numerica maxima inferior a 0.00001 radianes en el CSV.
- Secuencia final de 24 PNG de ventana:
  `logs/captures/20261213-000556-710051-fps_presentacion`.
- Sobrecarga a 6000 ciclos, con una copia local limitada a 120 frames:
  intervalos de presentacion entre 42 y 58 ms, media 47.126 ms, manteniendo
  exactamente la relacion angular anterior en el CSV. Se observaron una,
  dos y tres caras. Registro: `logs/COLORLOW_FINAL.CSV`; diez capturas en
  `logs/captures/20261213-000735-918506-fps_carga_final`.

Los FPS anteriores se obtienen de las llamadas de presentacion en el reloj
del programa, no de una medicion del monitor fisico. El presupuesto se puede
cambiar mediante `targetFPS`; `angularSpeed` controla la velocidad por separado.
`tools/windows/capture_dosbox.py --cycles 6000` permite comparar una CPU emulada
mas lenta sin modificar la configuracion normal del usuario.

## Plan de trabajo

1. Obtener una secuencia PNG real de DOSBox antes de corregir `projects/3D/Cubo/COLOR.CPP`.
2. Unificar el orden de los vertices de las seis caras y calcular visibilidad respecto a la camara usada en la proyeccion.
3. Dibujar solo caras visibles, con contornos cerrados, en una pagina oculta.
4. Borrar solamente el rectangulo anterior del cubo en esa pagina; mantener un rectangulo independiente por pagina.
5. Mostrar la pagina terminada y comprobar compilacion, geometria y capturas de la animacion.
6. Actualizar este documento con resultados y limites comprobados, y registrar las conexiones en el mapa.

## Diagnostico inicial

El original proyecta con `z + 300` pero compara las normales con `(1, 0, 0)`.
Ademas, las caras no tienen un orden de vertices exterior uniforme: caras
opuestas pueden producir normales con el mismo sentido. La seleccion de caras
no corresponde, por tanto, a la camara de la proyeccion. `cleardevice()` se
ejecuta sobre la pagina visible en cada frame, dejando ver el borrado y el
relleno. `drawpoly(4, ...)` tampoco cierra explicitamente el cuarto lado.

## Capturar la ejecucion

DOSBox 0.74-3 incluye captura nativa: `Ctrl+F5` guarda un PNG y
`Ctrl+Alt+F5` inicia/detiene un AVI. La opcion `captures` en `[dosbox]`
elige el directorio. Fuente: https://www.dosbox.com/DOSBoxManual.html

La herramienta `tools/windows/capture_dosbox.py` automatiza esa captura.
Utiliza el EXE ya compilado, configura 30000 ciclos y `frameskip=0` en una
sesion separada en ventana, sin modificar el selector ni su preferencia.
Guarda PNG, configuracion y `sequence.json` con los tiempos de solicitud en
una subcarpeta nueva de `logs/captures`. Los tiempos corresponden a solicitudes
del host; no son marcas de presentacion de cada frame emulado.

Desde PowerShell, en la raiz del proyecto:

```powershell
.\environments\windows\venv\Scripts\python.exe -B tools/build.py projects/3D/Cubo/COLOR.CPP --compile-only
.\environments\windows\venv\Scripts\python.exe -B tools/windows/capture_dosbox.py --label color --count 60 --interval 0.25 --verify
```

La captura nativa requiere conservar el foco en DOSBox y no mantener Ctrl,
Alt o Shift pulsados; la herramienta se detiene si pierde ese foco. Escape
permite terminar la animacion. `--method window` usa `PrintWindow` sobre el
area cliente de la ventana de este proceso, sin enviar teclas; fuerza salida
SDL `surface` para la sesion. No requiere instalar librerias Python adicionales.

Los primeros intentos nativos, durante el arranque, produjeron PNG vacios y
el error `Image width or height is zero in IHDR`. Al esperar tres segundos
antes de capturar se obtuvieron ocho PNG nativos validos. Por eso el retardo
inicial predeterminado es tres segundos; se ajusta con `--startup-delay`.
No se atribuye el fallo a toda la instalacion de DOSBox.

La captura nativa recoge la imagen emulada, sin marcos ni otras ventanas.
Una secuencia espaciada permite revisar caras y residuos, pero no demuestra
que no existan frames intermedios incompletos. Para estudiar esos frames se
necesita grabacion continua y comparar tiempos de renderizado/presentacion.

## Caras visibles y tres cuadrilateros

Para vertices exteriores ordenados `p0`, `p1`, `p2`:

```text
u = p1 - p0
v = p2 - p0
n = u x v
c = (0, 0, -distancia_camara)
visible si n . (c - p0) > 0
sx = centro_x + focal * x / (z + distancia_camara)
sy = centro_y - focal * y / (z + distancia_camara)
```

La camara y los vertices deben estar en el mismo sistema de coordenadas.
Con perspectiva no basta un vector fijo de vista para todas las caras.
Un cubo convexo puede mostrar una, dos o tres caras segun la orientacion.
Mantener tres cuadrilateros con area positiva exige evitar alineamientos y,
con perspectiva, mantener la camara fuera de las tres franjas entre planos
opuestos. No se deben pintar caras ocultas para alcanzar un contador de tres.

Decision acordada: conservar los giros completos originales, usando el mismo
angulo para los tres giros, y mostrar una, dos o tres caras segun corresponda.
Se mantienen 1000 iteraciones. El avance fijo inicial de 0.05 radianes por
frame se sustituye por 1.5 radianes por segundo en la ampliacion temporal.
El centro se obtiene del modo grafico; la focal se amplia de 100 a 180 para
facilitar la observacion. La camara permanece a 300 unidades.

Este cubo queda siempre delante de la camara porque su radio es
`sqrt(3)*100`, menor que 300. Para un objeto general que cruce el plano cercano
hay que recortar sus poligonos antes de dividir por profundidad; sustituir
una profundidad negativa por 1 deforma la figura. Despues del recorte una
cara originalmente cuadrilateral puede tener otro numero de vertices.

## Actualizacion parcial y doble pagina

El modo VGA `VGAMED` de BGI usa 640x350 y dos paginas. Cada pagina conserva su
propio frame anterior, que normalmente es de dos iteraciones atras.

```text
pagina oculta = 1 - pagina visible
borrar rectangulo guardado de la pagina oculta
transformar vertices y seleccionar caras visibles
rellenar caras y dibujar sus cuatro lados en la pagina oculta
guardar nuevo rectangulo en esa pagina
presentar pagina completa
```

En la implementacion, la transformacion se calcula antes del borrado, para
mantener mas breve el trabajo de dibujo en la pagina oculta. Un sondeo acotado
del puerto VGA `0x3DA` intenta presentar en el retrazo vertical. No hay espera
infinita si no se detecta el retrazo.

El borrado usa fondo negro porque este ejemplo no tiene fondo complejo.
Si hubiera una imagen o varios objetos, habria que restaurar el fondo y
redibujar los objetos que intersecten la zona modificada, respetando profundidad.
No basta pintar el rectangulo de negro en una escena arbitraria.

Para un cubo convexo aislado, descartar caras posteriores basta para resolver
la ocultacion de sus rellenos: sus interiores visibles no se superponen.
Mallas concavas, objetos que se cruzan o varias superficies requieren ordenar
por profundidad donde sea valido, dividir poligonos o utilizar un z-buffer.

El doble buffer evita mostrar el dibujo por partes; no aumenta por si solo
la velocidad ni garantiza ausencia de tearing o frames perdidos. `delay(11)`
no equivale a 90 FPS: al retardo se suma el trabajo de CPU y del emulador.
Las funciones trigonometricas deben calcularse por angulo y frame, no por vertice.

## Validacion de la primera correccion, anterior al control temporal

Comprobado con Turbo C++ 3.00 y DOSBox 0.74-3 en Windows:

- Compilacion inicial y final correctas mediante `tools/build.py`.
- Secuencia inicial: 24 PNG de ventana en
  `logs/captures/20261212-230203-673835-antes_ventana`.
- Secuencia corregida: 40 PNG de ventana en
  `logs/captures/20261212-230430-647010-despues`. Los tres primeros pertenecen
  al arranque, incluido el borrado inicial; los restantes muestran la animacion.
- Captura nativa estable: ocho PNG en
  `logs/captures/20261212-230630-070915-nativa_estable`, sin error de libpng.
- [Comparacion visual](../logs/captures/comparacion.png): cuatro muestras del
  original arriba y cuatro de la correccion abajo; no son poses sincronizadas.
- Ejecucion con `--verify`: `logs/COLOR.CSV` contiene 1000 registros consecutivos.
  Un calculo independiente, usando la camara en coordenadas locales del cubo,
  coincide con las 1000 mascaras de caras. Hubo 446 frames con una cara,
  175 con dos y 379 con tres. Ningun rectangulo salio de 640x350.
- Suite existente: 23 pruebas, 20 correctas y tres integraciones opcionales
  omitidas por no activar `VSBOX_TEST_DOSBOX=1`.

El calculo independiente aplica la inversa de los giros a la camara:

```text
camara_local = (300 sin(a) cos(a), -300 sin(a), -300 cos(a)^2)
cara negativa de cada eje visible si camara_local[eje] < -100
cara positiva de cada eje visible si camara_local[eje] > 100
```

`--verify` solo agrega el CSV en una ejecucion de diagnostico; la ejecucion
normal no escribe por frame. El validador usado se conserva en
`logs/verify_color.py`. Las capturas y logs son resultados locales ignorados
por Git. Estos resultados verifican compilacion, seleccion de caras y muestras
de dibujo real; no miden FPS, ni certifican cero frames perdidos o tearing.
