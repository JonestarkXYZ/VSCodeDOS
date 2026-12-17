Proyectos 3D
============

Contenido vigente
-----------------

  SHOW3D.CPP: visor OBJ con mouse, zoom, contornos y modos de color.
  TRIGLUT.H: tabla trigonometrica compartida.
  Cubo/: ejemplos COLOR.CPP, LINEAS.CPP y MOUSE.CPP conservados desde test.

Abrir projects/3D/SHOW3D.CPP y pulsar Ctrl+Shift+B. La guia vigente esta en
docs/VISOR_MONA.md. El visor conserva como modelo predeterminado la nave de
projects/Arcade_IA/models/nave.obj, accesible como A:\models\nave.obj en DOSBox.
Los traslados realizados y los ejemplos retirados se documentan en
docs/REVISION_TEST.md. Las pruebas automaticas estan en tests/ en la raiz.

Referencia historica
--------------------

El texto siguiente describe una organizacion anterior; no es el inventario
actual ni demuestra doble pagina en todos los ejemplos.

Los ejemplos que implementan doble pagina BGI usan la secuencia:

  setactivepage(pagina_oculta)
  dibujar frame completo
  setvisualpage(pagina_oculta)

Esto evita que se vea el borrado o pintado parcial entre frames. Para tener dos
paginas reales en BGI se usa VGA/VGAMED, con resolucion 640x350 y 16 colores.

Lista historica de archivos (varios ausentes o ubicados fuera de esta carpeta):
  3D_TESTS/CUBE3D.CPP
  Cubo/LINEAS.CPP
  Cubo/COLOR.CPP
  Cubo/MOUSE.CPP
  IA_EXAMPLES/NAVE.CPP
  OBJ_TEST/OBJVIEW.C
  OBJ_TEST/OBJCOLOR.C
  OBJ_TEST/OBJGRAY.C
  Show3D/Models3D.C

Los archivos de tests de consola no usan multipagina porque no dibujan frames.

Tabla trigonometrica compartida
-------------------------------

TRIGLUT.H contiene 512 valores precalculados de seno y coseno para una vuelta
completa en radianes. Los ejemplos 3D lo incluyen con:

  #include <TRIGLUT.H>

RUN.BAT agrega C:\projects\3D al include path, por eso cualquier archivo 3D
compilado con las herramientas del repo puede usar trigFastSin(),
trigFastCos() o trigFastSinCos() sin copiar el header.

Para regenerar la tabla desde Python:

  python3 tools/generate_trig_lut.py
