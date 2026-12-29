<p align="center"><img src="logo.svg" width="112" alt="Logo"></p>

# Afloat

Ein ruhiger, moderner Look für Linux Mint mit Cinnamon: schwebende Leiste, runde Ecken, hell oder dunkel, sechs Farben. Erweiterungen sind nicht nötig.

*A calm, modern look for Linux Mint (Cinnamon): floating panel, rounded corners, light and dark, six accent colours. Extensions are optional.*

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

Das Skript fragt alles der Reihe nach ab: Enter nimmt die Vorgabe, eine Nummer oder ein Name wählt etwas anderes. Beim nächsten Mal ist die Vorgabe das, was gerade eingerichtet ist.

Fehlende Pakete (Papirus-Icons, Inter, JetBrains Mono) installiert das Skript nach Passwortabfrage aus den normalen Mint-Quellen.

Mit Optionen entfallen die Fragen:

| Option | Auswahl |
|---|---|
| `--modus` | `dunkel`, `hell` |
| `--farbe` | `blau`, `violett`, `rosa`, `koralle`, `gruen`, `tuerkis` |
| `--apps` | `links` (Standard), `mitte`, `alles-mitte` (Menü ebenfalls mittig) |
| `--menue` | Symbol des Startmenüs: `kacheln`, `punkte`, `linien`, `ring`, `fenster`, `huegel` |
| `--bild` | `huegel`, `berge`, `verlauf`, `bogen`, `see`, `wald`, `polarlicht`, `duenen`, `wellen`, `papier`, `horizont`, `behalten` oder der Pfad zu einem eigenen Bild |
| `--libreoffice` | `ruhig` (aufgeräumt, Standard), `voll` |
| `--effekte` | `an`: Fenster-Animationen und runde Ecken unten, siehe unten. `aus` schaltet sie ab |
| `--fuer` | Name eines anderen Benutzers, für den das gelten soll |

![Hintergrundbilder](images/hintergruende.jpg)

Die Motive passen sich Modus und Farbe an und stehen auch in den Systemeinstellungen unter Hintergründe, im Ordner „Afloat“. Ein selbst gewähltes Hintergrundbild bleibt beim Farbwechsel erhalten.

```bash
./install.sh --modus hell --farbe gruen
```

## Programme

- **LibreOffice** bekommt eine ruhige Ansicht: Symbole in Grau mit einer Akzentfarbe, eine Registerleiste mit beschrifteten Gruppen, keine Seitenleiste, keine Eckmarken auf der Seite. Zum Einrichten muss es geschlossen sein. Die Gruppen erscheinen, wenn unter Ansicht > Benutzeroberfläche „Registerkarten" gewählt ist. Das Lineal lässt sich mit Strg+Umschalt+R ausblenden.
  - Leiste und Symbole entstehen aus den installierten von LibreOffice. Nach einem großen LibreOffice-Update `./install.sh` noch einmal ausführen.
  - Wer die Leiste selbst unter Extras > Anpassen verändert hat, behält seine eigene Fassung.
  - Als Flatpak installiertes LibreOffice behält seine eigene Registerleiste und seine Symbole.
- **Nemo** bekommt eigene Ordner- und Laufwerkssymbole und mehr Luft. Die Menüzeile erscheint mit der Alt-Taste.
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

Jeder Benutzer mit Afloat sieht im Login sein eigenes Hintergrundbild. Hell oder dunkel und die Farbe des Anmeldefelds gelten für alle gemeinsam.

## Für andere Benutzer

```bash
./install.sh --fuer anna --modus hell --farbe rosa --bild see
```

Zurück geht es mit `./uninstall.sh --fuer anna`.

## Animationen und runde Ecken unten

```bash
./install.sh --effekte an
```

Das lädt zwei Erweiterungen von [cinnamon-spices.linuxmint.com](https://cinnamon-spices.linuxmint.com/extensions), der offiziellen Seite von Mint, und stellt sie passend ein: **Burn My Windows** (Fenster gleiten beim Minimieren in die Leiste und schweben beim Öffnen ein) und **Rounded Corners** (runde Fensterecken auch unten). Schon installierte werden nur eingestellt. Ohne diese Option lädt Afloat keine Erweiterungen.

## Aktualisieren

```bash
./update.sh
```

Holt die neueste Fassung und richtet sie mit den bisherigen Einstellungen neu ein, ohne Fragen. War der Login-Bildschirm angepasst, wird er mit erneuert und fragt dafür nach dem Passwort.

Haben auch andere Benutzer des Rechners Afloat eingeschaltet, bekommen sie die neue Fassung gleich mit, jeder mit seinen eigenen Einstellungen. Dafür braucht es Administratorrechte; bei mehreren Konten wird deshalb auch dann nach dem Passwort gefragt, wenn außer dir niemand Afloat nutzt.

## Ausschalten

```bash
./uninstall.sh
```

Geht beim ersten Einschalten etwas schief, rollt das Skript alles selbst zurück.

Vorher Firefox, Thunderbird und LibreOffice schließen. Ist noch eines davon offen, bricht das Entfernen ab, ohne etwas zu ändern.

`./uninstall.sh` setzt alle geänderten Einstellungen auf den Stand vor dem ersten Einschalten zurück. Was du seitdem an denselben Einstellungen geändert hast (etwa an der Leiste oder am Hintergrundbild), geht dabei verloren. Installierte Pakete bleiben.

## Nach einem Mint-Upgrade

Einfach noch einmal `./install.sh` ausführen, mit denselben Optionen für Modus und Farbe. Das Theme wird jedes Mal aus dem installierten Mint-Y erzeugt und bringt Neues aus Mint automatisch mit.

## Gut zu wissen

- Getestet mit Mint 27 (Cinnamon 6.8.7) in einer Testumgebung unter X11. Wayland wurde nur kurz in einer verschachtelten Sitzung geprüft (Leiste, Menü, Dateimanager), nicht am echten Rechner.
- Flatpak-Apps übernehmen die Farben möglicherweise nicht.
- Vorhandene `~/.config/gtk-3.0/gtk.css` und `gtk-4.0/gtk.css` sowie eigene `userChrome.css` und `userContent.css` bleiben unangetastet.

## Lizenz

[GPL-3.0-or-later](LICENSE). Das Theme wird auf deinem Rechner aus Mint-Y erzeugt, die Icons stammen aus Papirus. Beide sind nicht Teil dieses Repos.

Die LibreOffice-Symbole werden bei der Einrichtung aus dem Satz Colibre von LibreOffice abgeleitet.
