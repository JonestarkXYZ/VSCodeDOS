# Python local y última compilación

## Plan de implementación

1. Crear `environments/windows/` y `environments/linux/`. Cada sistema descarga
   un Python propio, fijado en `environments/python-version`, y crea su `venv`.
2. Añadir lanzadores PowerShell/Bash que no requieren Python instalado. Usar uv
   0.9.18 local, con descarga HTTPS y SHA-256 fijado, para obtener CPython 3.12.12.
   Mantener intérprete, uv y caché dentro de la carpeta del sistema.
3. Hacer que `.vscode/tasks.json` y las entradas BAT/Bash existentes usen esos
   lanzadores. Reutilizar el venv si funciona y corresponde al Python local.
   Documentar ambos intérpretes con rutas relativas en la primera línea de
   todos los archivos Python propios.
4. Copiar el EXE recién compilado a `logs/build/ACTIVE.EXE` antes de ejecutarlo,
   también con `--compile-only`. No sustituirlo cuando falla la compilación.
5. Excluir dependencias locales de Git, mapa y exportación; conservar sus
   instrucciones y marcadores. Actualizar documentación y relaciones del mapa.
6. Comprobar instalación inicial, reutilización, argumentos con espacios,
   propagación de errores, pruebas Python, compilación DOS y mapa actualizado.

## Uso y límites

La primera ejecución requiere Internet para descargar uv y Python desde las
publicaciones de Astral en GitHub. Las siguientes reutilizan los archivos
locales. No se cambia el Python ni el PATH del equipo. Windows requiere
PowerShell 5.1 y x64; Linux requiere Bash, curl, tar, sha256sum y glibc, con
arquitectura x86_64 o aarch64. No se incluye soporte para Alpine/musl.

En Windows se usa `uv python install --no-bin --no-registry`: no se crean
accesos globales ni registros de Python durante las nuevas instalaciones.

Los venv no son portables entre sistemas o rutas: después de mover el proyecto,
el lanzador detecta la ruta base anterior y recrea el entorno si es necesario.
Una carpeta `venv` inválida se conserva renombrada antes de crear la nueva.
La reinstalación puede requerir Internet si falta el Python local.

`logs/build/ACTIVE.EXE` es un ejecutable DOS de Turbo C, para DOSBox o un entorno
DOS compatible. El nombre es fijo y cada compilación válida reemplaza la copia
anterior. Puede necesitar BGI y los recursos del programa original; copiar solo
el EXE no garantiza que el programa sea autónomo. `--prepare-only` no lo cambia.
