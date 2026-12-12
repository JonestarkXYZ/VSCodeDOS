# Mapa vigente de VSBOX

Leer este archivo y `proyecto.json`; resolver `raiz` desde `.agents/`.
Buscar rutas en `red.tsv` y consultar conexiones entrantes y salientes por ID.
Abrir el código antes de modificarlo: el mapa orienta y tiene conexiones parciales.

`red.tsv`: UTF-8, cuatro columnas con tabuladores reales. F: id, ruta, descripción.
E: origen, tipo, destino. Tipos i importa, c llama, r lee, w escribe, t prueba,
d documenta. Las rutas son relativas a la raíz, sin comodines. Ausencia de arista
no demuestra independencia. `evidencias.jsonl` explica ubicación y motivo.
`archivos.jsonl` registra IDs, revisión base y SHA-256 de bytes actuales.
`contratos.json` y `dinamicos.json` separan entradas variables de archivos concretos.
`revision.json` valida el mapa y no acredita pruebas de ejecución.

Mantener IDs existentes y no reciclar IDs retirados. Para renombrar, actualizar
primero la ruta del nodo conservando ID; publicar después. Añadir relaciones
solo tras verificarlas en código y actualizar `tools/project_map.py`.
Desde la raíz: `py -3 -B tools/project_map.py --publish` y luego `--check`.
En Linux usar `python3 -B`. El publicador prepara datos en un temporal externo a
esta carpeta y el verificador comprueba inventario, huellas, evidencias y limpieza.

Aquí solo hay los ocho documentos/datos del mapa actual. No añadir código,
cachés, pruebas, planes, copias históricas, respaldos ni resultados temporales.
El alcance excluye dependencias, Git, instalación Turbo C, logs y resultados.
Se incluyen las guías históricas porque siguen siendo documentación propia;
sus ejemplos ausentes no se crean como nodos. Los metadatos se excluyen del
inventario para evitar huellas autorreferentes; su conjunto se valida aparte.
