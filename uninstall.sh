#!/usr/bin/env bash
# Entfernt Afloat und stellt den Stand davor wieder her, auch den Login-Bildschirm, falls er angepasst wurde.
# Für einen anderen Benutzer: ./uninstall.sh --fuer NAME (der Login bleibt dann, wie er ist)
set -euo pipefail
cd "$(dirname "$0")"
if [ $# -eq 0 ] && [ -e /etc/lightdm/slick-greeter.conf.vor-afloat ]; then python3 afloat.py login-aus; fi
exec python3 afloat.py aus "$@"
