#!/usr/bin/env bash
# Entrada anterior conservada; transmite las rutas como argumentos separados.
set -euo pipefail
exec python3 "$(dirname "${BASH_SOURCE[0]}")/linux/build.py" "$@"
