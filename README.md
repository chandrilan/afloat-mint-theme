<p align="center"><img src="logo.svg" width="112" alt="Logo"></p>

# Afloat

Ein ruhiger, moderner Look für Linux Mint mit Cinnamon: schwebende Leiste, runde Ecken, hell oder dunkel, sechs Farben. Erweiterungen sind nicht nötig.

*A calm, modern look for Linux Mint (Cinnamon): floating panel, rounded corners, light and dark, six accent colours. No extensions.*

![Dunkel, blau](images/dunkel-blau.png)
![Hell, blau](images/hell-blau.png)

## Einschalten

Ein anderes Theme am besten vorher entfernen und einen Timeshift-Snapshot anlegen.

```bash
git clone https://github.com/chandrilan/afloat-mint-theme.git
```

```bash
cd afloat-mint-theme
```

```bash
./install.sh
```

Fehlende Pakete (Papirus-Icons, Inter, JetBrains Mono) installiert das Skript nach Passwortabfrage aus den normalen Mint-Quellen.

| Option | Auswahl |
|---|---|
| `--modus` | `dunkel`, `hell` |
| `--farbe` | `blau`, `violett`, `rosa`, `koralle`, `gruen`, `tuerkis` |
| `--apps` | `mitte`, `links`, `alles-mitte` (Menü ebenfalls mittig) |
| `--menue` | Symbol des Startmenüs: `kacheln`, `punkte`, `linien`, `ring`, `fenster`, `huegel` |
| `--bild` | `huegel`, `berge`, `verlauf`, `bogen`, `behalten` oder der Pfad zu einem eigenen Bild |

Die Motive passen sich Modus und Farbe an. Ein selbst gewähltes Hintergrundbild bleibt beim Farbwechsel erhalten.

```bash
./install.sh --modus hell --farbe gruen
```

## Programme

- **LibreOffice** bekommt klare, einfarbige Symbole, die in hell und dunkel gut lesbar sind. Dafür muss es beim Einrichten geschlossen sein.
- **Terminal**: Velocitty und das GNOME-Terminal bekommen passende Farben für hell und dunkel.
- **Mint-Programme** übernehmen den Look von selbst.
- **Firefox und Thunderbird** bekommen eine Farbdatei in jedes Profil. Nach dem ersten Einschalten einmal neu starten. Kam ein Profil erst später dazu, `./install.sh` noch einmal ausführen.
- **Sperrbildschirm:** Schrift und Hintergrund passen automatisch.
- **Login-Bildschirm:** eigener Schritt, weil er Administratorrechte braucht:

```bash
python3 afloat.py login
```

```bash
python3 afloat.py login-aus
```

Jeder Benutzer sieht im Login sein eigenes Hintergrundbild. Dafür richtet einer den Login ein, danach führt jeder andere Benutzer einmal `./install.sh` aus. Hell oder dunkel und die Farbe des Anmeldefelds gelten für alle gemeinsam.

## Runde Ecken unten

Ein Theme kann nur die oberen Fensterecken zuverlässig runden. Für die unteren gibt es die Erweiterung **Rounded Corners** (Systemeinstellungen, Erweiterungen). Ist sie installiert, stimmt Afloat sie beim ersten Einschalten auf den Look ab. Wurde sie erst später installiert, `./install.sh` noch einmal ausführen.

## Ausschalten

```bash
./uninstall.sh
```

Geht beim ersten Einschalten etwas schief, rollt das Skript alles selbst zurück.

`./uninstall.sh` setzt alle geänderten Einstellungen auf den Stand vor dem ersten Einschalten zurück. Was du seitdem an denselben Einstellungen geändert hast (etwa an der Leiste oder am Hintergrundbild), geht dabei verloren. Installierte Pakete bleiben.

## Nach einem Mint-Upgrade

Einfach noch einmal `./install.sh` ausführen, mit denselben Optionen für Modus und Farbe. Das Theme wird jedes Mal aus dem installierten Mint-Y erzeugt und bringt Neues aus Mint automatisch mit.

## Gut zu wissen

- Getestet mit Mint 27 (Cinnamon 6.8.7) in einer X11-Testumgebung. Wayland ist noch nicht getestet.
- Flatpak-Apps übernehmen die Farben möglicherweise nicht.
- Vorhandene `~/.config/gtk-3.0/gtk.css` und `gtk-4.0/gtk.css` sowie eigene `userChrome.css` und `userContent.css` bleiben unangetastet.

## Lizenz

[GPL-3.0-or-later](LICENSE). Das Theme wird auf deinem Rechner aus Mint-Y erzeugt, die Icons stammen aus Papirus. Beide sind nicht Teil dieses Repos.
