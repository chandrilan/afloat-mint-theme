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
import argparse, colorsys, configparser, json, os, pwd, random, re, shutil, subprocess, sys
from pathlib import Path
import gi
gi.require_version('Gio', '2.0')
from gi.repository import Gio, GLib

NAME = 'Afloat'
HERE = Path(__file__).resolve().parent
HOME = Path.home()
THEMES = HOME / '.themes'
GTK3 = HOME / '.config/gtk-3.0/gtk.css'
GTK4 = HOME / '.config/gtk-4.0/gtk.css'
MARKE = '/* von Afloat angelegt */'
ZEILE = '// Afloat'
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


def hls(h, l, s):
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l)), max(0, min(1, s))))


def hx(c):
    return '#%02x%02x%02x' % tuple(c)


def unhx(v):
    return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))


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
    leer = 'none'
    for name, kachel, w, farbe in (('hover', c['@bg2'], 0, leer), ('offen', leer, 5, c['@fg']),
                                   ('offen-hover', c['@bg2'], 5, c['@fg']), ('aktiv', c['@bg3'], 16, look.linie),
                                   ('ruf', look.linie + '55', 16, look.linie)):
        (folder / f'{name}.svg').write_text(svg.format(
            40, 62, f'<rect y="12" width="40" height="38" rx="10" fill="{kachel}"/>'
                    f'<rect x="{20 - w / 2}" y="46" width="{w}" height="2.500" rx="1.250" fill="{farbe}"/>'))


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
            (out / f.name.replace(f'-{look.ordner}', '', 1)).symlink_to(f)
        dirs.append(size)
    if not dirs:
        return base
    (ziel / 'scalable/apps').mkdir(parents=True)
    shutil.copyfile(HERE / f'menue/{look.menue}.svg', ziel / f'scalable/apps/afloat-{look.menue}-symbolic.svg')
    datei = look.fill((HERE / 'dateien.svg').read_text())
    for name in ('system-file-manager', 'nemo', 'file-manager'):
        (ziel / f'scalable/apps/{name}.svg').write_text(datei)
    (ziel / '.afloat').write_text(base)
    text = f'[Icon Theme]\nName={look.name}\nInherits={base},Papirus,mint-y,hicolor\n'
    text += 'Directories=' + ','.join(f'{s}x{s}/places' for s in dirs) + ',scalable/apps\n'
    text += '\n[scalable/apps]\nContext=Applications\nSize=16\nMinSize=8\nMaxSize=512\nType=Scalable\n'
    for s in dirs:
        text += f'\n[{s}x{s}/places]\nContext=Places\nSize={s}\n'
        text += 'Type=Scalable\nMinSize=64\nMaxSize=512\n' if s == 64 else 'Type=Fixed\n'
    (ziel / 'index.theme').write_text(text)
    return look.name


def write_gtk3():
    """Luft um den Text im Terminal. Das geht nur über die persönliche Datei."""
    if GTK3.exists() and MARKE not in GTK3.read_text():
        return
    GTK3.parent.mkdir(parents=True, exist_ok=True)
    GTK3.write_text(MARKE + '\nvte-terminal, terminal-window vte-terminal { padding: 12px 14px; }\n')


TERMINAL = {
    'dunkel': ['#2b3448', '#f28b95', '#9ad8a9', '#f0cb8d', '#8fb0ff', '#c9a7f5', '#8ad3e0', '#cfd6e4',
               '#55617c', '#ffa3ac', '#b2e8bf', '#ffdda6', '#adc5ff', '#dabffc', '#a7e5ef', '#f2f5fb'],
    # Die beiden "Weiß" sind im hellen Modus dunkel, sonst wäre solcher Text unsichtbar
    'hell': ['#2b3140', '#b3372f', '#2f7d4f', '#8a6100', '#3458c0', '#7a48b8', '#1b7484', '#454c5e',
             '#6b7384', '#c9483f', '#2f8552', '#8f660c', '#4d70d8', '#8d5ccb', '#207d8d', '#737b8d'],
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


def write_gtk4(look):
    """Neuere Apps (libadwaita) übernehmen vom Theme nur den Akzent, die Flächen kommen von hier."""
    if GTK4.exists() and MARKE not in GTK4.read_text():
        print(f'Hinweis: {GTK4} gibt es schon und bleibt unverändert. Neuere Apps behalten ihre Grautöne.')
        return
    c = look.css
    flaechen = {'window': c['@bg2'], 'view': '#ffffff' if look.hell else c['@bg'], 'headerbar': c['@bg2'],
                'sidebar': c['@bg2'], 'secondary-sidebar': c['@bg'], 'dialog': c['@bg2'], 'popover': c['@bg']}
    text = MARKE + '\n'
    for k, v in flaechen.items():
        text += f'@define-color {k.replace("-", "_")}_bg_color {v};\n'
    text += ':root {\n' + ''.join(f'  --{k}-bg-color: {v};\n' for k, v in flaechen.items()) + '}\n'
    GTK4.parent.mkdir(parents=True, exist_ok=True)
    GTK4.write_text(text)


def mozilla_profile():
    """Alle Profile von Firefox und Thunderbird, auch aus Flatpaks."""
    fx, tb = 'firefox.css', 'thunderbird.css'
    for wurzel, vorlage in ((HOME / '.mozilla/firefox', fx), (HOME / '.config/mozilla/firefox', fx),
                            (HOME / '.var/app/org.mozilla.firefox/.mozilla/firefox', fx),
                            (HOME / '.var/app/org.mozilla.firefox/config/mozilla/firefox', fx),
                            (HOME / '.thunderbird', tb),
                            (HOME / '.var/app/org.mozilla.Thunderbird/.thunderbird', tb)):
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


def lo_werte(look):
    return {('/org.openoffice.Office.Common/Misc', 'SymbolStyle'): 'sifr' if look.hell else 'sifr_dark',
            ('/org.openoffice.Office.Common/Appearance', 'ApplicationAppearance'): '0'}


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
        return
    if laeuft('soffice.bin'):
        print('Hinweis: LibreOffice ist geöffnet. Bitte schließen und ./install.sh noch einmal ausführen.')
        return
    merker = DATA / 'libreoffice.json'
    alle = json.loads(merker.read_text()) if merker.exists() else {}
    werte = lo_werte(look)
    for ort in orte:
        f = ort / 'registrymodifications.xcu'
        text = f.read_text() if f.exists() else ''
        if str(ort) not in alle:
            alle[str(ort)] = {'neu': not f.exists(), 'werte': [[*k, lo_suche(text, *k)] for k in werte]}
            merker.write_text(json.dumps(alle))
        lo_schreiben(ort, {k: f'<item oor:path="{k[0]}"><prop oor:name="{k[1]}" oor:op="fuse"><value>{v}</value></prop></item>\n'
                           for k, v in werte.items()})


def remove_libreoffice():
    merker = DATA / 'libreoffice.json'
    if not merker.exists():
        return
    if laeuft('soffice.bin'):
        print('Hinweis: LibreOffice ist geöffnet, dort bleiben die Symbole von Afloat eingestellt.')
        return
    for ort, alt in json.loads(merker.read_text()).items():
        ort = Path(ort)
        if ort.exists():
            lo_schreiben(ort, {(p, n): z for p, n, z in alt['werte']})
            f = ort / 'registrymodifications.xcu'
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


MOTIVE = ('huegel', 'berge', 'verlauf', 'bogen')


def build_wallpaper(look, motiv):
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf
    h = look.h
    if look.hell:
        sky = [hls(h, .84, .45), hls(h + 8, .92, .5), (250, 222, 200)]
        hills = [hls(h, l, s) for l, s in ((.80, .36), (.71, .34), (.62, .32), (.54, .30))]
        sun = '#fffaf0'
    else:
        k = .37 if look.farbe == 'blau' else .28
        sky = [hls(h, .16, k), hls(h, .38, k * .8), (224, 165, 143)]
        hills = [hls(h, l, k * f) for l, f in ((.44, .65), (.31, .85), (.255, .95), (.22, 1))]
        sun = '#f6d2b0'
    licht = .45 if look.hell else .20

    def heller(c, anteil):
        ziel = unhx(sun)
        return [round(a + (z - a) * anteil) for a, z in zip(c, ziel)]
    def verlauf(name, *stopps, art='linearGradient', lage='x2="0" y2="1"'):
        return (f'<{art} id="{name}" {lage}>' + ''.join(
            f'<stop offset="{o}" stop-color="{c if isinstance(c, str) else hx(c)}" stop-opacity="{a}"/>'
            for o, c, a in stopps) + f'</{art}>')

    def tiefer(c):
        return heller(c, .22) if look.hell else [round(v * .80) for v in c]

    fest = 'gradientUnits="userSpaceOnUse"'
    defs = verlauf('s', *((n * .36, c, 1) for n, c in enumerate(sky)))
    defs += verlauf('g', (0, sun, .55 if look.hell else .42), (.35, sun, .14), (1, sun, 0),
                    art='radialGradient', lage=f'cx="1130" cy="430" r="620" {fest}')
    himmel = '<rect width="1600" height="1000" fill="url(#s)"/><rect width="1600" height="1000" fill="url(#g)"/>'
    sonne = f'<ellipse cx="1130" cy="430" rx="70" ry="77.8" fill="{sun}"/>'
    bild = ''
    if motiv in ('huegel', 'berge'):
        if motiv == 'huegel':
            d = ['M0 600C220 470 380 560 560 520S900 420 1100 530 1420 480 1600 540V1000H0Z',
                 'M0 700C260 590 420 700 680 640S1080 570 1260 660 1500 640 1600 610V1000H0Z',
                 'M0 790C200 740 480 800 740 750S1180 760 1600 730V1000H0Z',
                 'M0 880C360 820 640 910 960 860S1400 850 1600 880V1000H0Z']
            hoehen = (450, 590, 740, 850)
        else:
            wuerfel = random.Random(27)
            d, hoehen = [], (470, 600, 725, 840)
            for n, y in enumerate(hoehen):
                punkte = [y + wuerfel.uniform(-1, 1) * (120 - 18 * n) for _ in range(5)]
                rau = (62 - 9 * n)
                for _ in range(6):         # Grat Schritt für Schritt verfeinern
                    fein = []
                    for a, z in zip(punkte, punkte[1:]):
                        fein += [a, (a + z) / 2 + wuerfel.uniform(-rau, rau)]
                    punkte, rau = fein + [punkte[-1]], rau * .5
                w = 1600 / (len(punkte) - 1)
                d.append('M0 1000' + ''.join(f'L{m * w:.1f} {v:.1f}' for m, v in enumerate(punkte)) + 'V1000Z')
        for n, (c, y, weg) in enumerate(zip(hills, hoehen, d)):
            defs += verlauf(f'h{n}', (0, heller(c, licht - n * .05), 1), (.45, c, 1), (1, tiefer(c), 1),
                            lage=f'{fest} x1="1130" y1="{y}" x2="820" y2="{y + 330}"')
            bild += f'<path fill="url(#h{n})" d="{weg}"/>'
        bild = himmel + sonne + bild
    elif motiv == 'verlauf':
        akzent = hls(h, .80, .75) if look.hell else unhx(look.voll)
        grund = hls(h, .92, .5) if look.hell else hls(h, .13, look.s + .1)
        flecken = ((250, 150, 900, akzent, .75), (1450, 900, 950, akzent, .55), (1250, 120, 620, sun, .40),
                   (520, 960, 760, hls(h + 28, .84 if look.hell else .36, .5), .70))
        bild = f'<rect width="1600" height="1000" fill="{hx(grund)}"/>'
        for n, (x, y, r, c, a) in enumerate(flecken):
            defs += verlauf(f'f{n}', (0, c, a), (.5, c, a * .42), (1, c, 0),
                            art='radialGradient', lage=f'cx="{x}" cy="{y}" r="{r}" {fest}')
            bild += f'<rect width="1600" height="1000" fill="url(#f{n})"/>'
    else:                                  # bogen
        bild = himmel
        warm = unhx(sun) if look.hell else (214, 140, 132)
        stufen = [[round(a + (z - a) * t) for a, z in zip(hills[3], warm)] for t in (0, .10, .22, .38, .62, 1)]
        for n, c in enumerate(stufen):
            r = 900 - n * 138
            defs += verlauf(f'b{n}', (0, heller(c, .14), 1), (1, tiefer(c), 1),
                            lage=f'{fest} x1="1130" y1="{1000 - r}" x2="800" y2="1000"')
            bild += f'<ellipse cx="1130" cy="1010" rx="{r * .92:.0f}" ry="{r}" fill="url(#b{n})"/>'
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="3840" height="2160" viewBox="0 0 1600 1000" '
           f'preserveAspectRatio="none"><defs>{defs}</defs>{bild}</svg>')
    ld = GdkPixbuf.PixbufLoader.new_with_type('svg')
    ld.write(svg.encode())
    ld.close()
    ziel = DATA / f'{look.name}-{motiv}.png'
    ld.get_pixbuf().savev(str(ziel), 'png', [], [])
    return ziel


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


def put(backup, schema, key, value, path=None):
    """Setzt einen Wert und merkt sich den alten. Unbekannte Schlüssel werden übersprungen."""
    s = settings(schema, path)
    if not s or not s.props.settings_schema.has_key(key):
        return
    ident = f'{schema}|{path or ""}|{key}'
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


def waehle_bild(look, wunsch, erstes_mal):
    """Gibt das zu setzende Bild zurück, oder None, wenn das jetzige bleiben soll."""
    merker = DATA / 'motiv'
    s = settings('org.cinnamon.desktop.background')
    jetzt = Gio.File.new_for_uri(s.get_string('picture-uri')).get_path() or ''
    if not wunsch:
        p = Path(jetzt)
        eigenes = not erstes_mal and (p.parent not in (DATA, mein_loginordner()) or p.name.startswith(EIGENES))
        wunsch = 'behalten' if eigenes else merker.read_text() if merker.exists() else 'huegel'
    if wunsch == 'behalten':
        bild, aktiv = None, Path(jetzt)
    elif wunsch in MOTIVE:
        bild = aktiv = build_wallpaper(look, wunsch)
        merker.write_text(wunsch)
    else:
        bild = aktiv = Path(wunsch).expanduser().resolve()
    if aktiv.parent == mein_loginordner() and not aktiv.is_file():
        bild = aktiv = build_wallpaper(look, 'huegel')
    (DATA / 'login-bild').write_text(str(aktiv))
    lesbar = login_kopie(aktiv)
    return (lesbar, aktiv) if lesbar else (bild, aktiv)


def mein_loginordner():
    return LOGINBILDER / pwd.getpwuid(os.getuid()).pw_name


def login_kopie(bild):
    """Der Login darf nicht in den Benutzerordner schauen. Ist er eingerichtet, liegt das Bild deshalb dort als Kopie."""
    ordner = mein_loginordner()
    if not os.access(ordner, os.W_OK) or not bild.is_file() or bild.is_relative_to('/usr/share'):
        return None
    ziel = ordner / (bild.name if bild.parent == DATA else EIGENES + bild.name)
    for f in ordner.iterdir():
        if f != ziel:
            f.unlink()
    shutil.copyfile(bild, ziel)
    ziel.chmod(0o644)
    return ziel


def bild_setzen(b, bild):
    put(b, 'org.cinnamon.desktop.background', 'picture-uri', q(bild.as_uri()))
    put(b, 'org.cinnamon.desktop.background', 'picture-options', q('zoom'))
    # Ab Cinnamon 6.8 zählt diese Liste (ein Eintrag je Bildschirm)
    put(b, 'org.cinnamon.desktop.background', 'picture-uri-list',
        "[{'picture-uri': <%s>, 'picture-options': <'zoom'>, 'color-shading-type': <'solid'>, "
        "'primary-color': <'#000000'>, 'secondary-color': <'#000000'>}]" % q(bild.as_uri()))


ECKEN = HOME / '.config/cinnamon/spices/RoundedCorners@klangman/RoundedCorners@klangman.json'
ECKEN_WERTE = {'auto-include': True, 'corner-radius': 12, 'corners-top': True, 'corners-bottom': True,
               'disable-maximized': False}


def ecken():
    """Stimmt die Erweiterung "Rounded Corners" auf das Theme ab, falls sie installiert ist."""
    merker = DATA / 'ecken.json'
    try:
        d = json.loads(ECKEN.read_text())
    except (OSError, ValueError):
        return
    werte = {k: v for k, v in ECKEN_WERTE.items() if k in d}
    if merker.exists():      # nur beim ersten Mal, danach gilt, was dort eingestellt ist
        return
    merker.write_text(json.dumps({k: d[k]['value'] for k in werte}))
    for k, v in werte.items():
        d[k]['value'] = v
    ECKEN.write_text(json.dumps(d, indent=4, ensure_ascii=False))


def ecken_zurueck():
    merker = DATA / 'ecken.json'
    if not merker.exists() or not ECKEN.exists():
        return
    d = json.loads(ECKEN.read_text())
    for k, v in json.loads(merker.read_text()).items():
        if k in d and d[k]['value'] == ECKEN_WERTE[k]:
            d[k]['value'] = v
    ECKEN.write_text(json.dumps(d, indent=4, ensure_ascii=False))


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


def an(look, mode, wunsch):
    if not settings('org.cinnamon'):
        sys.exit('Das hier ist kein Cinnamon-Desktop. Nichts geändert.')
    missing = [p for p in PACKAGES if not installed(p)]
    if not Path('/usr/share/icons', ZEIGER).exists():
        missing.append('mint-cursor-themes')
    if installed('libreoffice-core') and not installed('libreoffice-style-sifr'):
        missing.append('libreoffice-style-sifr')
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
    bild, aktiv = waehle_bild(look, wunsch, erstes_mal)
    write_gtk3()
    write_gtk4(look)
    write_mozilla(look)
    write_libreoffice(look)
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
    ecken()
    if icons == look.name:
        menue_symbol(b, f'afloat-{look.menue}-symbolic')
    for k, v in (('desktop-effects', 'true'), ('desktop-effects-on-menus', 'true'), ('desktop-effects-on-dialogs', 'true'),
                 ('desktop-effects-map', q('traditional')), ('desktop-effects-close', q('traditional')),
                 ('desktop-effects-minimize', q('traditional')), ('desktop-effects-change-size', 'true'),
                 ('desktop-effects-workspace', 'true'), ('window-effect-speed', '0')):
        put(b, 'org.cinnamon', k, v)
    # Die Anordnung wird nur beim ersten Mal oder auf Wunsch angefasst
    put(b, 'org.gnome.Terminal.Legacy.Settings', 'theme-variant', q('light' if look.hell else 'dark'))
    res = applets(mode or 'mitte') if mode or erstes_mal else None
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
    for f in DATA.glob('*.png'):
        if f != aktiv:
            f.unlink()
    if laeuft('firefox', 'firefox-bin', 'thunderbird', 'thunderbird-bin'):
        print('Firefox und Thunderbird zeigen den neuen Look erst nach einem Neustart.')
    print('Fertig. Falls etwas noch alt aussieht: Strg+Alt+Esc lädt Cinnamon neu (unter Wayland neu anmelden).')
    print('Rückgängig: python3 afloat.py aus')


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
    ecken_zurueck()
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
            f.unlink()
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
    if als_root('_login', '--home', str(HOME), '--theme', aktiv.name):
        sys.exit(1)
    # Eigenes Hintergrundbild dort ablegen, wo der Login es lesen darf
    bild = login_kopie(Path((DATA / 'login-bild').read_text()))
    if bild:
        b = json.loads(BACKUP.read_text())
        bild_setzen(b, bild)
        sichern(b)
        Gio.Settings.sync()
    print('Jeder Benutzer mit Afloat sieht dort sein eigenes Hintergrundbild, sobald er ./install.sh ausgeführt hat.')


def login_aus():
    bild = Path((DATA / 'login-bild').read_text()) if (DATA / 'login-bild').exists() else None
    if bild and bild.is_file() and BACKUP.exists() and mein_loginordner() in \
            Path(Gio.File.new_for_uri(settings('org.cinnamon.desktop.background').get_string('picture-uri')).get_path() or '/').parents:
        b = json.loads(BACKUP.read_text())
        bild_setzen(b, bild)
        Gio.Settings.sync()
    sys.exit(als_root('_login-aus'))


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


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('was', choices=['an', 'aus', 'login', 'login-aus', '_login', '_login-aus'],
                   metavar='an|aus|login|login-aus')
    p.add_argument('--apps', choices=['mitte', 'links', 'alles-mitte'])
    p.add_argument('--modus', choices=['dunkel', 'hell'], default='dunkel')
    p.add_argument('--farbe', choices=list(FARBEN), default='blau')
    p.add_argument('--bild', help='huegel, berge, verlauf, bogen, behalten oder Pfad zu einem eigenen Bild')
    p.add_argument('--menue', choices=sorted(f.stem for f in (HERE / 'menue').glob('*.svg')))
    p.add_argument('--home', help=argparse.SUPPRESS)
    p.add_argument('--theme', help=argparse.SUPPRESS)
    a = p.parse_args()
    root = os.geteuid() == 0
    if a.was.startswith('_'):
        if not root:
            sys.exit('Bitte "login" ohne Unterstrich verwenden.')
        root_login(a.home, a.theme) if a.was == '_login' else root_login_aus()
        sys.exit()
    if root:
        sys.exit('Bitte ohne sudo starten.')
    if a.bild and a.bild not in (*MOTIVE, 'behalten') and not Path(a.bild).expanduser().is_file():
        sys.exit(f'Das Bild {a.bild} gibt es nicht. Motive: ' + ', '.join(MOTIVE) + '. Nichts geändert.')
    if a.was == 'an':
        an_sicher(Look(a.modus, a.farbe, menue_wahl(a.menue)), a.apps, a.bild)
    elif a.was == 'aus':
        aus()
    elif a.was == 'login':
        login()
    else:
        login_aus()
