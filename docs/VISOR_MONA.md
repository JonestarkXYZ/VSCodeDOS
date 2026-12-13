# Visor de la mona con caras rellenas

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
2. En `test/Show3D/MONA.CPP`, calcular la normal exterior de cada cara completa
   despues de normalizar la malla. Guardar el tono una sola vez en `Face.color`,
   con luz desde arriba, izquierda y delante: `sunDirection = {-1, 1, 2}`.
3. Reutilizar esos tonos al rotar, sin recalcular iluminacion por cuadro.
   Verificar los cuatro niveles, vectores invalidos, dibujo y conservacion
   de los colores en distintas orientaciones; actualizar el mapa.

## Plan previo

1. Crear `test/Show3D/MONA.CPP`, compatible con Turbo C++ y BGI.
2. Leer `models/model_mona.obj` una sola vez: vertices y caras triangulares o
   cuadrangulares. Resolver el alias DOS 8.3 buscando el objeto `Suzanne` si
   DOSBox no reconoce el nombre largo; rechazar datos fuera de los limites.
3. Centrar y escalar la geometria, proyectar en perspectiva, descartar caras
   posteriores y ordenar globalmente por profundidad. Reutilizar
   `src/paint_polygons.c` mediante `PPOLY.H`, con lotes de hasta 64 caras.
4. Rotar mediante arrastre izquierdo usando INT 33h, como referencia de
   `test/Cubo/MOUSE.CPP`. Usar dos paginas VGA como `test/Cubo/COLOR.CPP`,
   sin redibujar mientras no cambie la orientacion ni la posicion del cursor.
5. Compilar con Turbo C real, comprobar carga, dibujo y lectura del mouse en
   DOSBox y actualizar el mapa conservando IDs.

## Uso y limites

Abrir `test/Show3D/MONA.CPP` y pulsar **Ctrl+Shift+B**. Conservar la seleccion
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

El modelo se carga desde `C:\models\model_mona.obj`. La alternativa busca un
OBJ cuyo registro `o` sea `Suzanne`, sin fijar un alias `~1` que podria cambiar.
Se puede pasar otra ruta DOS 8.3 como primer argumento al ejecutable.

El visor admite hasta 768 vertices, 1024 caras y cuatro vertices por cara,
incluidos indices OBJ negativos y referencias `v/vt/vn`. Ignora materiales,
texturas y normales importadas; calcula normales geometricas y asigna tonos
BGI estables a las caras.
El modelo actual tiene 507 vertices, 468 cuadrilateros y 32 triangulos.

`sunDirection` en `MONA.CPP` permite ajustar la direccion de la luz antes de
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
