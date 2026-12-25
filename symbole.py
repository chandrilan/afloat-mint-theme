"""Ruhiger Symbolsatz für LibreOffice, erzeugt aus dem mitgelieferten Satz Colibre (CC0).

Eine neutrale Linienfarbe und ein Blau. Andere Farben bleiben nur, wo sie etwas bedeuten (Markieren, Schriftfarbe, Löschen).
"""
import colorsys, re, zipfile
from pathlib import Path
from bilder import hls, hx, misch, unhx

ORDNER = Path('/usr/lib/libreoffice/share/config')
# LibreOffice zeichnet um ein halbes Pixel versetzt, dünne Linien verschwimmen dadurch über zwei Pixel
INHALT = re.compile(rb'(<svg[^>]*viewBox="0 0 (?:16|24|32) (?:16|24|32)"[^>]*>)(.*)</svg>', re.S)
VERSATZ = rb'\1<g transform="translate(-.5 -.5)">\2</g></svg>'
FARBE = re.compile(rb'#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b')


def quelle(look):
    return ORDNER / ('images_colibre_svg.zip' if look.hell else 'images_colibre_dark_svg.zip')


def erzeugen(look, ziel):
    if look.hell:
        dunkel, hell = hls(look.h, .30, .16), (255, 255, 255)
    else:
        dunkel, hell = unhx(look.css['@bg3']), hls(look.h, .80, .22)
    akzent = colorsys.rgb_to_hls(*(v / 255 for v in unhx(look.linie)))
    fertig = {}

    def neu(m):
        v = m[0]
        if v in fertig:
            return fertig[v]
        t = v.decode()
        c = unhx(t if len(t) == 7 else '#' + ''.join(z * 2 for z in t[1:]))
        h, l, s = colorsys.rgb_to_hls(*(x / 255 for x in c))
        if max(c) - min(c) <= 16:                 # Grau: Linien und Flächen
            c = misch(dunkel, hell, max(0, min(1, (l - .22) / .74)))
        elif 180 <= h * 360 <= 320:               # Blau und Lila werden ein Akzent
            c = hls(akzent[0] * 360, akzent[1] + (l - .46) * .45, akzent[2])
        else:                                     # Farben mit Bedeutung, etwas zurückgenommen
            c = hls(h * 360, l, s * .82)
        fertig[v] = hx(c).encode()
        return fertig[v]

    ziel.parent.mkdir(parents=True, exist_ok=True)
    neben = ziel.with_suffix('.neu')
    with zipfile.ZipFile(quelle(look)) as alt, zipfile.ZipFile(neben, 'w', zipfile.ZIP_DEFLATED, compresslevel=3) as zip_neu:
        for name in alt.namelist():
            inhalt = alt.read(name)
            if name.endswith('.svg'):
                inhalt = INHALT.sub(VERSATZ, FARBE.sub(neu, inhalt))
            zip_neu.writestr(name, inhalt)
    neben.replace(ziel)
