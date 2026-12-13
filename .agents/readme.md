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

## Flujo actual de ejecución

```mermaid
flowchart TD
    A["Ctrl + Shift + B: archivo guardado"] --> B[".vscode/tasks.json"]
    B --> RW["Windows: run_python.ps1 crea o reutiliza Python local y venv"]
    B --> RL["Linux: run_python.sh crea o reutiliza Python local y venv"]
    RW --> W["tools/windows/build.py con environments/windows/venv"]
    RL --> L["tools/linux/build.py con environments/linux/venv"]
    W --> P["tools/build.py: validar y preparar ACTIVE + RUN.BAT"]
    L --> P
    P --> Q{"¿Selector activado en config/settings.ini?"}
    Q -->|Sí| S["FSSEL.EXE: reutilizar o compilar desde FSSEL.C"]
    Q -->|No: modo guardado| D
    S --> C["Enter o plazo del INI: config/FULLSCR.CFG + FSSEL.OK"]
    S --> X["Escape o cierre: cancelar antes de compilar"]
    C --> D["DOSBox con modo elegido: C: proyecto, D: fuente"]
    D --> E["RUN.BAT: fecha con DOSDATE y compilación con TCC"]
    E --> F{"¿TCC correcto y EXE nuevo?"}
    F -->|No| R["Log de error; no ejecutar"]
    F -->|Sí| G["Copiar EXE a logs/build; RESULT.TXT = OK"]
    G --> H["Ejecutar ACTIVE.EXE desde C:/TURBOC3"]
    H --> I["Añadir historial y cerrar DOSBox"]
    R --> I
    I --> J["Python comprueba RESULT.TXT y devuelve éxito o fallo"]
```

El detalle ordenado, las funciones responsables y las variantes están en
`dinamicos.json`: `flujo_ejecucion` y `variantes`. Las rutas locales variables
se describen en `contratos.json`, sin inventar nodos para EXE o logs excluidos.

- Se prepara una unidad C/C++; incluir PPOLY.H activa exclusivamente el modulo
  src/paint_polygons.c, preparado como PPOLY.C/H y enlazado en RUN.BAT.
- La marca VSBOX_MOUSE_WHEEL_KEYS 1 activa tools/windows/mouse_wheel.py solo
  al ejecutar en Windows. Traduce rueda a RePag/AvPag en la ventana hija enfocada;
  SDL 1.2 usa windib solo en ese proceso. Selector y compile-only no lo activan.
- El Python fijado en environments/python-version se instala localmente con uv;
  los lanzadores conservan venv invalidos y propagan el codigo de salida.
  Distribuciones, venv, uv y caches no pertenecen al inventario publicable.
- RUN.BAT copia el EXE nuevo a logs/build/ACTIVE.EXE antes de ejecutar; CHECK
  tambien conserva la copia. Un fallo de compilacion no reemplaza la anterior.
- config/settings.ini activa el selector, configura el plazo y la ruta DOSBox.
- config/settings.ini fija dosbox.machine=vgaonly para evitar las bandas
  observadas con svga_s3 en paginas BGI; cambiar a svga_s3 si se necesita VESA.
  La sesion de capturas reutiliza este perfil. No se cambia AppData ni el selector.
- dosbox.cycles fija el presupuesto CPU de compilacion/ejecucion: 30000 por
  defecto, validado entre 1000 y 1000000; CONFIG solo modifica esa sesion DOSBox.
  config/FULLSCR.CFG conserva el modo local, migrado una vez desde TURBOC3.
- FSSEL lee el último modo (1 completa / 0 ventana); sin preferencia inicia
  en completa. Cualquier tecla detiene la cuenta. Las flechas actualizan solo
  las dos opciones; el marco se dibuja una vez. Escape cancela sin guardar.
- `select_screen` exige una marca FSSEL.OK nueva y un valor 0/1 antes de continuar.
- TCC usa INCLUDE/LIB del toolchain, projects/3D, BUILD y D: para headers locales;
  enlaza GRAPHICS.LIB. La fecha DOS es un auxiliar opcional, con texto de respaldo.
- RUN.BAT compila desde TURBOC3 con rutas cortas y BIN en PATH para que la linea
  DOS no se trunque y TCC encuentre TLINK al enlazar varias unidades.
- Si el elegido es `src/main.c`, inicializa BGI, dibuja los cinco modelos de
  `models/`, espera una tecla y cierra gráficos. Otros fuentes tienen su propio
  comportamiento: no se registra una llamada fija del lanzador a main.c.
- OUTPUT.TXT es el último log y LOG.TXT su historial. RESULT.TXT acredita
  compilación, no la finalización correcta del programa si se cierra DOSBox.
- run_dosbox usa logs como cwd y captura allí stdout.txt y stderr.txt; las rutas
  DOS siguen resolviéndose por las unidades montadas, no por el cwd del host.
- `--prepare-only` no abre DOSBox; `--compile-only` omite selector y ejecución;
  `--fullscreen`/`--windowed` omiten selector sin guardar una nueva preferencia.

## Operaciones auxiliares y alcance

El instalador por sistema delega en `tools/setup_turboc3.py` y prepara TURBOC3
desde una fuente local. `tools/reset_project.py` muestra primero los no
versionados y solo borra con --apply. `tools/release.py` audita el estado actual
y exporta una copia sin .git; las exportaciones previas en dist son instantáneas
y no sustituyen este mapa del árbol de trabajo.
Las licencias se agrupan en licenses y la versión se lee exclusivamente del
README. config/settings.ini se publica; config/FULLSCR.CFG y logs son locales.

## Mantenimiento

Mantener IDs existentes y no reciclar IDs retirados. Para renombrar, actualizar
primero la ruta del nodo conservando ID; publicar después. Añadir relaciones
solo tras verificarlas en código y actualizar `tools/project_map.py`.
Desde la raíz: `py -3 -B tools/project_map.py --publish` y luego `--check`.
En Linux usar `python3 -B`. El publicador prepara datos en un temporal externo a
esta carpeta y el verificador comprueba inventario, huellas, evidencias y limpieza.

Aquí solo hay los ocho documentos/datos del mapa actual. No añadir código,
cachés, pruebas, planes, copias históricas, respaldos ni resultados temporales.
El alcance excluye dependencias, Git, instalación Turbo C, logs y resultados.
Los ejemplos test/Cubo/COLOR.CPP y test/Show3D/MONA.CPP se incluyen expresamente;
el resto de test sigue fuera del inventario. Sus guias estan en
doc/OBJETOS_3D_EN_MOVIMIENTO.md y docs/VISOR_MONA.md. La malla fuente
models/model_mona.obj se incluye aunque otros OBJ compilados se excluyan.
La herramienta de secuencias esta en tools/windows/capture_dosbox.py.
Se incluyen las guías históricas porque siguen siendo documentación propia;
sus ejemplos ausentes no se crean como nodos. Los metadatos se excluyen del
inventario para evitar huellas autorreferentes; su conjunto se valida aparte.
