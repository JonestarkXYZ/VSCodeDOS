# Ampliacion del mapa y los indices internos de VSBOX

## Plan previo (18/12/2026)

1. Mantener IDs de archivo, contratos y relaciones revisadas existentes.
   Inventariar todos los archivos propios actuales dentro del alcance; conservar
   exclusiones de dependencias, toolchain, logs, salidas y metadatos del mapa.
2. Ampliar `tools/project_map.py` mediante un extractor separado fuera de
   `.agents`. Generar `simbolos.jsonl` y `comportamientos.jsonl`, y enriquecer
   `archivos.jsonl` con formato, tamano, lineas y cobertura de extraccion.
3. Analizar Python con AST; C/C++ con un analizador lexico que conserva
   ubicaciones y descarta comentarios/cadenas al localizar declaraciones y
   llamadas. Registrar includes resolubles, funciones, tipos, macros y
   declaraciones reconocidas. No afirmar equivalencia con un compilador:
   preprocesado, macros, sobrecargas y llamadas indirectas quedan limitados.
4. Describir estructura de JSON, INI, Markdown, scripts, mallas OBJ y modelos
   de vertices/aristas. Dar a cada archivo un registro raiz; un archivo de
   datos no se marca como codigo ni como carente de analisis.
5. Resolver conexiones solo con destino inequívoco y evidencia. Conservar
   nombres de llamadas externas/no resueltas como limites de cada simbolo,
   sin inventar enlaces ni copiar valores, secretos o bloques de codigo.
6. Vincular contratos existentes con casos de prueba realmente declarados y
   registrar tambien esos casos. Referenciar una prueba no acredita que paso.
   Revisar consistencia de IDs, huellas, ubicaciones, extremos y referencias.
7. Probar el extractor en fixtures temporales: comentarios/cadenas, funciones
   multilinea, overloads, herencia de visibilidad por include, rutas ambiguas,
   estructuras de datos, estabilidad de IDs y deteccion de cambios. Publicar
   los diez archivos documentales juntos y ejecutar `--check`.

## Formato y limites

Version documental 2.0: conserva los ocho archivos anteriores y agrega dos
indices centrales. No se crean carpetas por fuente ni se modifica el juego.
Los IDs de simbolo se derivan de archivo, tipo y nombre cualificado, con firma
para sobrecargas C/C++; no dependen de la linea o del cuerpo. Cambiar el nombre
o firma puede requerir migrar su identidad expresamente.

El inventario puede estar completo dentro del alcance mientras las llamadas,
los simbolos lexicos y la cobertura de comportamiento siguen siendo parciales.
Cada archivo declara su extractor y limites. No se incluyen valores escalares
de configuraciones ni inicializadores de variables; solo sus nombres y tipos.

Los generadores y pruebas quedan en `tools/` y `tests/`. El mapa no ejecuta
programas ni contiene scripts, temporales, historiales o copias de otras revisiones.
Validar el mapa no acredita UI, audio, hardware ni pruebas de ejecucion.

## Implementacion y comprobaciones

`tools/project_map_details.py` extrae la estructura y las referencias;
`tools/project_map.py` conserva el inventario y las relaciones revisadas,
fusiona referencias nuevas, verifica los indices y publica los diez archivos.
`tools/release.py` reconoce los dos JSONL nuevos como datos del mapa publicable.

Los 14 casos de `tests/test_project_map.py` verifican comentarios/literales,
visibilidad de imports/includes, callbacks, closures, clases, overloads,
prototipos, tablas, campos, claves, mallas, privacidad de valores escalares,
identidades y huellas. Incluyen el ciclo real publicar/verificar y comprueban
que un cambio del fuente haga fallar la verificacion. Dos regresiones existentes
de `tests/test_tools.py` comprueban exclusiones de entornos e IDs historicos.

Los registros de comportamientos identifican casos declarados y referencias
a suites; no contienen resultados de ejecucion ni implican cobertura total.
Las funciones sin comentario o docstring conservan una descripcion neutral
en lugar de inventar su finalidad. Una relacion no resuelta se conserva como
nombre pendiente, sin convertirla en un enlace a otro archivo o simbolo.
