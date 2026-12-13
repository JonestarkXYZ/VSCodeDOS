# Entornos Python del proyecto

La tarea de VSCode prepara y reutiliza únicamente el entorno del sistema actual.
`python-version` fija CPython 3.12.12, independientemente del Python del equipo.

| Contenido local | Windows | Linux |
| --- | --- | --- |
| Python base | `windows/python/` | `linux/python/` |
| Intérprete del venv | `windows/venv/Scripts/python.exe` | `linux/venv/bin/python` |
| Gestor de descarga | `windows/uv/uv.exe` | `linux/uv/uv` |
| Caché | `windows/cache/` | `linux/cache/` |

Desde la raíz, cualquier script Python se puede ejecutar con estos lanzadores:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 tools/windows/build.py src/main.c --compile-only
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows/run_python.ps1 -m unittest discover -s tests -v
```

```bash
bash tools/linux/run_python.sh tools/linux/build.py src/main.c --compile-only
bash tools/linux/run_python.sh -m unittest discover -s tests -v
```

Sin argumentos, el lanzador prepara el entorno y muestra la versión de Python.
La primera ejecución necesita Internet. Las carpetas locales de ambos sistemas
se excluyen de Git y de la exportación; se conservan sus marcadores `.gitkeep`.
Consulta `docs/ENTORNOS_PYTHON.md` para los requisitos y límites.
