#!/usr/bin/env python3
"""Publica o valida el mapa documental; no ejecuta código dentro de .agents."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / ".agents"
EXCLUDED = {".git", ".agents", "TURBOC3", "Turbo.C.3.2", "test", "__pycache__"}
ROOT_OUTPUTS = {"LOG.TXT", "OUTPUT.TXT", "stdout.txt", "stderr.txt"}
MAP_FILES = {"readme.md", "proyecto.json", "red.tsv", "archivos.jsonl",
             "evidencias.jsonl", "contratos.json", "dinamicos.json", "revision.json"}
DESCRIPTIONS = {
    ".gitattributes": "Finales de línea portables y BAT con CRLF",
    ".gitignore": "Exclusiones de instalación y resultados locales",
    ".vscode/tasks.json": "Tarea de compilación por sistema operativo",
    "LICENSE": "Licencia del código propio",
    "README.md": "Instalación, ejecución, limpieza y mapa",
    "THIRD_PARTY_NOTICES.md": "Condiciones de herramientas de terceros",
    "docs/ACTUALIZACION.md": "Alcance y diagnóstico de actualización",
    "logs/.gitkeep": "Conserva el directorio de salida vacío",
    "src/main.c": "Visor BGI de cinco modelos geométricos",
    "projects/3D/README.TXT": "Guía 3D histórica; cita ejemplos ausentes",
    "projects/3D/TRIGLUT.H": "Tabla trigonométrica y funciones auxiliares",
    "projects/FSSELECT/FSSEL.C": "Selector DOS con último modo y cuenta regresiva",
    "tools/BGI_MULTIPAGE_README.TXT": "Referencia histórica de doble página BGI",
    "tools/DOSDATE.C": "Escribe fecha y hora DOS para el log",
    "tools/RUN.BAT": "Compila, registra resultado y ejecuta en DOS",
    "tools/build.py": "Preparación y lanzamiento compartido de DOSBox",
    "tools/build-linux.sh": "Entrada Linux anterior compatible",
    "tools/build-windows.bat": "Entrada Windows anterior compatible",
    "tools/generate_trig_lut.py": "Genera TRIGLUT.H con Python",
    "tools/setup_turboc3.py": "Instalador compartido desde ZIP o carpeta",
    "tools/reset_project.py": "Vista previa o limpieza de no versionados",
    "tools/project_map.py": "Publicación y verificación del mapa",
    "tests/test_tools.py": "Pruebas aisladas de instalación, build y limpieza",
    "tests/fixtures/SELKEY.C": "Prueba DOS de flechas y repintado del selector",
}


def inventory() -> list[str]:
    """Recorre solo archivos propios; poda dependencias, salidas y metadatos."""
    paths = []
    for directory, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(name for name in dirs if name not in EXCLUDED
                         and not name.startswith("vsbox-install-")
                         and not (Path(directory) / name).is_symlink())
        for name in sorted(files):
            path = Path(directory) / name
            relative = path.relative_to(ROOT).as_posix()
            if path.is_symlink() or relative in ROOT_OUTPUTS:
                continue
            if relative.startswith("logs/") and relative != "logs/.gitkeep":
                continue
            if path.suffix.lower() in {".zip", ".exe", ".obj", ".pyc", ".pyo"}:
                continue
            paths.append(relative)
    return sorted(paths)


def description(path: str) -> str:
    """Mantiene descripciones breves sin copiar contenido de archivos."""
    if path in DESCRIPTIONS:
        return DESCRIPTIONS[path]
    if path.startswith("models/"):
        return "Modelo geométrico de vértices y aristas"
    if path.startswith(("tools/windows/", "tools/linux/")):
        return "Entrada por sistema para " + Path(path).stem
    return "Archivo propio; relaciones pendientes de revisar"


def previous_ids() -> dict[str, int]:
    """Preserva los identificadores ya publicados; falla ante duplicados."""
    result = {}
    path = MAP / "red.tsv"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#"):
                continue
            fields = line.split("\t")
            if len(fields) != 4:
                raise ValueError("Fila TSV con número incorrecto de columnas")
            if fields[0] == "F":
                if fields[2] in result or int(fields[1]) in result.values():
                    raise ValueError("ID o ruta duplicada en el mapa anterior")
                result[fields[2]] = int(fields[1])
    return result


def collect_edges(paths, ids):
    """Combina referencias documentales comprobadas y llamadas revisadas a mano."""
    edges, evidence = set(), []

    def add(source, kind, target, token, reason):
        if source not in ids or target not in ids:
            raise ValueError(f"Extremo inexistente: {source} -> {target}")
        content = (ROOT / source).read_text(encoding="utf-8")
        line = next((n for n, text in enumerate(content.splitlines(), 1) if token in text), None)
        if line is None:
            raise ValueError(f"Evidencia ausente: {source}: {token}")
        edge = (ids[source], kind, ids[target])
        if edge not in edges:
            edges.add(edge)
            evidence.append({"origen": edge[0], "tipo": kind, "destino": edge[2],
                             "archivo": source, "linea": line, "motivo": reason})

    for path in paths:
        if Path(path).suffix.lower() in {".md", ".txt"}:
            content = (ROOT / path).read_text(encoding="utf-8")
            for target in paths:
                if target != path and target in content:
                    add(path, "d", target, target, "Referencia documental a ruta existente")
    for platform in ("windows", "linux"):
        for name in ("build", "setup_turboc3"):
            add(f"tools/{platform}/{name}.py", "c", f"tools/{name}.py", f'"{name}.py"',
                "runpy ejecuta la implementación compartida")
        add(".vscode/tasks.json", "c", f"tools/{platform}/build.py", f"tools/{platform}/build.py",
            "Tarea de proceso elige el lanzador según el sistema")
    add("tools/build-windows.bat", "c", "tools/windows/build.py", "windows\\build.py", "Entrada anterior delega en Python")
    add("tools/build-linux.sh", "c", "tools/linux/build.py", "linux/build.py", "Entrada anterior delega en Python")
    add("tools/build.py", "r", "tools/RUN.BAT", '"RUN.BAT"', "Lee BAT para instalarlo con CRLF")
    add("tools/build.py", "c", "projects/FSSELECT/FSSEL.C", '"FSSEL.C"', "Compila el selector si hace falta y ejecuta su EXE antes del build")
    add("tools/setup_turboc3.py", "r", "tools/RUN.BAT", '"RUN.BAT"', "Instala el BAT propio dentro del toolchain")
    add("tools/RUN.BAT", "c", "tools/DOSDATE.C", "IF EXIST C:\\tools\\DOSDATE.C TCC.EXE", "Compila auxiliar propio y ejecuta su binario")
    add("tools/generate_trig_lut.py", "w", "projects/3D/TRIGLUT.H", '"TRIGLUT.H"', "Escribe la tabla generada")
    for index in range(1, 6):
        add("src/main.c", "r", f"models/model{index}.txt", f"model{index}.txt", "loadModel abre el modelo por ruta DOS absoluta")
    for name in ("build", "setup_turboc3"):
        add("tests/test_tools.py", "t", f"tools/{name}.py", f'load_tool("{name}")', "Carga y prueba la herramienta real con recursos temporales")
    add("tests/test_tools.py", "t", "tools/reset_project.py", 'ROOT / "tools/reset_project.py"', "Ejecuta limpieza en un repositorio temporal")
    add("tests/test_tools.py", "t", "tools/project_map.py", 'load_tool("project_map")', "Comprueba estabilidad y reserva de IDs en árbol temporal")
    add("tests/test_tools.py", "r", "projects/FSSELECT/FSSEL.C", 'ROOT / "projects/FSSELECT/FSSEL.C"', "Usa el fuente del selector para verificar caché y recompilación")
    add("tests/test_tools.py", "t", "projects/FSSELECT/FSSEL.C", "def test_real_selector_timeout_preserves_both_saved_modes", "Prueba opcional real en DOSBox: cuenta regresiva con modos guardados 0/1")
    add("tests/test_tools.py", "t", "tests/fixtures/SELKEY.C", 'ROOT / "tests/fixtures/SELKEY.C"', "Compila y ejecuta la regresión del repintado en un montaje DOS temporal")
    add("tests/fixtures/SELKEY.C", "i", "projects/FSSELECT/FSSEL.C", '#include "FSSEL.C"', "Incluye una copia del selector real con teclado simulado y contadores conio")
    for target in (".vscode/tasks.json", "tools/build.py", "tools/setup_turboc3.py", "tools/RUN.BAT", "src/main.c"):
        add("tools/project_map.py", "r", target, target, "Lee este archivo para validar conexiones declaradas")
    return sorted(edges), sorted(evidence, key=lambda item: (item["origen"], item["tipo"], item["destino"]))


def json_text(value):
    """Serializa datos UTF-8 con saltos reales y formato estable."""
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def build_bundle(date, old_revision=None):
    """Prepara toda la revisión en memoria antes de publicarla fuera del mapa."""
    paths = inventory()
    old_ids = previous_ids()
    # Conservar también el límite histórico: un ID retirado nunca se recicla.
    metadata_path = MAP / "proyecto.json"
    watermark = (json.loads(metadata_path.read_text(encoding="utf-8")).get("siguiente_id", 1)
                 if metadata_path.exists() else 1)
    next_id = max(max(old_ids.values(), default=0) + 1, watermark)
    ids = {}
    for path in paths:
        if path in old_ids:
            ids[path] = old_ids[path]
        else:
            ids[path] = next_id
            next_id += 1
    edges, evidence = collect_edges(paths, ids)
    revision = old_revision or subprocess.check_output(
        ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
    rows = ["# F id ruta descripcion / E origen tipo destino; cuatro columnas TSV"]
    rows.extend(f"F\t{ids[path]}\t{path}\t{description(path)}" for path in paths)
    rows.extend(f"E\t{source}\t{kind}\t{target}" for source, kind, target in edges)
    records = [{"id": ids[path], "ruta": path, "revision_git_base": revision,
                "sha256": hashlib.sha256((ROOT / path).read_bytes()).hexdigest()}
               for path in paths]
    project = {
        "nombre": "VSBOX", "raiz": "..", "actualizado_utc": date,
        "revision_git_base": revision, "estado": "árbol de trabajo; incluye cambios locales",
        "entradas": ["README.md", ".vscode/tasks.json", "tools/windows/setup_turboc3.py",
                     "tools/linux/setup_turboc3.py", "src/main.c"],
        "cobertura": {"inventario": "completa dentro del alcance", "conexiones": "parcial"},
        "alcance": "Archivos propios actuales: código, configuración, modelos, pruebas y documentación",
        "exclusiones": sorted(EXCLUDED) + ["logs excepto .gitkeep", "salidas raíz", "ZIP/EXE/OBJ/bytecode", "vsbox-install-*", "enlaces simbólicos"],
        "limites": ["Metadatos de .agents se verifican aparte y se excluyen del inventario para evitar autorreferencia",
                    "TURBOC3 y logs históricos excluidos incluso si tienen archivos heredados versionados",
                    "No demuestra todas las llamadas internas ni comportamiento gráfico o compatibilidad Linux real",
                    "Nuevos archivos sin descripción específica requieren revisar sus relaciones"],
        "siguiente_id": next_id
    }
    contracts = {"contratos": [
        {"id": "fuente_activo", "origen": "tools/build.py", "entrada": "source",
         "regla": "Archivo .c/.cpp existente cuya ruta resuelta está dentro de la raíz",
         "salidas": ["TURBOC3/BUILD/ACTIVE.C o ACTIVE.CPP", "TURBOC3/BIN/RUN.BAT"],
         "evidencia": "prepare_source y build_command"},
        {"id": "modo_pantalla", "origen": "tools/build.py", "entrada": "Elección interactiva en FSSEL.EXE",
         "regla": "Reutilizar el EXE o compilar FSSEL.C; esperar Enter o cinco segundos sin teclas para aceptar el último modo; 1 completa / 0 ventana",
         "salidas": ["TURBOC3/BUILD/FSSEL.EXE", "TURBOC3/FULLSCR.CFG", "TURBOC3/BUILD/FSSEL.OK"],
         "evidencia": "ensure_selector, select_screen y projects/FSSELECT/FSSEL.C"},
        {"id": "toolchain_local", "origen": "tools/setup_turboc3.py", "entrada": "source_path",
         "regla": "ZIP o carpeta local con BIN/TCC.EXE, INCLUDE, LIB y BGI; no solapar destino",
         "salida": "TURBOC3/", "evidencia": "find_toolchain_root, copy_toolchain, install_from_zip"},
        {"id": "limpieza_git", "origen": "tools/reset_project.py", "entrada": "índice Git local",
         "regla": "git clean -ndx; --apply usa -fdx desde la raíz comprobada; conserva repos anidados",
         "evidencia": "main"}]}
    dynamics = {"operaciones": [
        {"origen": "tools/build.py", "contrato": "fuente_activo", "destino": "DOSBOX/--dosbox/PATH o instalación Windows; D: apunta al directorio fuente"},
        {"origen": "projects/FSSELECT/FSSEL.C", "contrato": "modo_pantalla", "destino": "Guarda configuración y marca en C:/TURBOC3; la elección determina -fullscreen del programa"},
        {"origen": "tools/setup_turboc3.py", "contrato": "toolchain_local", "destino": "Selección GUI o argumento local; extracción y reemplazo temporal"},
        {"origen": "tools/reset_project.py", "contrato": "limpieza_git", "destino": "No versionados e ignorados concretos decididos por Git"},
        {"origen": "tools/RUN.BAT", "contrato": "fuente_activo", "destino": "TCC compila ACTIVE, DOSDATE, enlaza GRAPHICS.LIB y escribe ejecutable/log/marca"},
        {"origen": "tools/project_map.py", "destino": "Lee el inventario propio y escribe los ocho metadatos de .agents; --check solo lee"}]}
    validation = {"estado": "válido", "actualizado_utc": date, "archivos": len(paths), "conexiones": len(edges),
                  "evidencias": len(evidence), "sha256": "bytes reales del árbol de trabajo",
                  "comprobaciones": ["rutas existentes", "IDs y rutas únicos", "extremos válidos",
                                      "conexiones sin duplicados", "evidencia textual y línea", "huellas e inventario", "solo metadatos vigentes"],
                  "pruebas_runtime": "No se ejecutan durante publicación/verificación del mapa"}
    readme = """# Mapa vigente de VSBOX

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
"""
    return {"readme.md": readme, "proyecto.json": json_text(project), "red.tsv": "\n".join(rows) + "\n",
            "archivos.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records),
            "evidencias.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in evidence),
            "contratos.json": json_text(contracts), "dinamicos.json": json_text(dynamics),
            "revision.json": json_text(validation)}


def main():
    """Compara revisión completa o publica datos coherentes tras prepararlos."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--publish", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        if args.check:
            actual = {path.name for path in MAP.iterdir()}
            if actual != MAP_FILES or any(not path.is_file() for path in MAP.iterdir()):
                raise ValueError(".agents contiene archivos faltantes, sobrantes o directorios")
            metadata = json.loads((MAP / "proyecto.json").read_text(encoding="utf-8"))
            bundle = build_bundle(metadata["actualizado_utc"], metadata["revision_git_base"])
            for name, content in bundle.items():
                if (MAP / name).read_text(encoding="utf-8") != content:
                    raise ValueError(f"Mapa desactualizado o inválido: {name}; revisar y publicar")
        else:
            date = datetime.now(timezone.utc).isoformat(timespec="seconds")
            bundle = build_bundle(date)
            if MAP.exists() and {path.name for path in MAP.iterdir()} - MAP_FILES:
                raise ValueError(".agents contiene archivos ajenos al mapa; revisarlos primero")
            with tempfile.TemporaryDirectory(prefix="vsbox-map-") as name:
                stage = Path(name)
                for filename, content in bundle.items():
                    (stage / filename).write_text(content, encoding="utf-8", newline="\n")
                MAP.mkdir(exist_ok=True)
                for filename in sorted(bundle):
                    shutil.copyfile(stage / filename, MAP / filename)
        print("Mapa verificado." if args.check else "Mapa publicado. Ejecuta --check para verificarlo.")
        return 0
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
