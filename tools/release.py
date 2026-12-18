# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Audita fuentes publicables o exporta VSBOX sin Git ni herramientas externas."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ALLOWED_ROOT = {".gitattributes", ".gitignore", "AGENTS.md", "README.md"}
ALLOWED_DIRS = {"src", "models", "projects", "tools", "tests", "docs", "licenses", "config"}
# Exportar instrucciones de entornos, nunca sus distribuciones de terceros.
ENVIRONMENT_FILES = {"environments/README.md", "environments/python-version",
                     "environments/windows/.gitkeep", "environments/linux/.gitkeep"}
MAP_FILES = {"readme.md", "proyecto.json", "red.tsv", "archivos.jsonl",
             "evidencias.jsonl", "contratos.json", "dinamicos.json", "revision.json",
             "simbolos.jsonl", "comportamientos.jsonl"}
BLOCKED_DIRS = {".git", "turboc3", "turbo.c.3.2", "__pycache__", ".venv", "venv",
                "node_modules", "dist", "test"}
BLOCKED_SUFFIXES = {".exe", ".obj", ".dll", ".lib", ".bgi", ".raw", ".zip", ".7z",
                    ".pyc", ".pyo", ".pem", ".key", ".p12", ".pfx", ".log", ".dat"}
PUBLIC_EXAMPLES = {"projects/Arcade_IA/src/ARCADE.CPP", "projects/Arcade_IA/src/NAVIA.CPP",
                   "projects/Arcade_IA/src/NAVPOL.H", "projects/Arcade_IA/src/NAVNET.H",
                   "projects/Arcade_IA/src/NAVPAR.H", "projects/Arcade_IA/src/NAVFAST.H"}
PATTERNS = [
    ("posible credencial", re.compile(
        r"github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|"
        r"AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("ruta personal", re.compile(
        r"[A-Za-z]:[\\/](?:Users|\.vscode)[\\/]|"
        r"/(?:home|Users)/[A-Za-z0-9_.-]+(?:/|$)", re.I)),
]


def blocked_path(name: str) -> bool:
    """Reglas comunes para contenidos locales y dependencias no distribuibles."""
    path = Path(name)
    parts = tuple(part.lower() for part in path.parts)
    if not parts:
        return False
    return (any(part in BLOCKED_DIRS and not (part == 'test' and name in PUBLIC_EXAMPLES) for part in parts)
            or (parts[0] == "environments" and name not in ENVIRONMENT_FILES)
            or name in {"config/FULLSCR.CFG", "projects/Arcade_IA/config/NAVIA.CFG"}
            or ("logs" in parts and path.name != ".gitkeep")
            or (path.suffix.lower() in BLOCKED_SUFFIXES and not (
                name.startswith("projects/Arcade_IA/models/") and path.suffix.lower() == ".obj"))
            or (path.name.startswith(".env") and path.name != ".env.example")
            # SDL clasico puede generar estos TXT incluso sin redireccion del host.
            or path.name.lower() in {"stdout.txt", "stderr.txt", "output.txt", "log.txt"}
            or any(part.startswith(("vsbox-install-", "vsbox-release-")) for part in parts))


def candidates(root: Path) -> list[str]:
    """Usa el índice y nuevos no ignorados; también funciona en la copia sin Git."""
    if (root / ".git").exists():
        data = subprocess.check_output(
            ["git", "-C", str(root), "ls-files", "-c", "-o", "--exclude-standard", "-z"])
        return sorted(set(name for name in data.decode("utf-8").split("\0") if name))
    names = []
    for directory, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs if name.lower() not in BLOCKED_DIRS or name.lower() == 'test']
        for name in files:
            names.append((Path(directory) / name).relative_to(root).as_posix())
    return sorted(names)


def audit(root: Path) -> tuple[list[str], list[str], list[str]]:
    """Devuelve fuentes, exclusiones y problemas sin mostrar contenido sensible."""
    public, excluded, issues = [], [], []
    for name in candidates(root):
        path = root / name
        parts = Path(name).parts
        if blocked_path(name):
            excluded.append(name)
            continue
        allowed = (name in ALLOWED_ROOT or parts[0] in ALLOWED_DIRS or name in PUBLIC_EXAMPLES
                   or name == 'doc/OBJETOS_3D_EN_MOVIMIENTO.md'
                   or name in ENVIRONMENT_FILES
                   or name == "logs/.gitkeep" or name == ".vscode/tasks.json"
                   or (len(parts) == 2 and parts[0] == ".agents" and parts[1] in MAP_FILES))
        if not allowed:
            issues.append(f"Revisar ruta fuera del alcance público: {name}")
            continue
        if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            issues.append(f"Ruta ausente, externa o enlazada: {name}")
            continue
        content = path.read_bytes()
        if b"\0" in content:
            issues.append(f"Binario inesperado en los fuentes: {name}")
            continue
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            issues.append(f"Archivo no UTF-8; revisar antes de publicar: {name}")
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for label, pattern in PATTERNS:
                if pattern.search(line):
                    issues.append(f"{label}: {name}:{number}")
        public.append(name)
    for required in ("README.md", "licenses/LICENSE", "licenses/THIRD_PARTY_NOTICES.md"):
        if required not in public:
            issues.append(f"Falta archivo de publicación: {required}")
    if "README.md" in public:
        try:
            read_version(root)
        except ValueError as exc:
            issues.append(str(exc))
    return public, excluded, issues


def read_version(root: Path) -> str:
    """La línea visible del README es la única fuente de versión del paquete."""
    text = (root / "README.md").read_text(encoding="utf-8")
    match = re.search(r"^\*\*Versión: ([0-9]+\.[0-9]+\.[0-9]+)\*\*\s*$", text, re.MULTILINE)
    if not match:
        raise ValueError("README debe incluir la línea **Versión: mayor.menor.parche**.")
    return match.group(1)


def history_exclusions(root: Path) -> list[str]:
    """Un borrado en HEAD no evita distribuir objetos de commits anteriores."""
    if not (root / ".git").exists():
        return []
    # Enumerar nombres históricos, incluso si varios archivos comparten un blob.
    data = subprocess.check_output(
        ["git", "-C", str(root), "-c", "core.quotepath=false", "log", "--all",
         "--format=", "--name-only", "--no-renames"], text=True)
    return sorted({name for name in data.splitlines() if name and blocked_path(name)})


def export_sources(root: Path, paths: list[str], version: str) -> Path:
    """Crea una carpeta y ZIP sin historial; no modifica Git ni publica en red."""
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("La versión debe tener formato mayor.menor.parche.")
    output = root / "dist"
    if output.is_symlink():
        raise ValueError("dist no puede ser un enlace simbólico.")
    output.mkdir(exist_ok=True)
    label = f"VSBOX-{version}"
    destination, archive = output / label, output / f"{label}.zip"
    manifest = output / f"{label}-manifest.json"
    if any(path.exists() for path in (destination, archive, manifest)):
        raise FileExistsError("Ya existe esta exportación en dist; no se sobrescribe.")
    with tempfile.TemporaryDirectory(prefix="vsbox-release-", dir=output) as name:
        stage = Path(name) / label
        stage.mkdir()
        records = []
        for relative in paths:
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / relative, target)
            records.append({"ruta": relative, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
        # Volver a auditar la copia materializada, sin depender de exclusiones Git.
        copied, excluded, issues = audit(stage)
        if issues or excluded or set(copied) != set(paths):
            raise ValueError("La copia de publicación no supera la auditoría.")
        staged_zip = Path(name) / archive.name
        with zipfile.ZipFile(staged_zip, "w", zipfile.ZIP_DEFLATED) as package:
            for relative in paths:
                package.write(stage / relative, f"{label}/{relative}")
        data = {"version": version, "archivos": records,
                "zip_sha256": hashlib.sha256(staged_zip.read_bytes()).hexdigest()}
        # Publicar resultados solo después de validar el árbol completo.
        stage.rename(destination)
        staged_zip.rename(archive)
        manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destination


def main() -> int:
    """--check bloquea historial excluido; --build genera una instantánea limpia."""
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--build", action="store_true")
    args = parser.parse_args()
    try:
        paths, excluded, issues = audit(ROOT)
        old = history_exclusions(ROOT)
        print(f"Fuentes candidatos: {len(paths)}; rutas locales excluidas: {len(excluded)}")
        for issue in issues:
            print(issue)
        if old:
            print(f"El historial contiene {len(old)} rutas excluidas: no subir este .git.")
        if issues:
            return 1
        if args.check:
            print("Contenido revisado; usa --build para una copia sin historial." if old or excluded
                  else "Fuentes revisados, sin exclusiones detectadas en el historial disponible.")
            return 1 if old or excluded else 0
        version = read_version(ROOT)
        destination = export_sources(ROOT, paths, version)
        print(f"Copia pública sin .git: {destination}")
        print(f"ZIP y manifiesto: {destination.parent}")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
