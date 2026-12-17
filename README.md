# VSBOX

NAVIA.CPP abre el entrenador visual DOSBox con formulario y paneles.
El modo numerico se elige con `--native`. Consulta [el entrenamiento de NAVIA](projects/Arcade_IA/docs/ENTRENAMIENTO_NAVIA.md).

**Versión: 1.0.0**

Entorno Windows/Linux para compilar y ejecutar una unidad C/C++ con Turbo C 3 dentro de DOSBox desde VSCode.

## Requisitos

- VSCode y DOSBox. Python 3.12.12 se prepara automáticamente dentro del proyecto.
- Internet en el primer uso para descargar Python y uv; después se reutilizan.
- Windows x64 con PowerShell 5.1, o Linux x86_64/aarch64 con glibc, Bash, curl,
  tar y sha256sum.
- Git para el reinicio y el mantenimiento del mapa.
- Una copia local autorizada de Turbo C 3, en ZIP o carpeta. No se distribuye aquí.
- `tkinter` solo para el selector gráfico del instalador; no hace falta al pasar una ruta.

La tarea usa `tools/windows/run_python.ps1` o `tools/linux/run_python.sh` para
crear y reutilizar el entorno de `environments/`. No necesita el Python del
equipo ni cambia su PATH. Consulta [los entornos](environments/README.md) y
[los requisitos y límites](docs/ENTORNOS_PYTHON.md). En Debian/Ubuntu puedes
instalar DOSBox con `sudo apt install dosbox`. Los comandos antiguos `py -3`
y `python3` siguen disponibles si tienes Python 3.10 o posterior instalado.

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
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 tools/windows/setup_turboc3.py
# Instalación limpia desde una ruta explícita; --force sustituye la anterior.
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 tools/windows/setup_turboc3.py "C:/ruta/Descargas/Turbo.C.3.2.zip" --force
```

Descargas puede estar redirigida a OneDrive: comprueba su ubicación real en el Explorador y sustituye la ruta del ejemplo.

En Linux:

```bash
bash tools/linux/run_python.sh tools/linux/setup_turboc3.py "$HOME/Descargas/Turbo.C.3.2.zip" --force
```

Sin instalación previa, omite `--force`. También se admite una carpeta descomprimida: el instalador busca `BIN/TCC.EXE`, `INCLUDE/`, `LIB/` y `BGI/`. En el ZIP usado aquí la raíz está en `Turbo.C.3.2/WinRoot/TURBOC3`.

Primero se copia y prepara la instalación nueva en un temporal del proyecto; después se reemplaza `TURBOC3/`. Si el reemplazo falla, se recupera el directorio anterior. La fuente y el destino no pueden solaparse. La instalación anterior, incluidas sus compilaciones locales, se sustituye.

## Ejecutar el archivo abierto

1. Abre esta carpeta como proyecto de VSCode.
2. Guarda y deja activo `src/main.c` u otro `.c`/`.cpp` dentro del proyecto.
3. Pulsa **Ctrl + Shift + B**.

La tarea elige la entrada Windows/Linux y prepara los archivos. Si el selector está activado en `config/settings.ini`, abre `TURBOC3/BUILD/FSSEL.EXE` con la última opción guardada y la cuenta regresiva configurada. Sin pulsar nada, continúa automáticamente con ese modo. Cualquier tecla detiene la cuenta: elige con las flechas o con `1`/`2` y confirma con Enter. Escape cancela. El selector guarda `1` (pantalla completa) o `0` (ventana) en `config/FULLSCR.CFG`; después compila el archivo activo y lo ejecuta con el modo elegido.

El EXE del selector se reutiliza en cada ejecución. Solo se compila si falta o si cambia `projects/FSSELECT/FSSEL.C`. Así se puede reconstruir después de reinstalar Turbo C o limpiar los archivos locales.

El plazo se define en el INI, con 5 segundos por defecto. Si todavía no existe una preferencia local, se usa pantalla completa. La preferencia anterior de `TURBOC3/FULLSCR.CFG` se migra una vez y se conserva al reinstalar el toolchain.

## Configuración

Edita `config/settings.ini`:

```ini
[display]
selector_enabled = true
countdown_seconds = 5

[dosbox]
executable =
```

- `selector_enabled = false`: omite el selector y usa el último modo de `config/FULLSCR.CFG`.
- `countdown_seconds`: espera de 1 a 60 segundos antes de aceptar automáticamente.
- `executable`: ruta opcional a DOSBox, sin comillas internas. Prioridad: `--dosbox`, variable `DOSBOX`, esta ruta y detección habitual.

`settings.ini` guarda opciones compartidas y admite futuras secciones. `FULLSCR.CFG` es estado local ignorado por Git; puedes cambiarlo a `0` o `1` con el selector desactivado. La versión se edita únicamente en la línea **Versión** de este README; el empaquetador lee esa línea.

El programa de ejemplo dibuja los cinco modelos de `models/` y espera una tecla al terminar. DOSBox se cierra al salir del programa.

Por consola:

```powershell
tools\build-windows.bat src/main.c
tools\build-windows.bat src/main.c --compile-only
```

```bash
bash tools/build-linux.sh src/main.c
bash tools/build-linux.sh src/main.c --fullscreen
```

Opciones comunes: `--dosbox RUTA`, `--compile-only` y `--prepare-only`. La ejecución normal consulta la configuración del selector. `--fullscreen` y `--windowed` permiten elegir directamente y omitirlo. `--compile-only` compila sin selector ni ejecución del programa.

## Flujo de compilación y diagnóstico

1. El archivo activo se copia a `TURBOC3/BUILD/ACTIVE.C` o `ACTIVE.CPP`.
2. `RUN.BAT` se copia a `TURBOC3/BIN/` con finales CRLF para DOS.
3. Si está activado, una sesión DOSBox abre `FSSEL.EXE` y espera a que guarde `config/FULLSCR.CFG`, por Enter o al terminar la cuenta. La marca `TURBOC3/BUILD/FSSEL.OK` confirma la selección; cerrar o pulsar Escape cancela el build. Si está desactivado, se lee la preferencia sin abrir el selector.
4. Se abre la sesión de compilación/ejecución con o sin `-fullscreen`, según lo guardado. Monta el proyecto como `C:` y la carpeta original del fuente como `D:` para resolver headers locales.
5. `RUN.BAT` compila con INCLUDE/LIB del toolchain, `projects/3D` y `D:` como rutas de headers, y enlaza `GRAPHICS.LIB`.
6. El ejecutable se genera en `TURBOC3/EXECUTE/ACTIVE.EXE` y se copia a `logs/build/ACTIVE.EXE` antes de ejecutarlo, también con `--compile-only`. Una compilación fallida conserva la copia válida anterior. Se ejecuta desde `C:/TURBOC3` para resolver `BGI`.
7. El lanzador exige la marca `TURBOC3/BUILD/RESULT.DAT` con `OK`: un cierre de DOSBox por sí solo no confirma compilación.

La última compilación queda en `logs/OUTPUT.LOG`; el historial, en `logs/LOG.LOG`. Las salidas capturadas por Python quedan en `logs/stdout.log` y `logs/stderr.log`. SDL clasico puede generar ademas sus propios `stdout.txt` y `stderr.txt` dentro de logs. DOSBox trabaja desde `logs/`, manteniendo el proyecto montado como C:. Los errores de compilación se muestran también en la terminal de la tarea. Si cierras DOSBox durante el programa, la marca solo acredita compilación, no finalización correcta del programa C.

El error anterior `Illegal command: RUN.BAT` ocurría porque la tarea abría DOSBox sin copiar ese BAT ni preparar el fuente. Se corrige delegando siempre en el lanzador.

Solo se compila el fuente activo; no se enlazan automáticamente otros `.c`/`.cpp`. Los includes y recursos dentro de DOS siguen las limitaciones de nombres 8.3. No ejecutes dos builds simultáneos: ambos usan `ACTIVE` y los mismos logs.

Puedes copiar `logs/build/ACTIVE.EXE` para guardarlo aparte. Es un ejecutable DOS;
puede necesitar DOSBox, BGI y los recursos del programa original.

## Reiniciar archivos locales

El reinicio elimina lo que Git no tiene en su índice, incluidos ignorados: toolchain instalado, binarios, logs no versionados, archivos nuevos y directorios locales. Conserva `.git`, archivos con `git add`, cambios en archivos versionados y repositorios Git anidados. No equivale a `git reset --hard`.

```powershell
# Vista previa, sin borrar nada.
py -3 tools/reset_project.py
# Borrado explícito de lo no versionado.
py -3 tools/reset_project.py --apply
```

En Linux usa `python3` con los mismos argumentos. Antes de aplicar, guarda en Git los archivos que quieras conservar. El script exige que él mismo esté en el índice antes de borrar. Después del reinicio, reinstala Turbo C. En esta versión pública no se versiona ningún archivo dentro de `TURBOC3/`.

## Estructura y mapa

- `src/main.c`: programa gráfico actual.
- `models/`: cinco modelos de texto utilizados por `main.c`.
- `config/`: opciones compartidas y preferencia local del modo de pantalla.
- `licenses/`: licencia del código propio y avisos de dependencias externas.
- `projects/3D/TRIGLUT.H`: tabla trigonométrica compartida; se regenera con `python3 tools/generate_trig_lut.py`.
- `projects/FSSELECT/FSSEL.C`: selector DOS que guarda el modo de pantalla.
- `tools/windows/` y `tools/linux/`: entradas por sistema operativo.
- `environments/windows/` y `environments/linux/`: Python base, venv, uv y caché locales; `environments/python-version` fija la versión.
- `logs/build/ACTIVE.EXE`: copia de la última compilación válida, lista para guardar aparte.
- `tools/build.py`, `tools/setup_turboc3.py`: lógica compartida.
- `tools/reset_project.py`: limpieza según el índice Git.
- `tools/RUN.BAT` y `tools/DOSDATE.C`: compilación DOS y fecha del log.
- `tests/`: pruebas y fixtures comunes de herramientas, audio, ARCADE y NAVIA.
- `docs/ACTUALIZACION.md`: alcance y diagnóstico de la actualización.
- `docs/PUBLICACION.md`: contenido publicable y creación de un repositorio limpio.
- `tools/release.py`: audita y exporta los fuentes sin instalación local ni historial Git.
- `.agents/readme.md`: instrucciones del mapa vigente; empezar aquí y en `.agents/proyecto.json`.
- `tools/project_map.py`: publica o verifica el mapa; no almacena ejecutables en `.agents`.

Las guías históricas `projects/3D/README.TXT` y `tools/BGI_MULTIPAGE_README.TXT` mencionan ejemplos que no están en este árbol. Se conservan como referencia; no son una lista de programas disponibles.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 -B -m unittest discover -s tests -v
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 -B tools/project_map.py --publish
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 -B tools/project_map.py --check
```

En Linux usa `tools/linux/run_python.sh -B` para ejecutar las mismas herramientas. El mapa enumera los archivos propios dentro del alcance declarado; las conexiones son verificadas pero parciales. Excluye Git, el toolchain instalado, logs históricos, temporales y sus propios metadatos. Conserva IDs existentes; un renombrado requiere actualizar el nodo manteniendo su ID.

Las pruebas DOSBox reales son opcionales: define `VSBOX_TEST_DOSBOX=1` antes de ejecutar las pruebas. Comprueban la cuenta regresiva de ambos modos y las flechas con montajes temporales, sin modificar tu configuración local.

## Publicar la versión 1.0.0

Se publican los fuentes propios, modelos, documentación, configuración compartida de VSCode, pruebas y `.agents/`. Se excluyen `TURBOC3/`, paquetes de terceros, ejecutables, objetos, logs locales, cachés y datos privados.

```powershell
py -3 -B tools/release.py --check
py -3 -B tools/release.py --build
```

El primer comando devuelve error si detecta material excluido en el historial. El segundo crea `dist/VSBOX-1.0.0/`, su ZIP y un manifiesto SHA-256, sin copiar `.git` ni su historial. No sobrescribe una exportación existente. Desde esa carpeta se puede iniciar un repositorio público nuevo; sigue `docs/PUBLICACION.md`. Ignorar o borrar un archivo en el último commit no lo elimina de commits anteriores.

Validación disponible: pruebas Python y DOSBox en Windows. La ejecución en Linux aún está pendiente. El visor es un ejemplo con los modelos incluidos; su lector no valida por completo modelos externos o modificados.

## Licencia

El código propio usa `licenses/LICENSE`. Consulta `licenses/THIRD_PARTY_NOTICES.md` para Turbo C/Borland/Embarcadero. No publiques el toolchain, sus ZIP ni archivos propietarios sin autorización. `.gitignore` excluye nuevas instalaciones y resultados; no retira archivos previamente versionados.

## Historial de cambios

### 1.0.0 — 2026-12-12

Primera versión preparada para publicación pública de los fuentes de VSBOX.

- Entradas separadas para Windows y Linux, con lógica Python compartida.
- Tarea de VSCode para compilar y ejecutar el archivo C/C++ activo en DOSBox.
- Instalación local de Turbo C desde ZIP/carpeta, sin distribuir el toolchain.
- Selector DOS reutilizable, último modo guardado y cuenta regresiva de 5 s.
- Configuración en `config/`, licencias en `licenses/` y salidas en `logs/`.
- Actualización parcial de las opciones para evitar reconstruir el marco.
- Logs locales, propagación de errores de compilación y limpieza con vista previa.
- Mapa documental `.agents/`, pruebas y exportación de fuentes para publicación.

Validado en Windows con Python y DOSBox. Las entradas Linux comparten la misma
lógica y tienen revisión de sintaxis; falta ejecutar el flujo en un Linux real.
La compilación admite una unidad C/C++ por ejecución y conserva los límites DOS
de nombres 8.3 para headers y recursos.

ARCADE e IA de entrenamiento: [projects/Arcade_IA/README.md](projects/Arcade_IA/README.md).
Incluye fuentes, modelos 3D, configuracion, pruebas y datos de aprendizaje;
DOSBox monta esa carpeta como `A:`.

Las salidas generadas usan `.log` para registros y `.dat` para datos; ambas
extensiones se ignoran. El contrato esta en [docs/EXTENSIONES_SALIDAS.md](docs/EXTENSIONES_SALIDAS.md).
