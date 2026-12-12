# VSBOX

Entorno Windows/Linux para compilar y ejecutar una unidad C/C++ con Turbo C 3 dentro de DOSBox desde VSCode.

## Requisitos

- VSCode, Python 3.10 o posterior y DOSBox.
- Git para el reinicio y el mantenimiento del mapa.
- Una copia local autorizada de Turbo C 3, en ZIP o carpeta. No se distribuye aquí.
- `tkinter` solo para el selector gráfico del instalador; no hace falta al pasar una ruta.

En Windows se usa `py -3`. En Linux se usa `python3`; en Debian/Ubuntu puedes instalar DOSBox con `sudo apt install dosbox` y el selector con `sudo apt install python3-tk`.

El lanzador busca DOSBox en PATH y, en Windows, en `Program Files (x86)/DOSBox-0.74-3` y `Program Files/DOSBox-0.74-3`. Para otras instalaciones usa `--dosbox "ruta/al/ejecutable"` o define la variable de entorno `DOSBOX` con la ruta del ejecutable, sin comillas internas.

## Instalar o reinstalar Turbo C

Escoge la carpeta de tu sistema:

| Sistema | Instalador | Compilar y ejecutar |
| --- | --- | --- |
| Windows | `tools/windows/setup_turboc3.py` | `tools/windows/build.py` |
| Linux | `tools/linux/setup_turboc3.py` | `tools/linux/build.py` |

Los archivos de `tools/` son implementaciones compartidas; las entradas por sistema delegan en ellas y no duplican lógica. Las rutas antiguas `tools/setup_turboc3.py`, `tools/build-windows.bat` y `tools/build-linux.sh` siguen funcionando.

En Windows, desde PowerShell:

```powershell
# Seleccionar ZIP o carpeta con la interfaz gráfica.
py -3 tools/windows/setup_turboc3.py
# Instalación limpia desde una ruta explícita; --force sustituye la anterior.
py -3 tools/windows/setup_turboc3.py "C:/ruta/Descargas/Turbo.C.3.2.zip" --force
```

Descargas puede estar redirigida a OneDrive: comprueba su ubicación real en el Explorador y sustituye la ruta del ejemplo.

En Linux:

```bash
python3 tools/linux/setup_turboc3.py "$HOME/Descargas/Turbo.C.3.2.zip" --force
```

Sin instalación previa, omite `--force`. También se admite una carpeta descomprimida: el instalador busca `BIN/TCC.EXE`, `INCLUDE/`, `LIB/` y `BGI/`. En el ZIP usado aquí la raíz está en `Turbo.C.3.2/WinRoot/TURBOC3`.

Primero se copia y prepara la instalación nueva en un temporal del proyecto; después se reemplaza `TURBOC3/`. Si el reemplazo falla, se recupera el directorio anterior. La fuente y el destino no pueden solaparse. Los archivos heredados que Git aún versiona en `TURBOC3/` se conservan si el paquete no trae esos archivos. El resto de la instalación anterior, incluyendo sus compilaciones locales, se sustituye.

## Ejecutar el archivo abierto

1. Abre esta carpeta como proyecto de VSCode.
2. Guarda y deja activo `src/main.c` u otro `.c`/`.cpp` dentro del proyecto.
3. Pulsa **Ctrl + Shift + B**.

La tarea elige la entrada Windows/Linux y prepara los archivos. Primero abre el selector DOS `TURBOC3/BUILD/FSSEL.EXE`, con la última opción guardada resaltada y una cuenta regresiva de **5 segundos**. Sin pulsar nada, continúa automáticamente con ese modo. Cualquier tecla detiene la cuenta: elige pantalla completa o ventana con las flechas o con `1`/`2`, y confirma con Enter. Escape cancela. El selector guarda `1` (pantalla completa) o `0` (ventana) en `TURBOC3/FULLSCR.CFG`; después se compila el archivo activo y se ejecuta en otra sesión DOSBox con el modo elegido.

El EXE del selector se reutiliza en cada ejecución. Solo se compila si falta o si cambia `projects/FSSELECT/FSSEL.C`. Así se puede reconstruir después de reinstalar Turbo C o limpiar los archivos locales.

El plazo se define con `AUTO_SECONDS` en ese fuente. Si todavía no existe una configuración válida, se usa pantalla completa por defecto.

El programa de ejemplo dibuja los cinco modelos de `models/` y espera una tecla al terminar. DOSBox se cierra al salir del programa.

Por consola:

```powershell
py -3 tools/windows/build.py src/main.c
py -3 tools/windows/build.py src/main.c --compile-only
```

```bash
python3 tools/linux/build.py src/main.c
python3 tools/linux/build.py src/main.c --fullscreen
```

Opciones comunes: `--dosbox RUTA`, `--compile-only` y `--prepare-only`. La ejecución normal siempre abre el selector. `--fullscreen` y `--windowed` permiten elegir directamente y omitirlo. `--compile-only` compila sin selector ni ejecución del programa.

## Flujo de compilación y diagnóstico

1. El archivo activo se copia a `TURBOC3/BUILD/ACTIVE.C` o `ACTIVE.CPP`.
2. `RUN.BAT` se copia a `TURBOC3/BIN/` con finales CRLF para DOS.
3. Una sesión DOSBox abre `FSSEL.EXE` y espera a que guarde `FULLSCR.CFG`, por Enter o al terminar la cuenta. La marca `TURBOC3/BUILD/FSSEL.OK` confirma la selección; cerrar la ventana o pulsar Escape cancela el build.
4. Se abre la sesión de compilación/ejecución con o sin `-fullscreen`, según lo guardado. Monta el proyecto como `C:` y la carpeta original del fuente como `D:` para resolver headers locales.
5. `RUN.BAT` compila con INCLUDE/LIB del toolchain, `projects/3D` y `D:` como rutas de headers, y enlaza `GRAPHICS.LIB`.
6. El ejecutable se genera en `TURBOC3/EXECUTE/ACTIVE.EXE`. Se ejecuta desde `C:/TURBOC3` para resolver `BGI`.
7. El lanzador exige la marca `TURBOC3/BUILD/RESULT.TXT` con `OK`: un cierre de DOSBox por sí solo no confirma compilación.

La última compilación queda en `logs/OUTPUT.TXT`; el historial, en `logs/LOG.TXT`. Los errores se muestran también en la terminal de la tarea. Si cierras DOSBox durante el programa, la marca solo acredita compilación, no finalización correcta del programa C.

El error anterior `Illegal command: RUN.BAT` ocurría porque la tarea abría DOSBox sin copiar ese BAT ni preparar el fuente. Se corrige delegando siempre en el lanzador.

Solo se compila el fuente activo; no se enlazan automáticamente otros `.c`/`.cpp`. Los includes y recursos dentro de DOS siguen las limitaciones de nombres 8.3. No ejecutes dos builds simultáneos: ambos usan `ACTIVE` y los mismos logs.

## Reiniciar archivos locales

El reinicio elimina lo que Git no tiene en su índice, incluidos ignorados: toolchain instalado, binarios, logs no versionados, archivos nuevos y directorios locales. Conserva `.git`, archivos con `git add`, cambios en archivos versionados y repositorios Git anidados. No equivale a `git reset --hard`.

```powershell
# Vista previa, sin borrar nada.
py -3 tools/reset_project.py
# Borrado explícito de lo no versionado.
py -3 tools/reset_project.py --apply
```

En Linux usa `python3` con los mismos argumentos. Antes de aplicar, guarda en Git los archivos que quieras conservar; los archivos nuevos de esta actualización también necesitan `git add`. El script exige que él mismo está en el índice antes de borrar. Después del reinicio, reinstala Turbo C. Los archivos heredados que siguen versionados dentro de `TURBOC3/` permanecen.

## Estructura y mapa

- `src/main.c`: programa gráfico actual.
- `models/`: cinco modelos de texto utilizados por `main.c`.
- `projects/3D/TRIGLUT.H`: tabla trigonométrica compartida; se regenera con `python3 tools/generate_trig_lut.py`.
- `projects/FSSELECT/FSSEL.C`: selector DOS que guarda el modo de pantalla.
- `tools/windows/` y `tools/linux/`: entradas por sistema operativo.
- `tools/build.py`, `tools/setup_turboc3.py`: lógica compartida.
- `tools/reset_project.py`: limpieza según el índice Git.
- `tools/RUN.BAT` y `tools/DOSDATE.C`: compilación DOS y fecha del log.
- `tests/test_tools.py`: pruebas aisladas de instalación, preparación y limpieza.
- `docs/ACTUALIZACION.md`: alcance y diagnóstico de la actualización.
- `.agents/readme.md`: instrucciones del mapa vigente; empezar aquí y en `.agents/proyecto.json`.
- `tools/project_map.py`: publica o verifica el mapa; no almacena ejecutables en `.agents`.

Las guías históricas `projects/3D/README.TXT` y `tools/BGI_MULTIPAGE_README.TXT` mencionan ejemplos que no están en este árbol. Se conservan como referencia; no son una lista de programas disponibles.

```powershell
py -3 -B -m unittest discover -s tests -v
py -3 -B tools/project_map.py --publish
py -3 -B tools/project_map.py --check
```

En Linux sustituye `py -3` por `python3`. El mapa enumera los archivos propios dentro del alcance declarado; las conexiones son verificadas pero parciales. Excluye Git, el toolchain instalado, logs históricos, temporales y sus propios metadatos. Conserva IDs existentes; un renombrado requiere actualizar el nodo manteniendo su ID.

La prueba real de la cuenta regresiva del selector es opcional: define `VSBOX_TEST_DOSBOX=1` antes de ejecutar las pruebas. Abre dos sesiones DOSBox con montajes temporales y comprueba ambos modos sin modificar tu configuración local.

## Licencia

El código propio usa `LICENSE`. Consulta `THIRD_PARTY_NOTICES.md` para Turbo C/Borland/Embarcadero. No publiques el toolchain, sus ZIP ni archivos propietarios sin autorización. `.gitignore` excluye nuevas instalaciones y resultados; no retira archivos previamente versionados.
