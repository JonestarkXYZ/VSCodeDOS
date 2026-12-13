# Objetos 3D en movimiento con Turbo C, BGI y DOSBox

## Plan de trabajo

1. Obtener una secuencia PNG real de DOSBox antes de corregir `test/Cubo/COLOR.CPP`.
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
.\environments\windows\venv\Scripts\python.exe -B tools/build.py test/Cubo/COLOR.CPP --compile-only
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
Se mantienen 1000 iteraciones y un avance angular de 0.05 radianes.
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

## Validacion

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
