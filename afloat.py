#!/usr/bin/env python3
"""Afloat für Linux Mint (Cinnamon).

  python3 afloat.py an                          dunkel, blau
  python3 afloat.py an --modus hell --farbe gruen
  python3 afloat.py an --apps links             Programme neben dem Menü
  python3 afloat.py an --bild berge             anderes Motiv oder eigenes Bild (Pfad)
  python3 afloat.py aus          alles zurück auf den Stand davor
  python3 afloat.py login        Login-Bildschirm anpassen (fragt nach dem Passwort)
  python3 afloat.py login-aus    Login-Bildschirm zurücksetzen

Das Theme wird aus dem installierten Mint-Y-Dark erzeugt. Nach einem
Mint-Upgrade einfach "an" noch einmal ausführen.
"""
import argparse, colorsys, configparser, grp, io, json, os, pwd, re, shutil, subprocess, sys, tempfile, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gi
gi.require_version('Gio', '2.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import GdkPixbuf, Gio, GLib
sys.dont_write_bytecode = True
from bilder import MOTIVE, hls, hx, misch, unhx, zeichnen
import bueroleiste, symbole

NAME = 'Afloat'
HERE = Path(__file__).resolve().parent
HOME = Path.home()
THEMES = HOME / '.themes'
GTK3 = HOME / '.config/gtk-3.0/gtk.css'
GTK4 = HOME / '.config/gtk-4.0/gtk.css'
MARKE = '/* von Afloat angelegt */'
ZEILE = '// Afloat'
HINWEISE = []
PREFS = {'firefox.css': {'toolkit.legacyUserProfileCustomizations.stylesheets': 'true',
                         'browser.tabs.inTitlebar': '1'},      # Tabs in der Titelzeile
         'thunderbird.css': {'toolkit.legacyUserProfileCustomizations.stylesheets': 'true'}}
DATA = HOME / '.local/share/afloat'
BACKUP = DATA / 'backup.json'
LOGINBILDER = Path('/usr/share/backgrounds/afloat')      # je Benutzer ein Ordner, für den Login lesbar
EIGENES = 'eigenes-'
PACKAGES = ['papirus-icon-theme', 'fonts-inter', 'fonts-jetbrains-mono']
ZEIGER = 'Bibata-Modern-Classic'      # gehört bei Mint zu mint-cursor-themes


# ---------- Farben ----------
# Name: (Grundton 0-360, Sättigung des Grundtons, Füllfarbe, Linie dunkel, Papirus-Ordner)
FARBEN = {
    'blau':     (221, .27, '#4d70d8', '#8fb0ff', 'blue'),
    'violett':  (252, .20, '#7d5fd3', '#b9a3ff', 'violet'),
    'rosa':     (325, .14, '#c04a86', '#f5a3cb', 'pink'),
    'koralle':  (16, .14, '#bd4f2e', '#ffab8f', 'deeporange'),
    'gruen':    (160, .20, '#2f7d57', '#8fdcae', 'teal'),
    'tuerkis':  (194, .24, '#1f7a8c', '#86d3e0', 'cyan'),
}


class Look:
    def __init__(self, modus, farbe, menue='kacheln'):
        self.menue = menue
        self.modus, self.farbe, self.hell = modus, farbe, modus == 'hell'
        self.h, self.s, self.voll, linie, self.ordner = FARBEN[farbe]
        self.linie = self.voll if self.hell else linie
        self.name = f'{NAME}-{modus.capitalize()}-{farbe.capitalize()}'
        r, g, b = unhx(self.voll)
        self.ah, self.al, self.as_ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        t = [.985, .95, .905, .87] if self.hell else [.124, .165, .225, .28]
        sat = self.s * (1.3 if self.hell else 1)
        self.css = {'@bg4': hx(hls(self.h, t[3], sat)), '@bg3': hx(hls(self.h, t[2], sat)),
                    '@bg2': hx(hls(self.h, t[1], sat)), '@bg': hx(hls(self.h, t[0], sat)),
                    '@fg': hx(hls(self.h, .18 if self.hell else .92, .2)), '@linie': self.linie, '@voll': self.voll, '@tief': hx(hls(self.ah * 360, self.al * .68, self.as_)),
                    '@glanz': hx(hls(self.ah * 360, self.al + .17, min(1, self.as_ + .15))),
                    '@inhalt': '#ffffff' if self.hell else hx(hls(self.h, t[0], sat)),
                    '@rand': 'rgba(0,0,0,0.10)' if self.hell else 'rgba(255,255,255,0.08)'}
        self.css['@schema'] = 'light' if self.hell else 'dark'
        # Private Fenster von Firefox haben immer weiße Schrift, helle Flächen kämen dort nicht in Frage
        self.css['@normal'] = ':not([privatebrowsingmode="temporary"], .private)' if self.hell else ''
        # Hervorhebung beim Zeigen und für das Angewählte: nur ein Hauch in Richtung Schriftfarbe
        for k, anteil in (('@leise', .055), ('@ruhig', .1)):
            self.css[k] = hx(misch(unhx(self.css['@bg']), unhx(self.css['@fg']), anteil))

    def fill(self, text):
        for k, v in self.css.items():      # @bg4, @bg3, @bg2 stehen vor @bg
            text = text.replace(k, v)
        return text

    def convert(self, r, g, b):
        """Graue Töne bekommen den Grundton, Mints Akzentblau wird unser Akzent."""
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if s >= .2 and 192 <= h * 360 <= 216 and max(r, g, b) - min(r, g, b) > 25:
            step = l - .496
            return hls(self.ah * 360, self.al + step * (.7 if step > 0 else .9), self.as_ * min(1, s / .76))
        if s < .16 and not self.hell and .02 < l < .46:
            return hls(self.h, l * .92, self.s - .12 * l)
        if s < .16 and self.hell and .5 < l < .995:
            return hls(self.h, l + (1 - l) * .3, self.s * 1.1)
        return r, g, b


def recolor_text(text, convert):
    def hexa(m):
        v = m[1]
        if len(v) == 3:
            v = ''.join(c * 2 for c in v)
        return '#%02x%02x%02x' % convert(*(int(v[i:i + 2], 16) for i in (0, 2, 4)))

    def rgb(m):
        return '%s%d, %d, %d' % ((m[1],) + convert(int(m[2]), int(m[3]), int(m[4])))
    text = re.sub(r'#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-zA-Z_-])', hexa, text)
    return re.sub(r'(rgba?\(\s*)(\d+)\s*,\s*(\d+)\s*,\s*(\d+)', rgb, text)


def recolor_png(path, convert):
    from PIL import Image
    im = Image.open(path).convert('RGBA')
    cache = {}
    px = []
    data = im.tobytes()
    for i in range(0, len(data), 4):
        c = tuple(data[i:i + 3])
        if c not in cache:
            cache[c] = convert(*c)
        px += [*cache[c], data[i + 3]]
    Image.frombytes('RGBA', im.size, bytes(px)).save(path)


def write_assets(folder, look):
    c = look.css
    rand = 'stroke="#000" stroke-opacity=".12"' if look.hell else 'stroke="#fff" stroke-opacity=".1"'
    folder.mkdir()
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="{}" height="{}">{}</svg>'
    # Leiste: 62 hoch, davon je 8 oben und unten durchsichtig
    (folder / 'leiste.svg').write_text(svg.format(
        64, 62, f'<rect x=".5" y="8.500" width="63" height="45" rx="15.500" fill="{c["@bg"]}" {rand}/>'))
    # Kacheln dehnen sich mit dem Knopf, der Strich liegt als eigenes Bild darüber und sitzt so immer genau in der Mitte
    # Deckend gemischt: Cinnamon lässt die gedehnten Bildteile leicht überlappen, durchsichtig gäbe das helle Streifen
    getoent = lambda anteil: hx(misch(unhx(c['@bg']), unhx(look.linie), anteil))
    kacheln = (('hover', c['@leise']), ('aktiv', c['@ruhig']), ('ruf', getoent(.4)), ('fortschritt', getoent(.32)))
    for name, farbe in kacheln:
        hoch = 36 if name == 'fortschritt' else 40      # der Fortschritt liegt obenauf und lässt den Strich frei
        (folder / f'{name}.svg').write_text(svg.format(
            40, 62, f'<rect y="11" width="40" height="{hoch}" rx="14" fill="{farbe}"/>'))
    for name, w in (('offen', 10), ('vorn', 22)):
        (folder / f'strich-{name}.svg').write_text(svg.format(
            30, 62, f'<rect x="{15 - w / 2:g}" y="48" width="{w}" height="3" rx="1.500" fill="{look.linie}"/>'))


    # Dasselbe hochkant für Leisten links und rechts
    (folder / 'leiste-seite.svg').write_text(svg.format(
        62, 64, f'<rect x="8.500" y=".5" width="45" height="63" rx="15.500" fill="{c["@bg"]}" {rand}/>'))
    for name, farbe in kacheln:
        x, breit = (16, 30) if name == 'fortschritt' else (10, 42)      # wieder: den Strich freilassen
        (folder / f'{name}-seite.svg').write_text(svg.format(
            62, 40, f'<rect x="{x}" width="{breit}" height="40" rx="14" fill="{farbe}"/>'))
    for seite, x in (('links', 11), ('rechts', 48)):      # der Strich liegt am Bildschirmrand
        for name, h in (('offen', 10), ('vorn', 22)):
            (folder / f'strich-{name}-{seite}.svg').write_text(svg.format(
                62, 30, f'<rect x="{x}" y="{15 - h / 2:g}" width="3" height="{h}" rx="1.500" fill="{look.linie}"/>'))


def remove_own(folder, keep=None):
    """Löscht nur Ordner, die dieses Skript angelegt hat."""
    for f in folder.glob(NAME + '*'):
        if f != keep and (f / '.afloat').exists():
            shutil.rmtree(f)


def build_theme(look):
    names = ['Mint-Y-Aqua', 'Mint-Y-Blue'] if look.hell else ['Mint-Y-Dark-Aqua', 'Mint-Y-Dark-Blue']
    src = next((Path('/usr/share/themes', n) for n in names
                if Path('/usr/share/themes', n, 'cinnamon/cinnamon.css').exists()), None)
    if not src:
        sys.exit('Mint-Y wurde nicht gefunden (Paket mint-themes). Nichts geändert.')
    ziel = THEMES / look.name
    if ziel.exists() and not (ziel / '.afloat').exists():
        sys.exit(f'{ziel} stammt nicht von diesem Skript. Nichts geändert.')
    tmp = THEMES / (look.name + '.neu')
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(src, tmp)
    (tmp / '.afloat').write_text(src.name)
    skipped = 0
    for f in tmp.rglob('*'):
        if not f.is_file():
            continue
        if f.suffix in ('.css', '.svg', '.rc') or f.name == 'gtkrc':
            f.write_text(recolor_text(f.read_text(errors='surrogateescape'), look.convert), errors='surrogateescape')
        elif f.suffix == '.png' and f.name != 'thumbnail.png':
            try:
                recolor_png(f, look.convert)
            except Exception:
                skipped += 1
    css = look.fill((HERE / 'cinnamon.css').read_text())
    with open(tmp / 'cinnamon/cinnamon.css', 'a') as out:
        out.write(css)
    write_assets(tmp / 'cinnamon/afloat', look)
    for f in ('gtk.css', 'gtk-dark.css'):
        if (tmp / 'gtk-3.0' / f).exists():
            with open(tmp / 'gtk-3.0' / f, 'a') as out:
                out.write(look.fill((HERE / 'fenster.css').read_text()))
    for f in [*tmp.glob('gtk-*/gtk*.css'), *tmp.glob('libad*/*.css')]:
        text = re.sub(r'(radius:\s*)[3-6]px', r'\g<1>8px', f.read_text())
        # gedrückte Knöpfe im Akzentton statt in Grau
        grau = '0, 0, 0,' if look.hell else '255, 255, 255,'
        text = re.sub(r'(background-color: rgba\()' + grau, r'\g<1>%d, %d, %d,' % unhx(look.linie), text)
        f.write_text(text)
    idx = tmp / 'index.theme'
    if idx.exists():
        idx.write_text(idx.read_text().replace(src.name, look.name))
    shutil.rmtree(ziel, ignore_errors=True)
    tmp.rename(ziel)
    if skipped:
        print(f'Hinweis: {skipped} kleine Grafiken behalten Mints Originalfarbe.')


# Zeichen auf den Ordnern, gezeichnet um den Punkt 0,0
ZEICHEN = {
    '': '',
    'text': '<path d="M-8-6H8M-8 0H8M-8 6H2"/>',
    'runter': '<path d="M0-9V5M-6-1L0 5 6-1M-8 9H8"/>',
    'note': '<path d="M-4 6V-7L7-9V4"/><circle cx="-6.500" cy="6" r="2.500"/><circle cx="4.500" cy="4" r="2.500"/>',
    'bild': '<rect x="-10" y="-8" width="20" height="16" rx="3"/><path d="M-9 5L-3-1 2 4 5 1 9 5"/><circle cx="4" cy="-3.500" r="1"/>',
    'film': '<path d="M-5-8L8 0-5 8Z"/>',
    'schirm': '<rect x="-10" y="-9" width="20" height="13" rx="2.500"/><path d="M-4 9H4M0 4V9"/>',
    'haus': '<path d="M-9 0L0-8 9 0M-6-2V8H6V-2"/>',
    'leute': '<circle cx="0" cy="-4" r="4"/><path d="M-8 9C-8 1 8 1 8 9"/>',
    'vorlage': '<path d="M-6-9H2L7-4V9H-6ZM2-9V-4H7"/>',
    'code': '<path d="M-5-6L-11 0-5 6M5-6L11 0 5 6"/>',
    'netz': '<circle r="9"/><path d="M-9 0H9M0-9C-5-4-5 4 0 9M0-9C5-4 5 4 0 9"/>',
    'uhr': '<circle r="9"/><path d="M0-5V0L4 3"/>',
    'platte': '<circle r="11"/><circle r="3"/><path d="M4 4L9 9"/>',
    'auswurf': '<path d="M-9 2L0-8 9 2ZM-9 9H9"/>',
    'scheibe': '<circle r="11"/><circle r="3.500"/>',
    'stern': '<path d="M0-9L2.700-3 9-2.400 4.300 1.900 5.700 8.300 0 5-5.700 8.300-4.300 1.900-9-2.400-2.700-3Z"/>',
}
ORDNER = {'folder': '', 'folder-open': '', 'folder-drag-accept': '', 'user-home': 'haus', 'user-desktop': 'schirm',
          'folder-recent': 'uhr', 'folder-favorites': 'stern', 'folder-home': 'haus', 'folder-desktop': 'schirm',
          **{f'folder-{n}{o}': z for o in ('', '-open') for n, z in (
              ('documents', 'text'), ('download', 'runter'), ('downloads', 'runter'), ('music', 'note'), ('pictures', 'bild'),
              ('photo', 'bild'), ('video', 'film'), ('videos', 'film'), ('publicshare', 'leute'), ('public', 'leute'),
              ('templates', 'vorlage'), ('remote', 'netz'), ('network', 'netz'), ('code', 'code'), ('development', 'code'),
              ('projects', 'code'), ('script', 'code'))}}

LAUFWERKE = {**{f'drive-harddisk{n}': 'platte' for n in ('', '-system', '-root', '-usb', '-ieee1394')}, 'drive-multidisk': 'platte',
             'drive-removable-media': 'auswurf', 'drive-removable-media-usb': 'auswurf', 'media-removable': 'auswurf',
             'drive-optical': 'scheibe', 'media-optical': 'scheibe', 'media-cdrom': 'scheibe'}


def ordner_symbole(look, ziel):
    """Eigene Ordner und Laufwerke im Stil des Dateien-Symbols, ab 28 Pixeln mit Zeichen darauf."""
    for art, vorlage, namen in (('places', 'ordner.svg', ORDNER), ('devices', 'laufwerk.svg', LAUFWERKE)):
        form = look.fill((HERE / vorlage).read_text())
        for groesse in ('gross', 'klein'):
            (ziel / groesse / art).mkdir(parents=True)
            for name, z in namen.items():
                (ziel / groesse / art / f'{name}.svg').write_text(form.replace('ZEICHEN', ZEICHEN[z] if groesse == 'gross' else ''))


def build_icons(look):
    """Kleines Icon-Set: Papirus, nur mit Ordnern in der gewählten Farbe."""
    base = 'Papirus-Light' if look.hell else 'Papirus-Dark'
    ziel = HOME / '.icons' / look.name
    if ziel.exists() and not (ziel / '.afloat').exists():
        return base
    shutil.rmtree(ziel, ignore_errors=True)
    dirs = []
    for size in (16, 22, 24, 32, 48, 64):
        src = Path(f'/usr/share/icons/Papirus/{size}x{size}/places')
        found = [f for k in ('folder', 'user') for f in src.glob(f'{k}-{look.ordner}*.svg')]
        if not found:
            continue
        out = ziel / f'{size}x{size}/places'
        out.mkdir(parents=True)
        for f in found:
            name = f.name.replace(f'-{look.ordner}', '', 1)
            if name[:-4] not in ORDNER:
                (out / name).symlink_to(f)
        dirs.append(size)
    if not dirs:
        return base
    (ziel / 'scalable/apps').mkdir(parents=True)
    ordner_symbole(look, ziel)
    shutil.copyfile(HERE / f'menue/{look.menue}.svg', ziel / f'scalable/apps/afloat-{look.menue}-symbolic.svg')
    datei = look.fill((HERE / 'dateien.svg').read_text())
    for name in ('system-file-manager', 'nemo', 'file-manager'):
        (ziel / f'scalable/apps/{name}.svg').write_text(datei)
    (ziel / '.afloat').write_text(base)
    text = f'[Icon Theme]\nName={look.name}\nInherits={base},Papirus,mint-y,hicolor\n'
    text += 'Directories=' + ','.join(f'{s}x{s}/places' for s in dirs) + ',scalable/apps,gross/places,klein/places,gross/devices,klein/devices\n'
    text += '\n[scalable/apps]\nContext=Applications\nSize=16\nMinSize=8\nMaxSize=512\nType=Scalable\n'
    for art in ('places', 'devices'):
        text += f'\n[gross/{art}]\nContext={art.capitalize()}\nSize=64\nMinSize=28\nMaxSize=512\nType=Scalable\n'
        text += f'\n[klein/{art}]\nContext={art.capitalize()}\nSize=16\nMinSize=8\nMaxSize=27\nType=Scalable\n'
    for s in dirs:
        text += f'\n[{s}x{s}/places]\nContext=Places\nSize={s}\n'
        text += 'Type=Scalable\nMinSize=64\nMaxSize=512\n' if s == 64 else 'Type=Fixed\n'
    (ziel / 'index.theme').write_text(text)
    return look.name


def write_gtk3(look):
    """Luft um den Text im Terminal und lesbare Namen auf dem Schreibtisch. Beides geht nur über die persönliche Datei."""
    if GTK3.exists() and MARKE not in GTK3.read_text():
        HINWEISE.append(f'{GTK3} gibt es schon und bleibt unverändert, die Namen auf dem Schreibtisch damit auch.')
        return
    GTK3.parent.mkdir(parents=True, exist_ok=True)
    # Nemo bringt eigene Regeln mit, die jedes Theme überstimmen. Hinter ruhende Namen zeichnet es keine Fläche,
    # deshalb weiße Schrift mit dichtem dunklem Rand: lesbar auf jedem Bild, auch wenn es später gewechselt wird.
    item = '.nemo-desktop.nemo-canvas-item'
    GTK3.write_text(MARKE + '\n'
                    'vte-terminal, terminal-window vte-terminal { padding: 12px 14px; }\n'
                    f'{item} {{ color: #ffffff; border-radius: 8px; text-shadow: 0 0 2px #000, 0 0 2px #000, 0 0 3px #000, 0 0 3px #000, '
                    '0 1px 4px rgba(0,0,0,0.9), 0 0 8px rgba(0,0,0,0.6); }\n'
                    f'{item}:hover {{ background-color: rgba(16,20,26,0.6); }}\n'
                    f'{item}:selected, {item}:selected:hover {{ background-color: {look.css["@voll"]}; text-shadow: none; }}\n')


# Die normalen Farben liegen in der Mitte: als Schrift lesbar und als Fläche unter Schrift, wie bei Menüleisten in mc
# oder Einrichtungsdialogen. Beides zugleich geht nur bis zu einem Kontrast von rund 3. Blau ist dunkler, weil mc darauf auch farbige Namen schreibt.
TERMINAL = {
    'dunkel': ['#1c2232', '#ea4253', '#3a9650', '#b27817', '#36589b', '#9b5ded', '#2b8fa1', '#e6eaf4',
               '#55617c', '#ffa3ac', '#b2e8bf', '#ffdda6', '#adc5ff', '#dabffc', '#a7e5ef', '#f2f5fb'],
    # Im hellen Modus ist "Weiß" ein mittleres Grau: als Schrift noch sichtbar, als Fläche hell genug für schwarze Schrift.
    # Rot, Blau und Magenta sind dunkel, weil darauf meist weiße Schrift steht, die anderen heller für schwarze.
    'hell': ['#10131b', '#842823', '#2e7a4d', '#8f6500', '#1f3573', '#5a3588', '#1a6f7e', '#8a90a0',
             '#6b7384', '#c9483f', '#2f8552', '#8f660c', '#4d70d8', '#8d5ccb', '#207d8d', '#878e9e'],
}
VELOCITTY = HOME / '.local/share/velocitty/palettes' / f'{NAME}.palette'


def write_velocitty(look):
    """Eine Palette mit heller und dunkler Fassung."""
    text = f'[Palette]\nName={NAME}\n'
    for titel, modus in (('Light', 'hell'), ('Dark', 'dunkel')):
        css, pal = Look(modus, look.farbe).css, TERMINAL[modus]
        werte = {'Foreground': css['@fg'], 'Background': css['@bg'], 'Titlebar': css['@bg2'],
                 **{f'Color{n}': c for n, c in enumerate(pal, 1)},
                 'Admin': pal[1], 'Remote': pal[4], 'Blue': pal[4], 'Turquoise': pal[6], 'Teal': pal[14],
                 'Green': pal[2], 'Red': pal[1], 'Purple': pal[5], 'Pink': '#f5a3cb', 'Orange': '#f2a97e',
                 'Yellow': '#f0cb8d'}
        text += f'\n[{titel}]\n' + ''.join(f'{k}={v}\n' for k, v in werte.items())
    VELOCITTY.parent.mkdir(parents=True, exist_ok=True)
    VELOCITTY.write_text(text)


def gtk4_version():
    r = subprocess.run(['dpkg-query', '-W', '-f=${Version}', 'libgtk-4-1'], capture_output=True, text=True)
    m = re.match(r'(?:\d+:)?(\d+)\.(\d+)', r.stdout)
    return (int(m[1]), int(m[2])) if m else (0, 0)


def write_gtk4(look):
    """Neuere Apps (libadwaita) übernehmen vom Theme nur den Akzent, die Flächen kommen von hier."""
    if GTK4.exists() and MARKE not in GTK4.read_text():
        print(f'Hinweis: {GTK4} gibt es schon und bleibt unverändert. Neuere Apps behalten ihre Grautöne.')
        return
    c = look.css
    flaechen = {'window': c['@bg2'], 'view': '#ffffff' if look.hell else c['@bg'], 'headerbar': c['@bg2'],
                'sidebar': c['@bg2'], 'secondary-sidebar': c['@bg'], 'dialog': c['@bg2'], 'popover': c['@bg']}
    text = ''.join(f'@define-color {k.replace("-", "_")}_bg_color {v};\n' for k, v in flaechen.items())
    text += ':root {\n' + ''.join(f'  --{k}-bg-color: {v};\n' for k, v in flaechen.items()) + '}\n'
    # Schaltet eine App selbst auf hell oder dunkel, behält sie ihre eigenen Flächen, sonst passt die Schrift nicht.
    # Die Bedingung kennt GTK erst ab 4.20, ältere würden den ganzen Block verwerfen.
    if gtk4_version() >= (4, 20):
        text = f'@media (prefers-color-scheme: {"light" if look.hell else "dark"}) {{\n{text}}}\n'
    GTK4.parent.mkdir(parents=True, exist_ok=True)
    GTK4.write_text(MARKE + '\n' + text)


def mozilla_profile():
    """Alle Profile von Firefox und Thunderbird, auch aus Flatpaks."""
    fx, tb = 'firefox.css', 'thunderbird.css'
    for wurzel, vorlage in ((HOME / '.mozilla/firefox', fx), (HOME / '.config/mozilla/firefox', fx),
                            (HOME / '.var/app/org.mozilla.firefox/.mozilla/firefox', fx),
                            (HOME / '.var/app/org.mozilla.firefox/config/mozilla/firefox', fx),
                            (HOME / '.thunderbird', tb), (HOME / '.config/thunderbird', tb),
                            (HOME / '.var/app/org.mozilla.Thunderbird/.thunderbird', tb),
                            (HOME / '.var/app/org.mozilla.Thunderbird/config/thunderbird', tb)):
        if not (wurzel / 'profiles.ini').exists():
            continue
        ini = configparser.RawConfigParser()
        ini.read(wurzel / 'profiles.ini')
        for s in ini.sections():
            if s.startswith('Profile') and ini.has_option(s, 'Path'):
                ort = wurzel / ini.get(s, 'Path')      # absolute Pfade bleiben absolut
                if ort.is_dir():
                    yield ort, vorlage


def write_mozilla(look):
    for ort, vorlage in mozilla_profile():
        css = look.fill((HERE / vorlage).read_text())
        (ort / 'chrome').mkdir(exist_ok=True)
        for name in ('userChrome.css', 'userContent.css'):
            f = ort / 'chrome' / name
            if f.exists() and MARKE not in f.read_text():
                print(f'Hinweis: {f} gibt es schon und bleibt unverändert.')
                continue
            f.write_text(css)
        js = ort / 'user.js'
        alt = js.read_text() if js.exists() else ''
        prefs_vorher(ort, vorlage, alt)
        rest = ''.join(z for z in alt.splitlines(True) if ZEILE not in z)
        rest += '' if not rest or rest.endswith('\n') else '\n'
        js.write_text(rest + ''.join(f'user_pref("{k}", {v}); {ZEILE}\n' for k, v in PREFS[vorlage].items()))


def pref_zeile(text, key):
    return next((z for z in text.splitlines(True) if z.startswith(f'user_pref("{key}",')), None)


def prefs_vorher(ort, vorlage, userjs):
    """Merkt sich beim ersten Mal, was in prefs.js stand, denn user.js schreibt sich dort fest."""
    merker = DATA / 'mozilla.json'
    alle = json.loads(merker.read_text()) if merker.exists() else {}
    if str(ort) not in alle:
        f = ort / 'prefs.js'
        text = f.read_text() if f.exists() else ''
        alle[str(ort)] = {k: None if any(k in z and ZEILE in z for z in userjs.splitlines()) else pref_zeile(text, k)
                          for k in PREFS[vorlage]}
        merker.write_text(json.dumps(alle))
    return alle[str(ort)]


def prefs_zurueck(ort):
    merker = DATA / 'mozilla.json'
    alt = json.loads(merker.read_text()).get(str(ort)) if merker.exists() else None
    f = ort / 'prefs.js'
    if not alt or not f.exists():
        return
    if os.path.lexists(ort / 'lock') and laeuft('firefox', 'firefox-bin', 'thunderbird', 'thunderbird-bin'):
        print(f'Hinweis: {ort.name} ist gerade geöffnet, dort bleibt die Tab-Anordnung bestehen.')
        return
    text = f.read_text()
    for k, zeile in alt.items():
        jetzt = pref_zeile(text, k)
        if jetzt:
            text = text.replace(jetzt, zeile or '')
    f.write_text(text)


def laeuft(*namen):
    return any(subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', n], capture_output=True).returncode == 0
               for n in namen)


# ---------- LibreOffice
LO_ORTE = [HOME / '.config/libreoffice/4/user',
           HOME / '.var/app/org.libreoffice.LibreOffice/config/libreoffice/4/user']
LO_LEER = ('<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" '
           'xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">\n</oor:items>\n')


LO_WUNSCH = EFFEKTE = None
LO_SYMBOLE = DATA / 'libreoffice' / 'images_afloat_svg.zip'      # gleicher Name für hell und dunkel, nur der Inhalt wechselt
LO_STIL = ('/org.openoffice.Office.Common/Misc', 'SymbolStyle')
LO_PFAD = ("/org.openoffice.Office.Paths/Paths/org.openoffice.Office.Paths:NamedPath['Iconset']", 'UserPaths')


def lo_symbole(look, ort):
    """Eigener Symbolsatz. Ohne Vorlage "auto", das folgt hell und dunkel von selbst."""
    werte = {('/org.openoffice.Office.Common/Appearance', 'ApplicationAppearance'): '0', LO_STIL: 'auto'}
    if ort == LO_ORTE[0] and LO_SYMBOLE.exists():
        werte[LO_STIL] = 'afloat_svg'
        werte[LO_PFAD] = f'<it>{LO_SYMBOLE.parent.as_uri()}</it>'
    return werte


def lo_symbole_zeichnen(look):
    if not symbole.quelle(look).exists() or not LO_ORTE[0].exists():
        return
    print('LibreOffice-Symbole werden eingefärbt ...')
    symbole.erzeugen(look, LO_SYMBOLE)
    for cache in LO_ORTE[0].parent.glob('cache/afloat*'):      # sonst zeigt LibreOffice die alten Farben
        shutil.rmtree(cache)


LO_LEISTEN = ('swriter', 'scalc', 'simpress', 'sdraw')


def lo_ruhig():
    """Aufgeräumte Ansicht: größere Symbole, keine Eckmarken auf der Seite. Die Seitenleiste folgt in lo_leiste."""
    return {('/org.openoffice.Office.Common/Misc', 'NotebookbarIconSize'): '2',
            ('/org.openoffice.Office.Writer/Content/Display', 'TextBoundaries'): 'false',
            ('/org.openoffice.Office.Writer/Content/Display', 'ShowBoundaries'): 'false'}


def lo_item(pfad, name, wert):
    return f'<item oor:path="{pfad}"><prop oor:name="{name}" oor:op="fuse"><value>{wert}</value></prop></item>\n'


# Ob die Seitenleiste offen ist, steht in den Daten ihres Fensters: V = sichtbar, H = versteckt
LO_DATEN = 'V2,H,0,AL:(5,16,0/0/49/450,49;450)'


def lo_leiste(app, daten=True):
    innen = '<prop oor:name="Visible" oor:op="fuse"><value>false</value></prop>'
    if daten:
        innen += ('<node oor:name="UserData"><prop oor:name="Data" oor:op="fuse" oor:type="xs:string">'
                  f'<value>{LO_DATEN}</value></prop></node>')
    return (f'<item oor:path="/org.openoffice.Office.Views/Windows"><node oor:name="{app}/10336" oor:op="fuse">'
            f'{innen}</node></item>\n')


def lo_leiste_zu(text, apps):
    """Seitenleiste ganz ausblenden. Hat LibreOffice schon Daten dazu, wird nur das Kennzeichen umgestellt."""
    neu = ''
    for app in apps:
        zeilen = text.splitlines(True)
        da = [n for n, z in enumerate(zeilen) if f"['{app}/10336']/UserData" in z and '"Data"' in z]
        for n in da:
            zeilen[n] = zeilen[n].replace('<value>V2,V,', '<value>V2,H,')
        text = ''.join(zeilen)
        neu += lo_leiste(app, not da)
    return text.replace('</oor:items>', neu + '</oor:items>')


def lo_leiste_weg(text):
    """Seitenleiste wieder einblenden, egal ob LibreOffice den Eintrag inzwischen umgeschrieben hat."""
    for app in LO_LEISTEN:
        text = text.replace(lo_leiste(app), '').replace(lo_leiste(app, False), '')
    zeilen = text.splitlines(True)
    return ''.join(re.sub(r'<prop oor:name="Visible"[^>]*><value>false</value></prop>', '', z)
                   .replace('<value>V2,H,', '<value>V2,V,') if '/10336' in z else z for z in zeilen)


def lo_suche(text, pfad, name):
    m = re.search(r'<item oor:path="%s"><prop oor:name="%s"[^>]*>.*?</prop></item>\n?' % (re.escape(pfad), name), text, re.S)
    return m[0] if m else None


def lo_schreiben(ort, aenderungen):
    f = ort / 'registrymodifications.xcu'
    text = f.read_text() if f.exists() else LO_LEER
    for (pfad, name), item in aenderungen.items():
        jetzt = lo_suche(text, pfad, name)
        if jetzt:
            text = text.replace(jetzt, item or '')
        elif item:
            text = text.replace('</oor:items>', item + '</oor:items>')
    f.write_text(text)


def write_libreoffice(look):
    orte = [o for o in LO_ORTE if o.exists()]
    if not orte:
        if shutil.which('libreoffice'):
            HINWEISE.append('LibreOffice wurde noch nie gestartet und deshalb ausgelassen. Einmal öffnen, schließen und noch einmal ausführen.')
        return
    wahlweise('LibreOffice-Symbole', lo_symbole_zeichnen, look)
    if laeuft('soffice.bin'):
        HINWEISE.append('LibreOffice ist geöffnet und wurde deshalb ausgelassen. Bitte schließen und noch einmal ausführen.')
        return
    merker = DATA / 'libreoffice.json'
    alle = json.loads(merker.read_text()) if merker.exists() else {}
    for ort in orte:
        f = ort / 'registrymodifications.xcu'
        text = f.read_text() if f.exists() else ''
        alt = alle.setdefault(str(ort), {'neu': not f.exists(), 'werte': []})
        bekannt = {(p, n): z for p, n, z in alt['werte']}
        erst = 'ansicht' not in alt      # die Ansicht nur beim ersten Mal oder auf Wunsch
        ansicht = LO_WUNSCH or ('ruhig' if erst else None)
        immer = lo_symbole(look, ort)
        werte = dict(immer)
        if ansicht == 'ruhig':
            werte.update(lo_ruhig())
        # Die erste Fassung stellte 32 Pixel große Symbole ein, der Satz ist auf 24 gezeichnet
        groesse = ('/org.openoffice.Office.Common/Misc', 'NotebookbarIconSize')
        if alt.get('ansicht') == 'ruhig' and not alt.get('groesse') and '<value>3</value>' in (lo_suche(text, *groesse) or ''):
            werte[groesse] = '2'
        alt['groesse'] = 24
        for k in werte:
            if k not in bekannt:
                alt['werte'].append([*k, lo_suche(text, *k)])
        if ansicht:
            alt['ansicht'] = ansicht
        merker.write_text(json.dumps(alle))
        neu = {k: lo_item(*k, v) for k, v in werte.items()}
        if ansicht == 'voll':
            neu.update({(p, n): z for p, n, z in alt['werte'] if (p, n) not in immer})
        lo_schreiben(ort, neu)
        if ansicht:
            text = lo_leiste_weg(f.read_text()) if ansicht == 'voll' or 'leiste' in alt else f.read_text()
            if ansicht == 'ruhig':
                apps = [x for x in LO_LEISTEN if not re.search(x + r"/10336.*?Visible\"[^>]*><value>false", text)]
                alt['leiste'] = apps
                merker.write_text(json.dumps(alle))
                text = lo_leiste_zu(text, apps)
            f.write_text(text)
        # Die beschriftete Registerleiste gehört zur ruhigen Ansicht und wird jedes Mal frisch erzeugt
        if alt['ansicht'] == 'ruhig' and ort == LO_ORTE[0]:
            wahlweise('LibreOffice-Leiste', bueroleiste.anlegen, ort, os.environ.get('LANG', '').startswith('de'))
        else:
            bueroleiste.entfernen(ort)


def remove_libreoffice():
    merker = DATA / 'libreoffice.json'
    if not merker.exists():
        return
    if laeuft('soffice.bin'):
        print('Hinweis: LibreOffice ist geöffnet, dort bleiben die Einstellungen von Afloat bestehen.')
        return
    for ort, alt in json.loads(merker.read_text()).items():
        ort = Path(ort)
        if ort.exists():
            lo_schreiben(ort, {(p, n): z for p, n, z in alt['werte']})
            f = ort / 'registrymodifications.xcu'
            bueroleiste.entfernen(ort)
            if alt.get('ansicht') == 'ruhig':
                f.write_text(lo_leiste_weg(f.read_text()))
            if alt['neu'] and f.read_text() == LO_LEER:
                f.unlink()


def remove_mozilla():
    for ort, _ in mozilla_profile():
        for name in ('userChrome.css', 'userContent.css'):
            f = ort / 'chrome' / name
            if f.exists() and MARKE in f.read_text():
                f.unlink()
        js = ort / 'user.js'
        if js.exists() and ZEILE in js.read_text():
            rest = ''.join(z for z in js.read_text().splitlines(True) if ZEILE not in z)
            js.write_text(rest) if rest else js.unlink()
        prefs_zurueck(ort)


# ---------- Einstellungen ----------
def settings(schema, path=None):
    s = Gio.SettingsSchemaSource.get_default().lookup(schema, True)
    if not s:
        return None
    return Gio.Settings.new_full(s, None, path)


def sichern(backup):
    neu = BACKUP.with_suffix('.neu')
    neu.write_text(json.dumps(backup, indent=1))
    neu.replace(BACKUP)


def put(backup, schema, key, value, path=None, einmal=False):
    """Setzt einen Wert und merkt sich den alten. Unbekannte Schlüssel werden übersprungen."""
    s = settings(schema, path)
    if not s or not s.props.settings_schema.has_key(key):
        return
    ident = f'{schema}|{path or ""}|{key}'
    if einmal and ident in backup:
        return
    if ident not in backup:
        old = s.get_user_value(key)
        backup[ident] = old.print_(True) if old else None
        sichern(backup)
    kind = s.get_value(key).get_type()
    s.set_value(key, GLib.Variant.parse(kind, value, None, None))


def q(x):
    return GLib.Variant('s', str(x)).print_(False)


def installed(p):
    r = subprocess.run(['dpkg-query', '-W', '-f=${Status}', p], capture_output=True, text=True)
    return 'ok installed' in r.stdout


def applets(mode):
    s = settings('org.cinnamon')
    rows = [a.split(':') for a in s.get_strv('enabled-applets')]
    main = next((r[0] for r in rows if r[3].startswith(('grouped-window-list@', 'window-list@'))), None)
    if not main:
        return None
    menu = ('menu@', 'appmenu@', 'cinnamenu@')
    for r in rows:
        if r[0] != main:
            continue
        if r[3].startswith(('grouped-window-list@', 'window-list@')):
            r[1], r[2] = ('left', '50') if mode == 'links' else ('center', '1')
        elif r[3].lower().startswith(menu):
            r[1], r[2] = ('center', '0') if mode == 'alles-mitte' else ('left', '0')
    # Trennstriche direkt neben dem Menü fallen weg, sobald die Programme in der Mitte sind
    if mode != 'links':
        rows = [r for r in rows if not (r[0] == main and r[1] == 'left' and r[3].startswith('separator@'))]
    return main.replace('panel', ''), [':'.join(r) for r in rows]


def aktuelles_bild():
    """Cinnamon 6.8 leert picture-uri beim Start und führt nur noch die Liste je Bildschirm."""
    s = settings('org.cinnamon.desktop.background')
    uris = []
    if s.props.settings_schema.has_key('picture-uri-list'):
        uris = [e.get('picture-uri', '') for e in s.get_value('picture-uri-list').unpack()]
    for uri in (*uris, s.get_string('picture-uri')):
        pfad = Gio.File.new_for_uri(uri).get_path() if uri else None
        if pfad:
            return Path(pfad)
    return None


def motiv_von(bild):
    """huegel, see, ... wenn es ein Bild von Afloat ist, sonst None."""
    m = re.fullmatch(NAME + r'-(?:Dunkel|Hell)-[A-Z][a-z]+-([a-z]+)\.png', bild.name) if bild else None
    return m[1] if m and m[1] in MOTIVE else None


def mein_loginordner():
    return LOGINBILDER / pwd.getpwuid(os.getuid()).pw_name


def bilder_ordner():
    """Der Login darf nicht in den Benutzerordner schauen. Ist er eingerichtet, liegen die Bilder deshalb dort."""
    return (mein_loginordner() if os.access(mein_loginordner(), os.W_OK) else DATA) / NAME


def bilder_zeichnen(look):
    ordner = bilder_ordner()
    ordner.mkdir(parents=True, exist_ok=True)
    print('Hintergrundbilder werden gezeichnet ...')
    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        list(pool.map(lambda m: zeichnen(look, m, ordner / f'{look.name}-{m}.png'), MOTIVE))
    for alt in {ordner, ordner.parent, DATA / NAME, DATA}:
        for f in alt.glob(NAME + '-*.png') if alt.is_dir() else ():
            if motiv_von(f) and not (alt == ordner and f.name.startswith(look.name + '-')):
                f.unlink()
    ordner_anmelden(ordner)
    return ordner


def eigenes_kopieren(bild):
    """Ein eigenes Bild dort ablegen, wo der Login es lesen darf."""
    ordner = mein_loginordner()
    if not os.access(ordner, os.W_OK):
        if 'AFLOAT_KOPIE' not in os.environ:
            return bild
        ordner = DATA
    if bild.is_relative_to('/usr/share'):
        return bild
    ziel = ordner / (EIGENES + bild.name)
    for f in ordner.glob(EIGENES + '*'):
        if f != ziel:
            f.unlink()
    shutil.copyfile(bild, ziel)
    ziel.chmod(0o644)
    return ziel


def ist_bild(pfad):
    try:
        GdkPixbuf.Pixbuf.new_from_file(str(Path(pfad).expanduser()))
        return True
    except GLib.Error:
        return False


def waehle_bild(look, wunsch, erstes_mal):
    """Gibt das zu setzende Bild zurück, oder None, wenn das jetzige bleiben soll."""
    ordner, jetzt = bilder_ordner(), aktuelles_bild()
    if not wunsch:
        motiv = motiv_von(jetzt)
        if not erstes_mal and jetzt and jetzt.is_file() and not motiv:
            wunsch = 'behalten'
        else:
            wunsch = motiv or 'huegel'
    if wunsch == 'behalten' and not (jetzt and jetzt.is_file()):
        wunsch = 'huegel'
    if wunsch in MOTIVE:
        bild = aktiv = ordner / f'{look.name}-{wunsch}.png'
    else:
        aktiv = jetzt if wunsch == 'behalten' else Path(wunsch).expanduser().resolve()
        bild = eigenes_kopieren(aktiv)
        if wunsch == 'behalten' and bild == aktiv:
            bild = None
        aktiv = bild or aktiv
    (DATA / 'login-bild').write_text(str(aktiv))
    return bild


# Ordnerliste der Bildauswahl in den Systemeinstellungen
ORDNERLISTE = HOME / '.config/cinnamon/backgrounds/user-folders.lst'


def ordner_abmelden():
    merker = DATA / 'ordnerliste.json'
    if not merker.exists():
        return
    alt = json.loads(merker.read_text())
    if ORDNERLISTE.exists():
        zeilen = [z for z in ORDNERLISTE.read_text().splitlines(True) if z.strip() not in alt['unsere']]
        if alt['neu'] and [z.strip() for z in zeilen] == alt['grund']:
            ORDNERLISTE.unlink()
            for d in (ORDNERLISTE.parent, ORDNERLISTE.parent.parent):
                if not any(d.iterdir()):
                    d.rmdir()
        else:
            ORDNERLISTE.write_text(''.join(zeilen))
    merker.unlink()


def ordner_anmelden(ordner):
    ordner_abmelden()
    neu = not ORDNERLISTE.exists()
    # Ohne Liste zeigt Cinnamon den Bilder-Ordner, der soll dabei nicht verschwinden
    eigene = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
    grund = [eigene] if neu and eigene else []
    text = ''.join(z + '\n' for z in grund) if neu else ORDNERLISTE.read_text()
    if str(ordner) in text.splitlines():
        return
    (DATA / 'ordnerliste.json').write_text(json.dumps({'neu': neu, 'grund': grund, 'unsere': [str(ordner)]}))
    ORDNERLISTE.parent.mkdir(parents=True, exist_ok=True)
    ORDNERLISTE.write_text(text + str(ordner) + '\n')


def bilder_umziehen(von, nach):
    """Nach dem Ein- oder Ausschalten des Logins."""
    if von == nach or not von.is_dir():
        return
    nach.mkdir(parents=True, exist_ok=True)
    jetzt = aktuelles_bild()
    for f in von.glob('*.png'):
        shutil.copyfile(f, nach / f.name)
        (nach / f.name).chmod(0o644)
    if jetzt and jetzt.parent == von:
        b = json.loads(BACKUP.read_text())
        bild_setzen(b, nach / jetzt.name)
        (DATA / 'login-bild').write_text(str(nach / jetzt.name))
        Gio.Settings.sync()
    ordner_anmelden(nach)
    shutil.rmtree(von)


def bild_setzen(b, bild):
    put(b, 'org.cinnamon.desktop.background', 'picture-uri', q(bild.as_uri()))
    put(b, 'org.cinnamon.desktop.background', 'picture-options', q('zoom'))
    # Ab Cinnamon 6.8 zählt diese Liste (ein Eintrag je Bildschirm)
    put(b, 'org.cinnamon.desktop.background', 'picture-uri-list',
        "[{'picture-uri': <%s>, 'picture-options': <'zoom'>, 'color-shading-type': <'solid'>, "
        "'primary-color': <'#000000'>, 'secondary-color': <'#000000'>}]" % q(bild.as_uri()))

SPICES = HOME / '.config/cinnamon/spices'
SPICE_WERTE = {
    # Erweiterung "Rounded Corners", falls installiert
    'RoundedCorners@klangman': {'auto-include': True, 'corner-radius': 12, 'corners-top': True, 'corners-bottom': True,
                                'disable-maximized': False, 'new-install': 0,
                                # sanfter Schatten, sonst wirkt der Spalt über der Leiste dunkler als der darunter
                                'shadow-size': 14, 'shadow-offset': 2, 'shadow-opacity': 16, 'shadow-unfocused-opacity': 12},
    # Erweiterung "Burn My Windows": 6 = Glide (sanft einschweben), 26 = Magic Lamp (in die Leiste gleiten)
    'CinnamonBurnMyWindows@klangman': {
        'open-window-effect': 6, 'close-window-effect': 6, 'dialog-open-effect': 6, 'dialog-close-effect': 6,
        'minimize-effect': 26, 'unminimize-effect': 26, 'raise-effect': 1000,
        'glide-animation-time': 260, 'magiclamp-animation-time': 420, 'enable-sound': False},
    # Das Startmenü hat einen eigenen Schalter für Animationen, ab Werk aus
    'menu@cinnamon.org': {'enable-animation': True},
}


# Erweiterungen, die --effekte an holt, von Mints eigener Seite (dieselbe Quelle wie in den Systemeinstellungen)
ERWEITERUNGEN = ('RoundedCorners@klangman', 'CinnamonBurnMyWindows@klangman')
ERW_URL = 'https://cinnamon-spices.linuxmint.com/files/extensions/%s.zip'
ERW_ORDNER = HOME / '.local/share/cinnamon/extensions'


def erweiterungen_holen():
    """Lädt fehlende Erweiterungen und legt ihre Einstellungsdatei an. Gibt die vorhandenen zurück."""
    merker = DATA / 'erweiterungen.json'
    unsere = json.loads(merker.read_text()) if merker.exists() else []
    da = []
    for uuid in ERWEITERUNGEN:
        ziel = ERW_ORDNER / uuid
        if not ziel.exists():
            print(f'Erweiterung {uuid} wird geladen ...')
            try:
                with urllib.request.urlopen(ERW_URL % uuid, timeout=30) as antwort:
                    paket = zipfile.ZipFile(io.BytesIO(antwort.read()))
                if not all(n.startswith(uuid + '/') and '..' not in n for n in paket.namelist()):
                    raise OSError('unerwarteter Inhalt')
                ERW_ORDNER.mkdir(parents=True, exist_ok=True)
                merker.write_text(json.dumps(unsere := unsere + [uuid]))
                paket.extractall(ERW_ORDNER)
            except (OSError, zipfile.BadZipFile) as e:
                HINWEISE.append(f'Die Erweiterung {uuid} ließ sich nicht laden ({e}). Alles andere ist eingerichtet.')
                continue
        da.append(uuid)
        datei = SPICES / uuid / f'{uuid}.json'
        if not datei.exists():
            # Die höchste Fassung, die zum installierten Cinnamon passt
            fassungen = [(zahl(f.parent.name), f) for f in ziel.glob('*/settings-schema.json') if zahl(f.parent.name) <= cinnamon_version()]
            quelle = max(fassungen)[1] if fassungen else ziel / 'settings-schema.json'
            if not quelle.exists():
                continue
            d = json.loads(quelle.read_text())
            for v in d.values():
                if isinstance(v, dict) and 'default' in v:
                    v['value'] = v['default']
            datei.parent.mkdir(parents=True, exist_ok=True)
            datei.write_text(json.dumps(d, indent=4, ensure_ascii=False))
    return da


def zahl(text):
    teile = re.findall(r'\d+', text)
    return tuple(map(int, teile)) if re.match(r'\d', text) else (999,)


def cinnamon_version():
    return zahl(subprocess.run(['cinnamon', '--version'], capture_output=True, text=True).stdout.replace('Cinnamon ', '') or '0')


def effekte(b, wunsch):
    if not wunsch:
        return
    aktiv = settings('org.cinnamon').get_strv('enabled-extensions')
    if wunsch == 'an':
        neu = aktiv + [u for u in erweiterungen_holen() if u not in aktiv]
    else:
        neu = [u for u in aktiv if u not in ERWEITERUNGEN]
    put(b, 'org.cinnamon', 'enabled-extensions', GLib.Variant('as', neu).print_(True))


def erweiterungen_weg():
    """Nur die, die Afloat selbst geholt hat."""
    merker = DATA / 'erweiterungen.json'
    for uuid in json.loads(merker.read_text()) if merker.exists() else ():
        shutil.rmtree(ERW_ORDNER / uuid, ignore_errors=True)
        shutil.rmtree(SPICES / uuid, ignore_errors=True)
    for d in (ERW_ORDNER, SPICES):
        if merker.exists() and d.is_dir() and not any(d.iterdir()):
            d.rmdir()


def spices():
    """Nur beim ersten Mal, danach gilt, was der Benutzer dort einstellt."""
    merker = DATA / 'spices.json'
    alt = json.loads(merker.read_text()) if merker.exists() else {}
    frueher = DATA / 'ecken.json'      # Merker der Vorversion
    if frueher.exists():
        alt[str(SPICES / 'RoundedCorners@klangman/RoundedCorners@klangman.json')] = json.loads(frueher.read_text())
    for uuid, werte in SPICE_WERTE.items():
        for f in (SPICES / uuid).glob('*.json'):
            try:
                d = json.loads(f.read_text())
            except ValueError:
                continue
            bekannt = alt.get(str(f))
            # Mit einer neuen Fassung hinzugekommene Werte nur setzen, wenn dort noch der Standard steht
            neu = {k: d[k]['value'] for k in werte if 'value' in d.get(k, {}) and
                   (bekannt is None or k not in bekannt and d[k]['value'] == d[k].get('default'))}
            if bekannt is not None and not neu:
                continue
            alt[str(f)] = {**(bekannt or {}), **neu}
            merker.write_text(json.dumps(alt))
            for k in neu:
                d[k]['value'] = werte[k]
            f.write_text(json.dumps(d, indent=4, ensure_ascii=False))
    merker.write_text(json.dumps(alt))
    frueher.unlink(missing_ok=True)


def spices_zurueck():
    merker = DATA / ('spices.json' if (DATA / 'spices.json').exists() else 'ecken.json')
    if not merker.exists():
        return
    alt = json.loads(merker.read_text())
    if merker.name == 'ecken.json':
        alt = {str(SPICES / 'RoundedCorners@klangman/RoundedCorners@klangman.json'): alt}
    for f, werte in alt.items():
        f = Path(f)
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        for k, v in werte.items():
            if k in d and d[k]['value'] == SPICE_WERTE[f.parent.name].get(k):
                d[k]['value'] = v
        f.write_text(json.dumps(d, indent=4, ensure_ascii=False))


def spice_menue():
    """Einstellungsdateien des Startmenüs, in denen ein eigenes Symbol gewählt ist."""
    for f in (HOME / '.config/cinnamon/spices/menu@cinnamon.org').glob('*.json'):
        try:
            d = json.loads(f.read_text())
        except ValueError:
            continue
        if d.get('menu-custom', {}).get('value') and 'menu-icon' in d:
            yield f, d


def menue_symbol(b, symbol):
    put(b, 'org.cinnamon', 'app-menu-icon-name', q(symbol))
    merker = DATA / 'menue.json'
    alt = json.loads(merker.read_text()) if merker.exists() else {}
    for f, d in spice_menue():
        if str(f) not in alt:
            alt[str(f)] = d['menu-icon']['value']
            merker.write_text(json.dumps(alt))
        d['menu-icon']['value'] = symbol
        f.write_text(json.dumps(d, indent=4, ensure_ascii=False))


def menue_symbol_zurueck():
    merker = DATA / 'menue.json'
    alt = json.loads(merker.read_text()) if merker.exists() else {}
    for f, d in spice_menue():
        if str(f) in alt and d['menu-icon']['value'].startswith('afloat-'):
            d['menu-icon']['value'] = alt[str(f)]
            f.write_text(json.dumps(d, indent=4, ensure_ascii=False))


def fehlende_pakete():
    missing = [p for p in PACKAGES if not installed(p)]
    if not Path('/usr/share/icons', ZEIGER).exists():
        missing.append('mint-cursor-themes')
    return missing


def wahlweise(was, tun, *args):
    """Beiwerk darf scheitern, etwa nach einem großen Update des Programms. Der Rest wird trotzdem eingerichtet."""
    try:
        return tun(*args)
    except Exception as e:
        HINWEISE.append(f'{was}: ausgelassen, das ließ sich nicht anpassen ({type(e).__name__}: {e}).')


def an(look, mode, wunsch):
    if not settings('org.cinnamon'):
        sys.exit('Das hier ist kein Cinnamon-Desktop. Nichts geändert.')
    missing = fehlende_pakete()
    if missing:
        print('Diese Pakete fehlen noch:', ', '.join(missing))
        if subprocess.run(['sudo', 'apt-get', 'install', '-y', *missing]).returncode:
            sys.exit('Die Pakete ließen sich nicht installieren. Nichts geändert.')
    DATA.mkdir(parents=True, exist_ok=True)
    erstes_mal = not BACKUP.exists()
    if erstes_mal:
        sichern({})      # ab hier lässt sich alles zurückrollen
    build_theme(look)
    icons = build_icons(look)
    (DATA / 'menue').write_text(look.menue)
    bilder_zeichnen(look)
    bild = waehle_bild(look, wunsch, erstes_mal)
    write_gtk3(look)
    write_gtk4(look)
    wahlweise('Firefox und Thunderbird', write_mozilla, look)
    wahlweise('LibreOffice', write_libreoffice, look)
    b = json.loads(BACKUP.read_text()) if BACKUP.exists() else {}
    iface = 'org.cinnamon.desktop.interface'
    put(b, iface, 'gtk-theme', q(look.name))
    put(b, iface, 'icon-theme', q(icons))
    put(b, iface, 'cursor-theme', q(ZEIGER))
    put(b, iface, 'font-name', q('Inter 10'))
    put(b, 'org.cinnamon.desktop.wm.preferences', 'titlebar-font', q('Inter Semi-Bold 10'))
    put(b, 'org.nemo.desktop', 'font', q('Inter 10'))
    put(b, 'org.gnome.desktop.interface', 'monospace-font-name', q('JetBrains Mono 11'))
    put(b, 'org.gnome.desktop.interface', 'document-font-name', q('Inter 11'))
    put(b, 'org.x.apps.portal', 'color-scheme', q('prefer-light' if look.hell else 'prefer-dark'))
    for k, v in (('font-time', 'Inter Light 72'), ('font-date', 'Inter 22'), ('font-message', 'Inter 14')):
        put(b, 'org.cinnamon.desktop.screensaver', k, q(v))
    put(b, 'org.cinnamon.theme', 'name', q(look.name))
    if bild:
        bild_setzen(b, bild)
    # Nemo: mehr Ruhe, die Menüzeile erscheint mit der Alt-Taste
    put(b, 'org.nemo.window-state', 'start-with-menu-bar', 'false', einmal=True)
    put(b, 'org.nemo.window-state', 'sidebar-width', '210', einmal=True)
    wahlweise('Fenster-Animationen', effekte, b, EFFEKTE)
    wahlweise('Einstellungen der Erweiterungen', spices)
    if icons == look.name:
        wahlweise('Symbol des Startmenüs', menue_symbol, b, f'afloat-{look.menue}-symbolic')
    for k, v in (('desktop-effects', 'true'), ('desktop-effects-on-menus', 'true'), ('desktop-effects-on-dialogs', 'true'),
                 ('desktop-effects-map', q('traditional')), ('desktop-effects-close', q('traditional')),
                 ('desktop-effects-minimize', q('traditional')), ('desktop-effects-change-size', 'true'),
                 ('desktop-effects-workspace', 'true'), ('window-effect-speed', '0')):
        put(b, 'org.cinnamon', k, v)
    # Die Anordnung wird nur beim ersten Mal oder auf Wunsch angefasst
    put(b, 'org.gnome.Terminal.Legacy.Settings', 'theme-variant', q('light' if look.hell else 'dark'))
    res = applets(mode or 'links') if mode or erstes_mal else None
    if res:
        pid, rows = res
        put(b, 'org.cinnamon', 'enabled-applets', GLib.Variant('as', rows).print_(False))
        s = settings('org.cinnamon')
        heights = [f'{pid}:62' if h.split(':')[0] == pid else h for h in s.get_strv('panels-height')]
        put(b, 'org.cinnamon', 'panels-height', GLib.Variant('as', heights).print_(False))
        try:
            zones = json.loads(s.get_string('panel-zone-icon-sizes'))
            for z in zones:
                if str(z.get('panelId')) == pid:
                    z.update(left=28, center=28)
            put(b, 'org.cinnamon', 'panel-zone-icon-sizes', q(json.dumps(zones)))
        except (ValueError, AttributeError):
            pass
    if settings('org.x.velocitty'):      # Mints neues Terminal
        write_velocitty(look)
        put(b, 'org.x.velocitty', 'palette', q(NAME))
        put(b, 'org.x.velocitty', 'color-scheme', q('light' if look.hell else 'dark'))
    prof = settings('org.gnome.Terminal.ProfilesList')
    if prof:
        path = f"/org/gnome/terminal/legacy/profiles:/:{prof.get_string('default')}/"
        t = 'org.gnome.Terminal.Legacy.Profile'
        pal = TERMINAL[look.modus]
        for k, v in {'use-theme-colors': 'false', 'background-color': q(look.css['@bg']),
                     'foreground-color': q(look.css['@fg']), 'palette': GLib.Variant('as', pal).print_(False)}.items():
            put(b, t, k, v, path)
    Gio.Settings.sync()
    ziel = THEMES / look.name
    remove_own(THEMES, ziel)
    remove_own(HOME / '.icons', HOME / '.icons' / look.name)
    if laeuft('firefox', 'firefox-bin', 'thunderbird', 'thunderbird-bin'):
        print('Firefox und Thunderbird zeigen den neuen Look erst nach einem Neustart.')
    for h in HINWEISE:
        print('ACHTUNG:', h)
    print('Fertig. Falls etwas noch alt aussieht: Strg+Alt+Esc lädt Cinnamon neu (unter Wayland neu anmelden).')
    wer = f' --fuer {pwd.getpwuid(os.getuid()).pw_name}' if 'AFLOAT_KOPIE' in os.environ else ''
    print(f'Rückgängig: ./uninstall.sh{wer}')


def menue_wahl(wunsch):
    merker = DATA / 'menue'
    return wunsch or (merker.read_text() if merker.exists() else 'kacheln')


def an_sicher(look, mode, wunsch):
    erstes_mal = not BACKUP.exists()
    try:
        an(look, mode, wunsch)
    except BaseException as e:
        if erstes_mal and BACKUP.exists():
            aus()
            print('Beim Einrichten ist etwas schiefgegangen, deshalb wurde alles zurückgerollt.')
        elif not isinstance(e, SystemExit):
            print('Der Wechsel ist fehlgeschlagen. "aus" stellt den Stand vor Afloat wieder her.')
        if not isinstance(e, KeyboardInterrupt):
            raise
        sys.exit(130)


def noch_da(key, old):
    """Ein inzwischen gelöschtes altes Theme wird nicht wiederhergestellt, dann gilt Mints Standard."""
    ordner = {'gtk-theme': 'themes', 'name': 'themes', 'icon-theme': 'icons', 'cursor-theme': 'icons'}.get(key)
    if not ordner:
        return True
    name = GLib.Variant.parse(None, old, None, None).get_string()
    return any((w / name).exists() for w in (HOME / f'.{ordner}', HOME / f'.local/share/{ordner}',
                                             Path(f'/usr/share/{ordner}'), Path(f'/usr/local/share/{ordner}')))


def noch_offen():
    """Bricht ab, bevor etwas geändert wird: offene Programme schreiben ihre Einstellungen beim Beenden wieder zurück."""
    if not BACKUP.exists():
        return
    offen = []
    if (DATA / 'libreoffice.json').exists() and laeuft('soffice.bin'):
        offen.append('LibreOffice')
    for ort, vorlage in mozilla_profile():
        name = 'Firefox' if vorlage == 'firefox.css' else 'Thunderbird'
        # Die Sperrdatei bleibt nach einem Absturz liegen, deshalb zählt sie nur zusammen mit dem laufenden Programm
        if name not in offen and os.path.lexists(ort / 'lock') and laeuft(name.lower(), name.lower() + '-bin'):
            offen.append(name)
    if offen:
        wer = ' und '.join(offen)
        sys.exit(f'Bitte zuerst {wer} schließen und dann noch einmal entfernen. Sonst blieben dort Einstellungen zurück. Nichts geändert.')


def aus():
    if not BACKUP.exists():
        sys.exit('Kein Backup gefunden, es gibt nichts zurückzusetzen.')
    for ident, old in json.loads(BACKUP.read_text()).items():
        schema, path, key = ident.split('|')
        s = settings(schema, path or None)
        if not s or not s.props.settings_schema.has_key(key):
            continue
        if old is None or not noch_da(key, old):
            s.reset(key)
        else:
            s.set_value(key, GLib.Variant.parse(None, old, None, None))
    Gio.Settings.sync()
    remove_own(THEMES)
    remove_own(HOME / '.icons')
    menue_symbol_zurueck()
    spices_zurueck()
    erweiterungen_weg()
    ordner_abmelden()
    remove_mozilla()
    remove_libreoffice()
    for f in (GTK3, GTK4):
        if f.exists() and MARKE in f.read_text():
            f.unlink()
    VELOCITTY.unlink(missing_ok=True)
    for d in (VELOCITTY.parent, VELOCITTY.parent.parent, HOME / '.icons', GTK3.parent, *(ort / 'chrome' for ort, _ in mozilla_profile())):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()
    if os.access(mein_loginordner(), os.W_OK):
        for f in mein_loginordner().iterdir():
            shutil.rmtree(f) if f.is_dir() else f.unlink()
    shutil.rmtree(DATA)
    print('Alles ist wieder wie vorher. Die installierten Pakete bleiben erhalten.')


# ---------- Login-Bildschirm (braucht Administratorrechte) ----------
CONF = Path('/etc/lightdm/slick-greeter.conf')
ALT = Path('/etc/lightdm/slick-greeter.conf.vor-afloat')
SYS = [Path('/usr/share/themes'), Path('/usr/share/icons')]
SYSBILD = Path('/usr/share/backgrounds/afloat-login.png')


def als_root(*args):
    return subprocess.run(['sudo', sys.executable, str(Path(__file__).resolve()), *args]).returncode


def login():
    aktiv = next((f for f in THEMES.glob(NAME + '-*') if (f / '.afloat').exists()), None)
    if not aktiv or not (DATA / 'login-bild').exists():
        sys.exit('Bitte zuerst "an" ausführen, der Login übernimmt dann denselben Look.')
    if not Path('/usr/sbin/slick-greeter').exists() and not shutil.which('slick-greeter'):
        sys.exit('Der Login-Bildschirm von Mint (slick-greeter) ist hier nicht installiert.')
    if not Path((DATA / 'login-bild').read_text()).is_file():
        sys.exit('Das Hintergrundbild fehlt. Bitte einmal ./install.sh ausführen, danach noch einmal "login".')
    if als_root('_login', '--home', str(HOME), '--theme', aktiv.name):
        sys.exit(1)
    bilder_umziehen(DATA / NAME, bilder_ordner())
    bild = Path((DATA / 'login-bild').read_text())
    if not motiv_von(bild) and eigenes_kopieren(bild) != bild:
        b = json.loads(BACKUP.read_text())
        bild_setzen(b, eigenes_kopieren(bild))
        Gio.Settings.sync()
    print('Jeder Benutzer mit Afloat sieht dort sein eigenes Hintergrundbild, sobald er ./install.sh ausgeführt hat.')


def login_aus():
    if BACKUP.exists():
        bilder_umziehen(mein_loginordner() / NAME, DATA / NAME)
        jetzt = aktuelles_bild()
        if jetzt and jetzt.parent == mein_loginordner() and jetzt.is_file():      # eigenes Bild
            shutil.copyfile(jetzt, DATA / jetzt.name)
            bild_setzen(json.loads(BACKUP.read_text()), DATA / jetzt.name)
            (DATA / 'login-bild').write_text(str(DATA / jetzt.name))
            Gio.Settings.sync()
    sys.exit(als_root('_login-aus'))


# ---------- Für einen anderen Benutzer ----------
def root_fuer(name, argumente):
    """Führt an oder aus im Konto eines anderen Benutzers aus, mit dessen Rechten."""
    try:
        u = pwd.getpwnam(name)
    except KeyError:
        sys.exit(f'Den Benutzer {name} gibt es nicht. Nichts geändert.')
    if not 1000 <= u.pw_uid < 60000 or not Path(u.pw_dir).is_dir():
        sys.exit(f'{name} ist kein normales Benutzerkonto. Nichts geändert.')
    if argumente[0] == 'an' and (fehlt := fehlende_pakete()):
        if subprocess.run(['apt-get', 'install', '-y', *fehlt]).returncode:
            sys.exit('Die Pakete ließen sich nicht installieren. Nichts geändert.')
    # Der andere Benutzer darf nicht in diesen Ordner schauen, deshalb eine Kopie auf Zeit
    with tempfile.TemporaryDirectory(prefix='afloat-') as tmp:
        kopie = Path(tmp) / 'afloat'
        shutil.copytree(HERE, kopie, ignore=shutil.ignore_patterns('.git', '__pycache__'))
        if '--bild' in argumente:
            n = argumente.index('--bild') + 1
            if argumente[n] not in (*MOTIVE, 'behalten'):
                quelle = Path(argumente[n])
                (Path(tmp) / 'bild').mkdir()
                argumente[n] = str(shutil.copyfile(quelle, Path(tmp) / 'bild' / quelle.name))
        subprocess.run(['chmod', '-R', 'a+rX', tmp], check=True)
        env = {'HOME': u.pw_dir, 'USER': name, 'LOGNAME': name, 'PATH': '/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin',
               'LANG': os.environ.get('LANG', 'C.UTF-8'), 'AFLOAT_KOPIE': '1'}
        bus, start = Path(f'/run/user/{u.pw_uid}'), ['dbus-run-session', '--']
        if (bus / 'bus').exists():      # gerade angemeldet: die Änderung kommt dort sofort an
            env.update(XDG_RUNTIME_DIR=str(bus), DBUS_SESSION_BUS_ADDRESS=f'unix:path={bus}/bus')
            start = []
        print(f'Benutzer {name}:', flush=True)
        # Der kurzlebige Sitzungsbus meldet jeden Dienststart, das ist nur Rauschen. Echte Fehler bleiben sichtbar.
        with open(Path(tmp) / 'meldungen', 'w+', errors='replace') as meldungen:
            code = subprocess.run([*start, sys.executable, str(kopie / 'afloat.py'), *argumente], env=env, cwd='/', stderr=meldungen,
                                  user=u.pw_uid, group=u.pw_gid, extra_groups=os.getgrouplist(name, u.pw_gid)).returncode
            meldungen.seek(0)
            for z in meldungen:
                if not z.startswith(('dbus-daemon[', "A connection to the bus can't be made")):
                    print(z, end='', file=sys.stderr)
        return code


def benutzer():
    return [u for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000 and not u.pw_shell.endswith(('nologin', 'false'))]


def andere_aktualisieren():
    """Für update.sh: alle anderen, die Afloat eingerichtet haben, bekommen die neue Fassung mit ihren Einstellungen."""
    if all(u.pw_uid == os.getuid() for u in benutzer()):
        return 0
    admin = {g.gr_gid for g in grp.getgrall() if g.gr_name in ('sudo', 'admin')}
    if not admin & set(os.getgroups()):
        print('Andere Benutzer bleiben unverändert, dafür braucht es Administratorrechte.')
        return 0
    return als_root('_andere')


def root_andere():
    ich, fehler = int(os.environ.get('SUDO_UID', 0)), []
    for u in benutzer():
        # Ein Backup hat nur, wer Afloat gerade eingeschaltet hat
        if u.pw_uid != ich and (Path(u.pw_dir) / BACKUP.relative_to(HOME)).exists():
            if root_fuer(u.pw_name, ['an', '--wie-bisher']):
                fehler.append(u.pw_name)
    if fehler:
        print('Nicht aktualisiert:', ', '.join(fehler))
    return 1 if fehler else 0


def root_login(home, name):
    if not ALT.exists():
        ALT.write_text(CONF.read_text() if CONF.exists() else '')
    try:
        root_login_schreiben(Path(home), name)
    except BaseException:
        root_login_aus()
        print('Beim Einrichten ist etwas schiefgegangen, deshalb wurde alles zurückgerollt.')
        raise


def root_login_schreiben(home, name):
    for ziel, quelle in zip(SYS, (home / '.themes' / name, home / '.icons' / name)):
        remove_own(ziel)
        if quelle.exists():
            shutil.copytree(quelle, ziel / name, symlinks=True)
    # nur in der Kopie für den Login, die Fenster der Benutzer bleiben davon unberührt
    for f in ('gtk.css', 'gtk-dark.css'):
        if (css := SYS[0] / name / 'gtk-3.0' / f).exists():
            css.write_text(css.read_text() + (HERE / 'login.css').read_text())
    SYSBILD.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile((home / '.local/share/afloat/login-bild').read_text(), SYSBILD)
    SYSBILD.chmod(0o644)
    LOGINBILDER.mkdir(exist_ok=True)
    for u in pwd.getpwall():
        ordner = LOGINBILDER / u.pw_name
        if 1000 <= u.pw_uid < 60000 and not ordner.exists():
            ordner.mkdir(mode=0o755)
            os.chown(ordner, u.pw_uid, u.pw_gid)
    c = configparser.RawConfigParser(strict=False)
    c.read(CONF)
    if not c.has_section('Greeter'):
        c.add_section('Greeter')
    icons = name if (SYS[1] / name).exists() else 'Papirus'
    for k, v in {'background': SYSBILD, 'draw-user-backgrounds': 'true', 'draw-grid': 'false',
                 'theme-name': name, 'icon-theme-name': icons, 'cursor-theme-name': ZEIGER,
                 'font-name': 'Inter 11'}.items():
        c.set('Greeter', k, v)
    with open(CONF, 'w') as f:
        c.write(f, space_around_delimiters=False)
    print('Der Login-Bildschirm ist angepasst. Zurück: python3 afloat.py login-aus')


def root_login_aus():
    if not ALT.exists():
        sys.exit('Der Login-Bildschirm wurde nicht verändert.')
    alt = ALT.read_text()
    CONF.write_text(alt) if alt else CONF.unlink(missing_ok=True)
    ALT.unlink()
    SYSBILD.unlink(missing_ok=True)
    if LOGINBILDER.is_dir():
        ich = int(os.environ.get('SUDO_UID', -1))
        for ordner in LOGINBILDER.iterdir():
            # Bilder anderer Benutzer bleiben liegen, sonst verlören sie ihren Hintergrund
            if ordner.stat().st_uid == ich or not any(ordner.iterdir()):
                shutil.rmtree(ordner)
        if not any(LOGINBILDER.iterdir()):
            LOGINBILDER.rmdir()
    for ziel in SYS:
        remove_own(ziel)
    print('Der Login-Bildschirm ist wieder wie vorher.')


# ---------- Fragen beim Einrichten ----------
def frage(text, auswahl, vorgabe, pfad=False):
    """Nummer oder Name, Enter nimmt die Vorgabe."""
    print(f'\n{text}\n  ' + '  '.join(f'{n} {w}' for n, w in enumerate(auswahl, 1)))
    while True:
        antwort = input(f'  [{vorgabe}]: ').strip().strip('\'"')
        klein = antwort.lower().replace('ü', 'ue')
        if not antwort:
            return vorgabe
        if klein in auswahl:
            return klein
        if antwort.isdecimal() and 1 <= int(antwort) <= len(auswahl):
            return auswahl[int(antwort) - 1]
        if pfad and Path(antwort).expanduser().is_file():
            if ist_bild(antwort):
                return antwort
            print('  Diese Datei lässt sich nicht als Bild öffnen.')
            continue
        print('  Bitte Nummer oder Name eingeben' + (', oder den Pfad zu einem Bild.' if pfad else '.'))


def stand():
    """Was gerade eingerichtet ist, als Vorgabe für die Fragen."""
    s = {'modus': 'dunkel', 'farbe': 'blau', 'bild': 'huegel', 'menue': menue_wahl(None), 'apps': 'links',
         'libreoffice': 'ruhig', 'effekte': 'aus'}
    if not BACKUP.exists():
        return s
    for f in THEMES.glob(NAME + '-*-*'):
        modus, farbe = f.name.lower().split('-')[1:3]
        if (f / '.afloat').exists() and farbe in FARBEN:
            s.update(modus=modus, farbe=farbe)
    s['bild'] = motiv_von(aktuelles_bild()) or 'behalten'
    cinnamon = settings('org.cinnamon')
    zone = {}
    s['apps'] = 'mitte'
    for zeile in cinnamon.get_strv('enabled-applets'):
        _, ort, _, name = zeile.split(':')[:4]
        zone.setdefault('liste' if 'window-list@' in name else 'menue' if 'menu@' in name.lower() else name, ort)
    if zone.get('liste') == 'left':
        s['apps'] = 'links'
    elif zone.get('menue') == 'center':
        s['apps'] = 'alles-mitte'
    merker = DATA / 'libreoffice.json'
    if merker.exists():
        s['libreoffice'] = next((o['ansicht'] for o in json.loads(merker.read_text()).values() if 'ansicht' in o), 'ruhig')
    if 'CinnamonBurnMyWindows@klangman' in cinnamon.get_strv('enabled-extensions'):
        s['effekte'] = 'an'
    return s


def fragen(a, menues):
    print('Enter übernimmt die Vorgabe in eckigen Klammern. Strg+C bricht ab.')
    ich = pwd.getpwuid(os.getuid()).pw_name
    andere = sorted(u.pw_name for u in pwd.getpwall() if 1000 <= u.pw_uid < 60000 and u.pw_name != ich
                    and not u.pw_shell.endswith(('nologin', 'false')))
    fremd = False
    if andere:
        a.fuer = frage('Für welchen Benutzer?', [ich, *andere], ich)
        fremd = a.fuer != ich
    da = BACKUP.exists() and not fremd
    vor = stand() if not fremd else {'modus': 'dunkel', 'farbe': 'blau', 'bild': 'huegel', 'menue': 'kacheln',
                                     'apps': 'links', 'libreoffice': 'ruhig', 'effekte': 'aus'}
    for k, text, auswahl in (
            ('modus', 'Hell oder dunkel?', ['dunkel', 'hell']),
            ('farbe', 'Farbe?', list(FARBEN)),
            ('bild', 'Hintergrundbild? (auch der Pfad zu einem eigenen Bild geht)', [*MOTIVE, 'behalten']),
            ('menue', 'Symbol des Startmenüs?', menues),
            ('apps', 'Wo stehen die Programme in der Leiste? (alles-mitte: Menü auch in der Mitte)', ['links', 'mitte', 'alles-mitte']),
            ('libreoffice', 'LibreOffice: ruhige oder volle Ansicht?', ['ruhig', 'voll']),
            ('effekte', 'Fenster-Animationen und runde Ecken unten? (lädt zwei Erweiterungen)', ['an', 'aus'])):
        antwort = frage(text, auswahl, vor[k], k == 'bild')
        # Unverändertes nicht noch einmal anfassen, sonst gingen eigene Umstellungen in der Leiste verloren
        bleibt = antwort == vor[k] and (da or k == 'effekte') and k in ('bild', 'apps', 'libreoffice', 'effekte')
        setattr(a, k, None if bleibt else antwort)
    print()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('was', choices=['an', 'aus', 'login', 'login-aus', 'andere', '_login', '_login-aus', '_fuer', '_andere'],
                   metavar='an|aus|login|login-aus|andere')
    p.add_argument('--apps', choices=['mitte', 'links', 'alles-mitte'])
    p.add_argument('--modus', choices=['dunkel', 'hell'], default='dunkel')
    p.add_argument('--farbe', choices=list(FARBEN), default='blau')
    p.add_argument('--bild', help=', '.join(MOTIVE) + ', behalten oder Pfad zu einem eigenen Bild')
    p.add_argument('--menue', choices=sorted(f.stem for f in (HERE / 'menue').glob('*.svg')))
    p.add_argument('--fuer', metavar='BENUTZER', help='für einen anderen Benutzer (fragt nach dem Passwort)')
    p.add_argument('--libreoffice', choices=['ruhig', 'voll'], help='aufgeräumte oder volle Ansicht in LibreOffice')
    p.add_argument('--effekte', choices=['an', 'aus'], help='Fenster-Animationen und runde Ecken unten, lädt zwei Erweiterungen')
    p.add_argument('--fragen', action='store_true', help='alle Optionen der Reihe nach abfragen')
    p.add_argument('--wie-bisher', action='store_true', help='Modus und Farbe vom jetzigen Stand übernehmen (für update.sh)')
    p.add_argument('--nur-pruefen', action='store_true', help=argparse.SUPPRESS)      # für uninstall.sh
    p.add_argument('--weiter', help=argparse.SUPPRESS)
    p.add_argument('--home', help=argparse.SUPPRESS)
    p.add_argument('--theme', help=argparse.SUPPRESS)
    a = p.parse_args()
    root = os.geteuid() == 0
    if a.was.startswith('_'):
        if not root:
            sys.exit('Bitte "login" ohne Unterstrich verwenden.')
        if a.was == '_fuer':
            sys.exit(root_fuer(a.fuer, json.loads(a.weiter)))
        if a.was == '_andere':
            sys.exit(root_andere())
        root_login(a.home, a.theme) if a.was == '_login' else root_login_aus()
        sys.exit()
    if root:
        sys.exit('Bitte ohne sudo starten.')
    if a.was == 'andere':
        sys.exit(andere_aktualisieren())
    if a.wie_bisher and a.was == 'an':
        if not BACKUP.exists():
            sys.exit('Afloat ist noch nicht eingerichtet. Bitte zuerst ./install.sh ausführen.')
        # Alles andere bleibt ohne Angabe ohnehin, wie es ist
        vor = stand()
        a.modus, a.farbe = vor['modus'], vor['farbe']
    if a.fragen and a.was == 'an':
        if not settings('org.cinnamon'):
            sys.exit('Das hier ist kein Cinnamon-Desktop. Nichts geändert.')
        try:
            fragen(a, sorted(f.stem for f in (HERE / 'menue').glob('*.svg')))
        except (KeyboardInterrupt, EOFError):
            sys.exit('\nAbgebrochen. Nichts geändert.')
    if a.bild and a.bild not in (*MOTIVE, 'behalten') and not Path(a.bild).expanduser().is_file():
        sys.exit(f'Das Bild {a.bild} gibt es nicht. Motive: ' + ', '.join(MOTIVE) + '. Nichts geändert.')
    if a.bild and a.bild not in (*MOTIVE, 'behalten') and not ist_bild(a.bild):
        sys.exit(f'{a.bild} lässt sich nicht als Bild öffnen. Nichts geändert.')
    if a.fuer and a.fuer != pwd.getpwuid(os.getuid()).pw_name:
        if a.was not in ('an', 'aus'):
            sys.exit('--fuer geht mit "an" und "aus". Der Login gilt ohnehin für alle Benutzer.')
        weiter = [a.was]
        if a.was == 'an':
            for k in ('modus', 'farbe', 'apps', 'menue', 'bild', 'libreoffice', 'effekte'):
                if v := getattr(a, k):
                    weiter += ['--' + k, str(Path(v).expanduser().resolve()) if k == 'bild' and v not in (*MOTIVE, 'behalten') else v]
        sys.exit(als_root('_fuer', '--fuer', a.fuer, '--weiter', json.dumps(weiter)))
    if a.libreoffice:
        LO_WUNSCH = a.libreoffice
    EFFEKTE = a.effekte
    if a.was == 'an':
        an_sicher(Look(a.modus, a.farbe, menue_wahl(a.menue)), a.apps, a.bild)
    elif a.was == 'aus':
        noch_offen()
        if not a.nur_pruefen:
            aus()
    elif a.was == 'login':
        login()
    else:
        login_aus()
