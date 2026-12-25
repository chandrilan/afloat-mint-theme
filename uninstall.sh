#!/usr/bin/env bash
# Entfernt Afloat und stellt den Stand davor wieder her, auch den Login-Bildschirm, falls er angepasst wurde.
set -euo pipefail
cd "$(dirname "$0")"
if [ -e /etc/lightdm/slick-greeter.conf.vor-afloat ]; then python3 afloat.py login-aus; fi
exec python3 afloat.py aus
