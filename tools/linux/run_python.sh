#!/usr/bin/env bash
# Prepara Python local sin depender del Python o del PATH del usuario.
set -euo pipefail
project_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
folder="$project_root/environments/linux"
version="$(tr -d '\r\n' < "$project_root/environments/python-version")"
[[ "$version" =~ ^3\.[0-9]+\.[0-9]+$ ]] || { echo 'Versión de Python inválida.' >&2; exit 1; }
python="$folder/venv/bin/python"
base="$folder/python"

# Comprobar versión, aislamiento y rutas detecta entornos copiados o movidos.
probe='import pathlib,sys; expected=pathlib.Path(sys.argv[1]).resolve(); base=pathlib.Path(sys.base_prefix).resolve(); sys.exit(0 if sys.prefix != sys.base_prefix and base.is_relative_to(expected) and pathlib.Path(sys.prefix).resolve() == pathlib.Path(sys.argv[2]).resolve() and sys.version.split()[0] == sys.argv[3] else 1)'
if ! "$python" -I -B -c "$probe" "$base" "$folder/venv" "$version" 2>/dev/null; then
    [[ "$(uname -s)" == Linux ]] || { echo 'Este lanzador requiere Linux.' >&2; exit 1; }
    uv="$folder/uv/uv"
    if [[ ! -x "$uv" ]]; then
        # Versiones y huellas de las distribuciones oficiales para glibc.
        uv_version='0.9.18'
        case "$(uname -m)" in
            x86_64) target='x86_64-unknown-linux-gnu'; expected='c2def3db178ade63933fa15ffc96e882c196ce53e06173dcee05b36c5f6f68f5' ;;
            aarch64) target='aarch64-unknown-linux-gnu'; expected='f8e23ec786b18660ade6b033b6191b7e9c283c872eeb8c4531d56a873decf160' ;;
            *) echo 'El entorno Linux requiere x86_64 o aarch64 con glibc.' >&2; exit 1 ;;
        esac
        mkdir -p -- "$folder"
        temporary="$(mktemp -d "$folder/download-XXXXXXXX")"
        # Solo se elimina el temporal creado por mktemp, siempre dentro del entorno.
        trap 'rm -rf -- "$temporary"' EXIT
        echo 'Descargando uv local para preparar Python...'
        curl --fail --location --retry 3 --proto '=https' --tlsv1.2 \
            "https://github.com/astral-sh/uv/releases/download/$uv_version/uv-$target.tar.gz" \
            --output "$temporary/uv.tar.gz"
        printf '%s  %s\n' "$expected" "$temporary/uv.tar.gz" | sha256sum --check --status
        tar -xzf "$temporary/uv.tar.gz" -C "$temporary"
        mkdir -p -- "$folder/uv"
        cp -- "$temporary/uv-$target/uv" "$uv"
        chmod +x -- "$uv"
        rm -rf -- "$temporary"
        trap - EXIT
    fi
    export UV_PYTHON_INSTALL_DIR="$base"
    export UV_CACHE_DIR="$folder/cache"
    "$uv" --no-config python install --no-bin "$version"
    if [[ -e "$folder/venv" || -L "$folder/venv" ]]; then
        # Conservar el entorno inválido; el nuevo se crea en su ruta definitiva.
        mv -- "$folder/venv" "$folder/venv.invalid-$(date +%s)-$$"
    fi
    "$uv" --no-config venv --no-project --managed-python --python "$version" "$folder/venv"
    "$python" -I -B -c "$probe" "$base" "$folder/venv" "$version"
fi
if [[ $# -eq 0 ]]; then set -- --version; fi
exec "$python" -I -B "$@"
