#!/usr/bin/env bash
# Holt die neueste Fassung und wendet sie mit den bisherigen Einstellungen an,
# auch bei anderen Benutzern, die Afloat eingerichtet haben.
set -euo pipefail
# Die Klammern lassen bash alles vorab lesen, falls git diese Datei selbst ersetzt
{
    cd "$(dirname "$0")"
    git pull --ff-only
    python3 afloat.py an --wie-bisher
    if [ -e /etc/lightdm/slick-greeter.conf.vor-afloat ]; then python3 afloat.py login; fi
    python3 afloat.py andere
    exit
}
