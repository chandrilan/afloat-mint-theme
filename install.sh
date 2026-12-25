#!/usr/bin/env bash
# Schaltet Afloat ein. Alle Optionen von afloat.py gehen auch hier, z. B. ./install.sh --modus hell
set -euo pipefail
exec python3 "$(cd "$(dirname "$0")" && pwd)/afloat.py" an "$@"
