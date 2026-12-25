"""Hintergrundbilder von Afloat. Alles wird in der gewählten Farbe gezeichnet, es liegen keine Fotos bei."""
import colorsys, math, random


def hls(h, l, s):
    return tuple(round(c * 255) for c in colorsys.hls_to_rgb((h % 360) / 360, max(0, min(1, l)), max(0, min(1, s))))


def hx(c):
    return '#%02x%02x%02x' % tuple(c)


def unhx(v):
    return tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))


def misch(a, b, t):
    return [round(x + (y - x) * t) for x, y in zip(a, b)]


FEST = 'gradientUnits="userSpaceOnUse"'
B, H = 1600, 1000      # wird auf 16:9 gestreckt, Kreise sind deshalb als leicht schmale Ellipsen angelegt


class Maler:
    def __init__(self, look):
        self.h, self.hell, self.look = look.h, look.hell, look
        h = self.h
        if look.hell:
            self.himmel = [hls(h, .84, .45), hls(h + 8, .92, .5), (250, 222, 200)]
            self.ebenen = [hls(h, l, s) for l, s in ((.80, .36), (.71, .34), (.62, .32), (.54, .30))]
            self.sonne = unhx('#fffaf0')
        else:
            k = .37 if look.farbe == 'blau' else .28
            self.himmel = [hls(h, .16, k), hls(h, .38, k * .8), (224, 165, 143)]
            self.ebenen = [hls(h, l, k * f) for l, f in ((.44, .65), (.31, .85), (.255, .95), (.22, 1))]
            self.sonne = unhx('#f6d2b0')
        self.nacht = hls(h, .93, .5) if look.hell else hls(h, .11, look.s + .12)
        self.akzent = hls(h, .78, .7) if look.hell else unhx(look.voll)
        self.zahl, self.defs, self.bild = 0, '', ''

    # ---------- Werkzeug
    def verlauf(self, *stopps, art='linearGradient', lage='x2="0" y2="1"'):
        self.zahl += 1
        self.defs += (f'<{art} id="v{self.zahl}" {lage}>' + ''.join(
            f'<stop offset="{o}" stop-color="{hx(c)}" stop-opacity="{a}"/>' for o, c, a in stopps) + f'</{art}>')
        return f'url(#v{self.zahl})'

    def pfad(self, d, fill, mehr=''):
        self.bild += f'<path d="{d}" fill="{fill if isinstance(fill, str) else hx(fill)}" {mehr}/>'

    def flaeche(self, fill):
        self.pfad(f'M0 0H{B}V{H}H0Z', fill)

    def kreis(self, x, y, r, fill, mehr=''):
        self.bild += (f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r * .9:.1f}" ry="{r:.1f}" '
                      f'fill="{fill if isinstance(fill, str) else hx(fill)}" {mehr}/>')

    def schein(self, x, y, r, c, a):
        self.flaeche(self.verlauf((0, c, a), (.4, c, a * .4), (1, c, 0), art='radialGradient',
                                  lage=f'cx="{x}" cy="{y}" r="{r}" {FEST}'))

    def heller(self, c, t):
        return misch(c, self.sonne, t)

    def tiefer(self, c):
        return self.heller(c, .22) if self.hell else [round(v * .80) for v in c]

    def abendhimmel(self, x=1130, y=430):
        self.flaeche(self.verlauf(*((n * .36, c, 1) for n, c in enumerate(self.himmel))))
        self.schein(x, y, 620, self.sonne, .55 if self.hell else .42)

    def huegel(self, d, n, y):
        c = self.ebenen[n]
        t = (.45 if self.hell else .20) - n * .05
        self.pfad(d, self.verlauf((0, self.heller(c, t), 1), (.45, c, 1), (1, self.tiefer(c), 1),
                                  lage=f'{FEST} x1="1130" y1="{y}" x2="820" y2="{y + 330}"'))

    def sterne(self, samen, bis=620, zahl=150):
        w = random.Random(samen)
        c = hls(self.h, .70, .5) if self.hell else (255, 255, 255)
        for _ in range(zahl):
            y = w.uniform(0, 1) ** 1.3 * bis
            self.kreis(w.uniform(0, B), y, w.uniform(.5, 1.5), c, f'opacity="{w.uniform(.2, .85) * (1 - y / bis * .7):.2f}"')

    @staticmethod
    def grat(w, y, hub, rau, stufen=6, punkte=5):
        p = [y + w.uniform(-1, 1) * hub for _ in range(punkte)]
        for _ in range(stufen):         # Grat Schritt für Schritt verfeinern
            fein = []
            for a, z in zip(p, p[1:]):
                fein += [a, (a + z) / 2 + w.uniform(-rau, rau)]
            p, rau = fein + [p[-1]], rau * .5
        return [(m * B / (len(p) - 1), v) for m, v in enumerate(p)]

    @staticmethod
    def zug(punkte):
        return ''.join(f'L{x:.1f} {y:.1f}' for x, y in punkte)

    # ---------- Motive
    def m_huegel(self):
        self.abendhimmel()
        self.kreis(1130, 430, 77.8, self.sonne)
        for n, (y, d) in enumerate((
                (450, 'M0 600C220 470 380 560 560 520S900 420 1100 530 1420 480 1600 540V1000H0Z'),
                (590, 'M0 700C260 590 420 700 680 640S1080 570 1260 660 1500 640 1600 610V1000H0Z'),
                (740, 'M0 790C200 740 480 800 740 750S1180 760 1600 730V1000H0Z'),
                (850, 'M0 880C360 820 640 910 960 860S1400 850 1600 880V1000H0Z'))):
            self.huegel(d, n, y)

    def m_berge(self):
        self.abendhimmel()
        self.kreis(1130, 430, 77.8, self.sonne)
        w = random.Random(27)
        for n, y in enumerate((470, 600, 725, 840)):
            self.huegel(f'M0 {H}' + self.zug(self.grat(w, y, 120 - 18 * n, 62 - 9 * n)) + f'V{H}Z', n, y)

    def m_verlauf(self):
        h = self.h
        self.flaeche(hx(hls(h, .92, .5) if self.hell else hls(h, .13, self.look.s + .1)))
        a = hls(h, .80, .75) if self.hell else self.akzent
        for x, y, r, c, t in ((250, 150, 900, a, .75), (1450, 900, 950, a, .55), (1250, 120, 620, self.sonne, .40),
                              (520, 960, 760, hls(h + 28, .84 if self.hell else .36, .5), .70)):
            self.schein(x, y, r, c, t)

    def m_bogen(self):
        self.abendhimmel()
        warm = self.sonne if self.hell else (214, 140, 132)
        for n, t in enumerate((0, .10, .22, .38, .62, 1)):
            c, r = misch(self.ebenen[3], warm, t), 900 - n * 138
            self.kreis(1130, 1010, r, self.verlauf((0, self.heller(c, .14), 1), (1, self.tiefer(c), 1),
                                                   lage=f'{FEST} x1="1130" y1="{1000 - r}" x2="800" y2="1000"'))

    def m_see(self):
        ufer = 600
        self.abendhimmel(980, 440)
        self.kreis(980, 420, 62, self.sonne)
        w = random.Random(8)
        ketten = [self.grat(w, y, h, r) for y, h, r in ((500, 70, 60), (560, 34, 34))]
        for n, k in enumerate(ketten):
            c = self.ebenen[n]
            self.pfad(f'M0 {ufer}' + self.zug([(x, min(y, ufer)) for x, y in k]) + f'V{ufer}Z',
                      self.verlauf((0, self.heller(c, .25), 1), (1, self.heller(c, .08), 1)))
        oben, unten = self.himmel[2], self.ebenen[2 if self.hell else 3]
        self.pfad(f'M0 {ufer}H{B}V{H}H0Z', self.verlauf((0, misch(oben, self.ebenen[1], .35), 1),
                                                      (.35, misch(self.himmel[1], unten, .4), 1), (1, unten, 1)))
        for n, k in enumerate(ketten):      # Spiegelbild
            c = self.ebenen[n]
            self.pfad(f'M0 {ufer}' + self.zug([(x, ufer + max(0, ufer - y) * .9) for x, y in k]) + f'V{ufer}Z',
                      self.verlauf((0, c, .75), (1, c, .15)))
        for n in range(26):
            y = ufer + 8 + n * n * .56
            b = (18 + n * 5.5) * w.uniform(.5, 1.25)
            x = 980 + w.uniform(-1, 1) * (8 + n * 1.6)
            self.bild += (f'<rect x="{x - b:.1f}" y="{y:.1f}" width="{2 * b:.1f}" height="{2 + n * .16:.1f}" rx="2" '
                          f'fill="{hx(self.sonne)}" opacity="{.75 - n * .025:.2f}"/>')

    def m_wald(self):
        self.abendhimmel(700, 380)
        self.kreis(700, 360, 60, self.sonne)
        w = random.Random(12)
        dunst = self.heller(self.himmel[1], .45)
        for n, (y, gross) in enumerate(((520, 90), (630, 135), (760, 190), (910, 270))):
            d, x = '', -40

            def boden_bei(x):
                return y + 46 * math.sin(x / 260 + n * 1.9)

            d += f'M-60 {H}' + self.zug([(v, boden_bei(v) - gross * .30) for v in range(-60, B + 80, 20)]) + f'V{H}Z'
            while x < B + 60:
                hoch = gross * w.uniform(.62, 1.12)
                breit = hoch * .36
                boden = boden_bei(x) + w.uniform(-4, 8)
                rechts = []
                for s in range(1, 6):      # Äste: nach unten breiter, mit kleinen Absätzen
                    yy, bb = boden - hoch * (1 - s / 5), breit / 2 * s / 5
                    rechts += [(bb, yy), (bb * .55, yy - hoch * .012)]
                punkte = [(x - dx, yy) for dx, yy in reversed(rechts)] + [(x, boden - hoch)] + [(x + dx, yy) for dx, yy in rechts]
                d += 'M' + self.zug(punkte)[1:] + 'Z'
                x += breit * w.uniform(.42, .95)
            c = misch(self.ebenen[n], self.heller(self.himmel[1], .3), .38 - n * .12)
            self.pfad(d, self.verlauf((0, c, 1), (.40, c, 1), (1, misch(c, dunst, .55 - n * .08), 1),
                                      lage=f'{FEST} x1="0" y1="{y - gross}" x2="0" y2="{y + 210}"'))

    def m_polarlicht(self):
        h = self.h
        if self.hell:
            self.flaeche(self.verlauf((0, hls(h, .86, .5), 1), (.7, hls(h + 10, .95, .6), 1), (1, hls(h + 20, .93, .5), 1)))
        else:
            self.flaeche(self.verlauf((0, hls(h, .07, .45), 1), (.7, hls(h, .17, .40), 1), (1, hls(h, .24, .35), 1)))
            self.sterne(5)
        farben = [hls(h + d, .72 if self.hell else .58, .65) for d in (-48, 0, 42)]
        for n, c in enumerate(farben):
            for i in range(120):
                t = i / 119
                x = -80 + 1760 * t
                y = 560 - 90 * n + 95 * math.sin(t * 5.2 + n * 2.1) + 34 * math.sin(t * 13 + n)
                hoch = 330 + 90 * math.sin(t * 7 + n * 1.3) + 50 * math.sin(t * 23 + n)
                a = (.10 + .10 * math.sin(t * 9 + n * 2) ** 2) * (1.1 if self.hell else 1)
                self.pfad(f'M{x - 24:.0f} {y - hoch:.0f}H{x + 24:.0f}V{y:.0f}H{x - 24:.0f}Z',
                          self.verlauf((0, c, 0), (.72, c, round(a, 3)), (.94, self.heller(c, .3), round(a * 1.5, 3)), (1, c, 0)))
        w = random.Random(31)
        for n, y in ((1, 760), (3, 860)):
            c = self.ebenen[n] if self.hell else hls(h, .16 - .025 * n, .35)
            self.pfad(f'M0 {H}' + self.zug(self.grat(w, y, 60, 46 - 8 * n)) + f'V{H}Z', self.verlauf((0, c, 1), (1, self.tiefer(c), 1)))

    def m_duenen(self):
        self.abendhimmel(420, 330)
        self.kreis(420, 320, 66, self.sonne)
        warm = (248, 214, 190) if self.hell else (206, 138, 122)
        for n, (y, x) in enumerate(((560, 1050), (660, 420), (780, 1180), (900, 640))):
            c = misch(self.ebenen[n], warm, .50 - n * .10)
            licht = self.heller(c, .30)
            schatten = misch(self.ebenen[n], c, .35) if self.hell else [round(v * .74) for v in misch(self.ebenen[n], c, .3)]
            self.pfad(f'M0 {y + 60}C{x * .35:.0f} {y + 40} {x * .7:.0f} {y - 60} {x} {y - 90}'
                      f'S{x + (B - x) * .6:.0f} {y + 50} {B} {y + 20}V{H}H0Z',
                      self.verlauf((0, licht, 1), (1, c, 1), lage=f'{FEST} x1="0" y1="{y - 90}" x2="0" y2="{y + 260}"'))
            self.pfad(f'M{x} {y - 90}C{x + 60} {y - 10} {x - 120} {y + 70} {x - 40} {y + 170}S{x + 120} {y + 330} {x + 60} {H}'
                      f'H{B}V{y + 20}C{x + (B - x) * .6:.0f} {y + 50} {x + (B - x) * .3:.0f} {y - 60} {x} {y - 90}Z',
                      self.verlauf((0, schatten, 1), (1, misch(schatten, c, .6), 1), lage=f'{FEST} x1="0" y1="{y - 90}" x2="0" y2="{y + 300}"'))

    def m_wellen(self):
        h = self.h
        oben = hls(h, .95, .6) if self.hell else hls(h, .10, self.look.s + .15)
        self.flaeche(hx(oben))
        ziel = hls(h + 34, .72, .62) if self.hell else hls(h + 34, .50, .52)
        anzahl = 13
        for n in range(anzahl):
            t = n / (anzahl - 1)
            pkt = [(x, 90 + 900 * t ** 1.05 + (190 - 90 * t) * math.sin(x / 330 + t * 2.6) * (.55 + .45 * math.sin(x / 900 + 1))
                    + 46 * math.sin(x / 170 + t * 5)) for x in range(-20, B + 41, 20)]
            c = misch(misch(oben, self.akzent, min(1, t * 1.5)), ziel, max(0, t * 1.5 - .5))
            self.pfad(f'M-20 {H}' + self.zug(pkt) + f'V{H}Z',
                      self.verlauf((0, self.heller(c, .26), 1), (.45, c, 1), (1, misch(c, oben, .35), 1),
                                   lage=f'{FEST} x1="{B * (.75 - .4 * t):.0f}" y1="{100 + 760 * t:.0f}" x2="{B * (.55 - .4 * t):.0f}" y2="{480 + 760 * t:.0f}"'))

    def m_papier(self):
        h = self.h
        w = random.Random(4)
        lagen = 7
        a, z = (hls(h, .95, .5), hls(h, .66, .55)) if self.hell else (hls(h, .30, .42), hls(h, .09, .40))
        self.flaeche(hx(self.heller(a, .5) if self.hell else self.heller(self.akzent, .25)))
        phasen = [(w.uniform(0, 6.28), w.uniform(0, 6.28)) for _ in range(lagen)]
        for n in range(lagen):      # Papierlagen mit immer größerem Ausschnitt
            c, r = misch(a, z, n / (lagen - 1)), 190 + n * 125
            p, q = phasen[n]
            pkt = []
            for i in range(121):
                g = i / 120 * math.tau
                rr = r * (1 + .10 * math.sin(3 * g + p) + .06 * math.sin(5 * g + q))
                pkt.append((1010 + rr * 1.15 * math.cos(g), 470 + rr * .86 * math.sin(g)))
            rand = f'M-50 -50H{B + 50}V{H + 50}H-50Z'
            for s, o in ((16, .05), (11, .06), (7, .07), (3, .08)):
                loch = [(x + s * .3, y + s) for x, y in pkt]
                self.pfad(rand + 'M' + self.zug(loch)[1:] + 'Z', '#000000', f'fill-rule="evenodd" opacity="{o if self.hell else o * 2}"')
            self.pfad(rand + 'M' + self.zug(pkt)[1:] + 'Z', c, 'fill-rule="evenodd"')

    def m_horizont(self):
        h = self.h
        self.flaeche(self.verlauf((0, hls(h, .90, .5), 1), (1, hls(h, .97, .5), 1)) if self.hell else
                     self.verlauf((0, hls(h, .035, .5), 1), (1, hls(h, .10, .45), 1)))
        self.sterne(9, 760, 90 if self.hell else 260)
        licht = hls(h, .80, .85) if self.hell else self.heller(hls(h, .62, .8), .15)
        x, y, r = 800, 2250, 1560
        for dr, a in ((230, .16), (150, .20), (80, .30), (34, .45)):
            self.kreis(x, y, r + dr, self.verlauf((r / (r + dr) - .004, licht, a), (1, licht, 0), art='radialGradient', lage=''))
        self.kreis(x, y, r + 3, misch(licht, (255, 255, 255), .7))
        fuss = (hls(h, .88, .5), hls(h, .70, .45)) if self.hell else (hls(h, .20, .5), hls(h, .05, .4))
        self.kreis(x, y, r, self.verlauf((0, fuss[0], 1), (.22, fuss[1], 1), lage=f'{FEST} x1="0" y1="690" x2="0" y2="2000"'))
        self.schein(1180, 760, 420, self.sonne, .55)


MOTIVE = ('huegel', 'berge', 'verlauf', 'bogen', 'see', 'wald', 'polarlicht', 'duenen', 'wellen', 'papier', 'horizont')


def zeichnen(look, motiv, ziel, breite=3840, hoehe=2160):
    import gi
    gi.require_version('GdkPixbuf', '2.0')
    from gi.repository import GdkPixbuf
    m = Maler(look)
    getattr(m, 'm_' + motiv)()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{breite}" height="{hoehe}" viewBox="0 0 {B} {H}" '
           f'preserveAspectRatio="none"><defs>{m.defs}</defs>{m.bild}</svg>')
    ld = GdkPixbuf.PixbufLoader.new_with_type('svg')
    ld.write(svg.encode())
    ld.close()
    ld.get_pixbuf().savev(str(ziel), 'png', [], [])
