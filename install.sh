#!/usr/bin/env bash
# Schaltet Afloat ein. Ohne Optionen wird alles der Reihe nach abgefragt, Enter nimmt die Vorgabe.
# Alle Optionen von afloat.py gehen auch hier und überspringen die Fragen, z. B. ./install.sh --modus hell
set -euo pipefail
if [ $# -eq 0 ] && [ -t 0 ]; then set -- --fragen; fi
exec python3 "$(cd "$(dirname "$0")" && pwd)/afloat.py" an "$@"
