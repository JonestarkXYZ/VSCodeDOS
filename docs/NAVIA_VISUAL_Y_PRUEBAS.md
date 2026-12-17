# Restauracion visual y consolidacion de pruebas

## Diagnostico y plan previo

`tools/build.py` interceptaba la marca VSBOX_NATIVE_TRAINING de NAVIA.CPP y
ejecutaba Python antes de seleccionar pantalla/abrir DOSBox. El formulario,
la nave, los sensores y los paneles BGI siguen implementados en NAVIA.CPP.

1. Restaurar el recorrido habitual del CPP: selector configurado, compilacion,
   formulario y paneles visuales DOS. La opcion --native activa explicitamente
   el entrenador numerico. Mantener los comandos Python y sus checkpoints.
2. Conservar tambien en la variante visual las cuatro tandas del curriculum:
   vacio, verdes, rojos, blindados y despues mixto; no borrar aprendizaje previo.
3. Centralizar las pruebas Python y sus fixtures en tests, incluidas las de
   Arcade_IA, actualizando rutas, documentacion y IDs del mapa.
4. Sacar los ejemplos de test: tres cubos a projects/3D/Cubo, HOLA/COLOR a
   projects/DOS/Basicos, SPACE a projects/DOS/Terreno y SERIAL.BAK a
   projects/DOS/Serial/SERIAL.CPP. Conservar sus bytes. Retirar PRUEBA.C
   redundante, TEST.C de DJGPP sin dependencias, SERIAL.C de Windows y CLCK2.C
   de LPT defectuoso. Son ejemplos revisados en docs/REVISION_TEST.md, no tests
   de regresion vigentes. Retirar carpetas vacias y bytecode regenerable.
5. Verificar compilacion y formulario BGI, curriculum, regresiones y mapa.

Los datos de entrenamiento y modelos permanecen en projects/Arcade_IA/logs.
Los cambios de entrenamiento y de limpieza se limitan a los archivos indicados.


## Resultado verificado

- CPP visual por defecto; --native explicito y --legacy como alias DOS.
- NAVIA declara VSBOX_MEDIUM_MODEL: Turbo C usa -mm (codigo far/datos near),
  necesario al superar el segmento de codigo de 64 KiB. Compilacion final
  mediante tools/build.py y RESULT.DAT=OK, conservando selector y copia EXE.
- Las cinco etapas DOS, reapariciones, coste al disparar sin objetivo,
  duracion vacia de 2 s, reanudacion y rechazo de estado corrupto se probaron
  con AITEST real. Las tandas Python mantienen sus pruebas de continuidad.
- 64 pruebas aprobadas con VSBOX_TEST_DOSBOX=1, sin omisiones; incluyen
  audio, fisica, aprendizaje, dos/cinco actores, parada y recuperacion.
  Informe local: logs/tests-consolidated.log.
- Formulario, panel, red, valores y nave renderizados por BGI y revisados
  como imagenes de 640x350 en DOSBox. Evidencia local:
  logs/diagnostics/20261216-225614-navia-visual/views.json y sus PNG.
  Es una captura del framebuffer real en un montaje aislado, sin entrada
  manual de teclado Windows; no acredita fluidez percibida por el usuario.
- Siete ejemplos trasladados con SHA-256 intacto; cuatro obsoletos retirados;
  pruebas/fixtures centralizados en tests. No quedan test ni tests del juego.
  Las rutas y conexiones verificadas se actualizaron conservando IDs.

Para comprobarlo: abrir projects/Arcade_IA/src/NAVIA.CPP y Ctrl+Shift+B;
Enter inicia el lote, V cambia el panel y Ctrl+V abre/cierra la nave 3D.
Los modelos previos se conservan; el CUR registra el curriculum de DOS.
