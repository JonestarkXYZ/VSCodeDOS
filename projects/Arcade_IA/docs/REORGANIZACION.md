# Reorganizacion de ARCADE e IA

## Plan previo

Nota de consolidacion posterior: las pruebas y fixtures de todos los proyectos
se reunieron en `tests/` en la raiz de VSBOX. La carpeta local de pruebas de
Arcade_IA indicada en el plan original ya no existe.

1. Reunir fuentes C++ y headers en `projects/Arcade_IA/src`, entrenador y
   lanzadores en `tools`, pruebas y fixtures en `tests`, configuracion en
   `config`, mallas de nave/bala/roca en `models` y guias en `docs`.
2. Mover puntajes, checkpoints, replay, respaldos, capturas y diagnosticos
   especificos a `projects/Arcade_IA/logs`, conservando sus bytes. No convertir
   formatos de entrenamiento ni reescribir evidencias historicas.
3. Ajustar imports, rutas, compilacion, observador, pruebas y documentacion.
   Montar la carpeta del juego como unidad DOS `A:` para evitar nombres largos:
   `A:\models`, `A:\config` y `A:\logs`. Mantener `C:` para la compilacion
   compartida y `T:` para Turbo C en las sesiones privadas.
4. Mantener en su ubicacion la infraestructura comun: Python local, DOSBox,
   Turbo C, selector, lanzadores generales y `src/paint_polygons.c/h`, usados
   tambien por otros ejemplos. El visor SHOW3D consultara la nave trasladada.
5. Conservar IDs del mapa, excluir estado local de Git/publicacion y comprobar
   las pruebas Python, compilacion Turbo C y contratos DOS afectados.

## Recursos comprobados

ARCADE abre `nave.obj`, `bala.obj` y `roca.obj`; guarda `ARCADE.DAT` y lee los
modelos IA y su seleccion. NAVIA comparte esas mallas. ARCADE incorpora ahora
el banco `projects/Arcade_IA/audio/sounds.json` y audio SB16; NAVIA entrena sin audio. BGI y las
bibliotecas del compilador pertenecen al toolchain compartido.

Los ejecutables y scripts antiguos guardados como evidencia en `logs` pueden
contener rutas de su fecha original. Para ejecutar la version actual se deben
usar los fuentes y lanzadores de esta carpeta y recompilar.

## Resultado y comprobaciones

Se trasladaron 671 archivos. `logs/MIGRACION.json` registra origen, destino y
SHA-256 de cada archivo en el momento del traslado. Se comprobaron sin cambios
639 archivos de modelos, seleccion local y datos historicos; recompilar puede
reemplazar posteriormente el ejecutable de trabajo `logs/ai/NAVIA.EXE`.

Pasaron las 19 pruebas del subproyecto con `VSBOX_TEST_DOSBOX=1`, incluidas
las integraciones de juego, sensores, fisica, persistencia y entrenamiento
paralelo. Las pruebas generales ejecutaron 28 casos correctos y omitieron
cuatro integraciones DOS opcionales. Esto acredita las comprobaciones
programaticas, sin evaluar visualmente una partida jugada por una persona.
