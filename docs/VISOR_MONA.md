# Visor de modelos OBJ con caras rellenas

## Plan de selector de color

1. Adaptar las referencias del mapa al nombre actual `projects/3D/SHOW3D.CPP`,
   conservando el ID del visor.
2. Guardar por cara un color aleatorio de la paleta BGI cromatica junto al
   tono direccional existente; calcular ambos solo al cargar el modelo.
3. Anadir un boton visible y el atajo C para alternar entre ambos modos.
   Consumir el clic del boton para que no inicie un arrastre del modelo.
4. Comprobar alternancia, colores persistentes, contornos y arrastre en un
   arnes con Turbo C/DOSBox; compilar el visor final y verificar el mapa.

## Plan de nave lowpoly y ruta configurable

1. Crear `projects/Arcade_IA/models/nave.obj` mediante geometria definida por coordenadas: siete
   vertices y diez triangulos, con nariz, alas en flecha y cabina elevada.
   Usar una malla cerrada, caras exteriores y nombre compatible con DOS 8.3.
2. Mantener `projects/3D/SHOW3D.CPP` como visor generico: ruta predeterminada
   editable y primer argumento opcional. Sustituir la busqueda de Suzanne
   por apertura directa de la ruta elegida; mostrar ruta y numero de caras.
3. Iniciar y reiniciar con una vista oblicua para apreciar el volumen de la
   nave. Conservar iluminacion fija, contornos, zoom, mouse y doble pagina.
4. Compilar con Turbo C real, validar geometria y dibujo en DOSBox, e incluir
   el nuevo OBJ fuente y sus relaciones verificadas en el mapa.

## Plan de contornos y zoom

1. Anadir L para alternar contornos negros y contornos del mismo tono que el
   relleno. Conservar la iluminacion ya calculada.
2. Aplicar zoom optico en la proyeccion, entre 0.25 y 4 veces, sin acercar la
   camara al plano cercano. R restaura orientacion y zoom.
3. Consultar WheelAPI INT 33h/0011h y consumir BH con signo en INT 33h/0003h
   solo cuando este disponible. Arriba acerca; abajo aleja.
4. Para DOSBox 0.74 en Windows, activar desde el build un adaptador optativo
   que traduce rueda a RePag/AvPag solo en la ventana del proceso lanzado.
   Marcar el fuente con VSBOX_MOUSE_WHEEL_KEYS; otros programas y el selector
   conservan su ejecucion habitual. Los drivers con WheelAPI ignoran esas
   teclas para evitar aplicar el zoom dos veces. Anadir +/- como alternativa.
5. Verificar contornos, extremos del zoom, colores fijos, entrega de teclas en
   DOSBox y aislamiento del adaptador; actualizar el mapa.

## Plan de iluminacion fija

1. Anadir `pp_light_gray` a `src/paint_polygons.c` y su declaracion publica:
   recibe una normal y una direccion hacia el sol, normaliza ambos vectores
   y devuelve BLACK, DARKGRAY, LIGHTGRAY o WHITE segun iluminacion difusa.
2. En `projects/3D/SHOW3D.CPP`, calcular la normal exterior de cada cara completa
   despues de normalizar la malla. Guardar el tono una sola vez en `Face.color`,
   con luz desde arriba, izquierda y delante: `sunDirection = {-1, 1, 2}`.
3. Reutilizar esos tonos al rotar, sin recalcular iluminacion por cuadro.
   Verificar los cuatro niveles, vectores invalidos, dibujo y conservacion
   de los colores en distintas orientaciones; actualizar el mapa.

## Plan previo

1. Crear `projects/3D/SHOW3D.CPP`, compatible con Turbo C++ y BGI.
2. Leer `models/model_mona.obj` una sola vez: vertices y caras triangulares o
   cuadrangulares. Resolver el alias DOS 8.3 buscando el objeto `Suzanne` si
   DOSBox no reconoce el nombre largo; rechazar datos fuera de los limites.
3. Centrar y escalar la geometria, proyectar en perspectiva, descartar caras
   posteriores y ordenar globalmente por profundidad. Reutilizar
   `src/paint_polygons.c` mediante `PPOLY.H`, con lotes de hasta 64 caras.
4. Rotar mediante arrastre izquierdo usando INT 33h, como referencia de
   `projects/3D/Cubo/MOUSE.CPP`. Usar dos paginas VGA como `projects/3D/Cubo/COLOR.CPP`,
   sin redibujar mientras no cambie la orientacion ni la posicion del cursor.
5. Compilar con Turbo C real, comprobar carga, dibujo y lectura del mouse en
   DOSBox y actualizar el mapa conservando IDs.

## Uso y limites

El boton de la esquina superior izquierda muestra el modo activo: **Luz
direccional** o **Colores aleatorios**. Hacer clic o pulsar **C** alterna entre
ellos. Los colores aleatorios se generan una vez al cargar, usando doce colores
cromaticos BGI; no cambian al girar, hacer zoom, reiniciar con R ni alternar.
Volver a luz direccional recupera los tonos originales. El clic del boton no
inicia un arrastre, aunque se mantenga pulsado y se mueva fuera del control.

Abrir `projects/3D/SHOW3D.CPP` y pulsar **Ctrl+Shift+B**. Conservar la seleccion
habitual de ventana o pantalla completa. Arrastrar con el boton izquierdo para
rotar; **L** muestra/oculta contornos; la **rueda** acerca/aleja; **+/-** permiten
el mismo zoom por teclado. **R** restaura orientacion y zoom (1x), conservando
la opcion de contornos; **Esc** sale. DOSBox puede
capturar el mouse al hacer clic; **Ctrl+F10** lo libera.

Zoom entre 0.25x y 4x, con un factor 1.12 por paso. Se modifica la distancia
focal, manteniendo la camara a 400 y el radio de la malla en 100. Al acercar,
la imagen puede sobrepasar la ventana y BGI la recorta; las coordenadas
permanecen dentro del limite admitido por `paint`.

La rueda en DOSBox 0.74/Windows requiere ejecutar desde Ctrl+Shift+B para
activar `tools/windows/mouse_wheel.py`. El puente no se incluye en el EXE DOS;
al ejecutarlo por separado, usar +/- o un driver con WheelAPI. El puente solo
envia teclas al HWND del proceso hijo, cuando tiene foco y el puntero esta
sobre el; se desmonta al terminar. Para SDL 1.2 selecciona `windib` en el
entorno de ese proceso, porque el backend anterior ignora mensajes dirigidos.
No cambia la configuracion de AppData. En Linux sin WheelAPI, usar +/-.

Protocolo nativo: [WheelAPI de CuteMouse](https://github.com/FDOS/mouse/blob/master/wheelapi.txt).
Transporte Windows: [PostMessageW](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-postmessagew).

El modelo predeterminado es `projects/Arcade_IA/models/nave.obj`: una nave delta con **7 vertices
y 10 caras triangulares**, cerrada y sin materiales externos. La nariz apunta
a +Z; las alas se extienden sobre X y la cabina sobresale hacia +Y.

Para cambiarlo al ejecutar desde VSCode, editar `defaultModelPath` al principio
de `projects/3D/SHOW3D.CPP`; su valor inicial es `"A:\\models\\nave.obj"`.
La unidad C: de DOSBox corresponde a la raiz del proyecto. Tambien se puede
pasar una ruta DOS 8.3 como primer argumento, por ejemplo:

```text
C:\logs\build\ACTIVE.EXE A:\models\nave.obj
```

La ruta explicita tiene prioridad y se abre tal cual, sin buscar Suzanne ni
sustituir silenciosamente un archivo ausente. Para nombres largos, usar el
alias 8.3 mostrado por `DIR` dentro de DOSBox. La cabecera muestra la ruta
(hasta 48 caracteres), el numero de vertices y el numero de caras.
La vista inicial es oblicua (`initialYaw = -0.35`, `initialPitch = 1.15`);
**R** recupera estos angulos y zoom 1x.

El visor admite hasta 768 vertices, 1024 caras y cuatro vertices por cara,
incluidos indices OBJ negativos y referencias `v/vt/vn`. Ignora materiales,
texturas y normales importadas; calcula normales geometricas y asigna tonos
BGI estables a las caras.
La malla anterior `models/model_mona.obj` se conserva sin cambios: tiene
507 vertices, 468 cuadrilateros y 32 triangulos.

`sunDirection` en `SHOW3D.CPP` permite ajustar la direccion de la luz antes de
compilar: X positivo a la derecha, Y positivo arriba y Z positivo delante.
`bakeLighting()` se ejecuta una sola vez; el tono queda almacenado en la cara.
Los cuatro grises son niveles discretos entre caras, sin interpolacion dentro
de una cara ni sombras proyectadas entre superficies. Las caras sin luz quedan
negras y pueden confundirse con el fondo negro.

`pp_light_gray(nx, ny, nz, lx, ly, lz)` calcula
`I = max(0, dot(N, L) / (length(N) * length(L)))` y lo aproxima al nivel mas
cercano entre 0, 1/3, 2/3 y 1. Devuelve el indice BGI correspondiente o -1 para
vectores nulos/no finitos. El llamador decide cuando guardar o recalcular el tono.

La ordenacion por profundidad media comparte el limite de `paint`: no es un
z-buffer y puede producir errores locales en caras que se intersecan. No se
promete una cadencia fija: se presenta una imagen completa cuando hay cambios.

## Verificacion

Selector de color (2026-12-14): `logs/COLORSEL.CPP` compilo con Turbo C++ y
termino en DOSBox con cero fallos. Comprobo alternancia C/c, restauracion exacta
de la imagen iluminada, persistencia de ambas paletas al girar y reiniciar,
contornos del modo activo y captura del clic sin repeticion ni giro accidental.
Se inspeccionaron ambas vistas en
`logs/captures/20261214-121254-488977-selector_color/`. La prueba invoca el
manejador real de mouse con coordenadas y estados; no acredita un clic fisico.

Nave y visor generico (2026-12-14): compilacion con Turbo C++ 3.00 sin
errores. `logs/check_nave.py` comprobo siete vertices, diez triangulos,
quince aristas compartidas por dos caras de sentidos opuestos, normales
exteriores y volumen positivo (3.394667 unidades cubicas).
El arnes temporal `logs/NAVETEST.CPP` uso el cargador y renderer reales:
carga de otra malla por ruta explicita, rechazo de ruta inexistente, carga
de la nave, normalizacion, reset a la vista inicial y siete orientaciones,
con cero fallos. La vista inicial tuvo 1941 muestras no negras y cinco caras
visibles. Se inspecciono la captura de esa vista en
`logs/captures/20261214-120621-764452-nave_final/frame_0000.png`.
La vista inferior queda negra por la iluminacion fija conservada; no es una
cara ausente. Estas pruebas no acreditan arrastre fisico ni fluidez percibida.

Verificaciones historicas con Suzanne:

Contornos y zoom: el arnes `logs/MONAZOOM.CPP` probo L/l, R, los limites 0.25x y
4x, coordenadas validas y conservacion de los tonos. En la vista inicial hubo
1210 muestras no negras con contornos y 1590 sin ellos. La prueba real
`logs/verify_mona_zoom.py` instalo el hook y entrego RePag, AvPag y L al
programa DOS: zoom 1.12x, vuelta a 1x y lineas ocultas, con cero fallos.
El driver local informo ausencia de WheelAPI. Las pruebas aisladas del puente
comprueban acumulacion de pasos, foco, PID y entorno SDL; la rueda fisica
requiere evaluacion interactiva. Suite final: 32 pruebas correctas con las
integraciones DOSBox activadas; visor compilado con Turbo C++ y mapa verificado.

Iluminacion: Turbo C++ compilo el visor y pasaron las 27 pruebas del proyecto,
incluida la regresion DOS de los cuatro tonos, escala de vectores, direccion
opuesta, vectores nulos y rellenos BGI. El arnes temporal `logs/MONALIT.CPP`
comprobo las seis orientaciones: las 500 caras conservaron sus colores,
sin pixels de otros colores ni fallos. Distribucion: 179 negras, 80 gris oscuro,
132 gris claro y 109 blancas. Se inspeccionaron capturas de ventana en
`logs/captures/20261213-101527-965850-mona_luz`.

Verificacion previa del visor multicolor:

Compilacion real con Turbo C++ 3.00 sin errores. Un arnes temporal en `logs/`
ejercito el mismo codigo: carga de 507 vertices y 500 caras, indices negativos,
rechazo de indices inexistentes y caras de mas de cuatro puntos, normalizacion,
lectura INT 33h y conversion de desplazamientos a angulos.

Se dibujaron seis orientaciones en las dos paginas VGA: entre 136 y 346 caras
visibles, con muestras de pixeles de varios colores y cero fallos. Se revisaron
capturas de ventana de esas orientaciones. Esto comprueba el rasterizado y la
lectura programatica del driver, pero no el arrastre fisico ni su fluidez.
