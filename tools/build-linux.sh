#!/usr/bin/env bash
# Entrada anterior conservada; transmite las rutas como argumentos separados.
set -euo pipefail
exec bash "$(dirname "${BASH_SOURCE[0]}")/linux/run_python.sh" "$(dirname "${BASH_SOURCE[0]}")/linux/build.py" "$@"
