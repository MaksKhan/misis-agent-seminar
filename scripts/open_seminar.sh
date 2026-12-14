#!/usr/bin/env bash
set -euo pipefail

cd -P -- "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ ! -x .venv/bin/jupyter ]]; then
    echo "Установи зависимости ноутбука по README." >&2
    exit 2
fi

exec .venv/bin/jupyter lab --no-browser --ServerApp.root_dir="$PWD" notebooks/seminar.ipynb
