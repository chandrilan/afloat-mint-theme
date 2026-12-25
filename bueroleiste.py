"""Registerleiste von LibreOffice mit beschrifteten Gruppen.

Aus der installierten Beschreibung entsteht eine eigene im Benutzerordner, so wie es auch
Extras > Anpassen macht. LibreOffice nimmt sie statt der mitgelieferten.
"""
import hashlib
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

VORLAGEN = Path('/usr/lib/libreoffice/share/config/soffice.cfg/modules')
KOPF = '<?xml version="1.0" encoding="UTF-8"?>\n<!-- Afloat {} -->\n'
APPS = ('swriter', 'scalc', 'simpress', 'sdraw')

# Abschnitt in der Vorlage: (Gruppe, deutsch, englisch). Gleiche Gruppen nebeneinander werden zusammengelegt.
TITEL = {
    'Clipboard': ('ablage', 'Zwischenablage', 'Clipboard'), 'Home-Style': ('ablage', 'Zwischenablage', 'Clipboard'),
    'Format': ('schrift', 'Schriftart', 'Font'), 'Paragraph': ('absatz', 'Absatz', 'Paragraph'),
    'Style3': ('vorlage', 'Formatvorlagen', 'Styles'), 'Home-Insert': ('einf', 'Einfügen', 'Insert'),
    'Home-View': ('ansicht', 'Ansicht', 'View'), 'New': ('neu', 'Neu', 'New'), 'Open': ('oeffnen', 'Öffnen', 'Open'),
    'Save': ('sichern', 'Speichern', 'Save'), 'Export': ('export', 'Exportieren', 'Export'), 'Print': ('druck', 'Drucken', 'Print'),
    'Property': ('eigen', 'Dokument', 'Document'), 'Pagebreak': ('umbruch', 'Seiten', 'Pages'), 'Table': ('tabelle', 'Tabelle', 'Table'),
    'Image': ('bild', 'Bilder', 'Images'), 'Bookmark': ('verweis', 'Links', 'Links'), 'Field': ('feld', 'Felder', 'Fields'),
    'DrawText': ('text', 'Text', 'Text'), 'Draw': ('zeichnen', 'Zeichnen', 'Drawing'), 'Symbol': ('symbol', 'Symbole', 'Symbols'),
    'Index': ('index', 'Verzeichnisse', 'Indexes'), 'Reference': ('fussnote', 'Fußnoten', 'Footnotes'),
    'Caption': ('beschr', 'Beschriftungen', 'Captions'), 'Bibliothek': ('literatur', 'Literatur', 'Bibliography'),
    'Language': ('sprache', 'Sprache', 'Language'), 'Annotation': ('komm', 'Kommentare', 'Comments'),
    'TrackChanges': ('aend', 'Änderungen', 'Changes'), 'Zoom': ('zoom', 'Maßstab', 'Zoom'), 'Visible': ('zeigen', 'Anzeigen', 'Show'),
    'View-View': ('ansicht', 'Ansicht', 'Views'), 'Macro': ('makro', 'Makros', 'Macros'), 'MailMerge': ('serie', 'Seriendruck', 'Mail Merge'),
    'Arrange': ('anordnen', 'Anordnen', 'Arrange'), 'Wrap': ('umlauf', 'Umlauf', 'Wrap'), 'Anchor': ('anker', 'Anker', 'Anchor'),
    'ObjectAlign': ('ausr', 'Ausrichten', 'Align'), 'Merge': ('verb', 'Zellen', 'Cells'), 'Number': ('zahl', 'Zahl', 'Number'),
    'Alignment': ('ausr', 'Ausrichtung', 'Alignment'), 'Cell': ('zelle', 'Zellen', 'Cells'), 'Chart': ('dia', 'Diagramme', 'Charts'),
    'Home-Style2': ('zvorl', 'Zellvorlagen', 'Cell Styles'), 'Condition': ('format', 'Formatierung', 'Formatting'),
    'Align': ('ausr', 'Ausrichtung', 'Alignment'), 'Find': ('suche', 'Bearbeiten', 'Editing'), 'Function': ('funk', 'Funktionen', 'Functions'),
    'Slide': ('folie', 'Folien', 'Slides'), 'Slideshow': ('praes', 'Präsentation', 'Slide Show'), 'Media': ('medien', 'Medien', 'Media'),
    'Hyperlink': ('verweis', 'Links', 'Links'), 'DrawSection': ('zeichnen', 'Zeichnen', 'Drawing'), 'DrawColor': ('farbe', 'Farben', 'Colors'),
    'Fontwork': ('fontw', 'Fontwork', 'Fontwork'), 'FontWork': ('fontw', 'Fontwork', 'Fontwork'), 'Group': ('grupp', 'Gruppieren', 'Group'),
    'Sort': ('sort', 'Sortieren', 'Sort'), 'Filter': ('filter', 'Filtern', 'Filter'), 'Source': ('quelle', 'Datenquellen', 'Data Sources'),
    'PivotTable': ('pivot', 'Pivot', 'Pivot'), 'Calculate': ('rechnen', 'Berechnen', 'Calculate'), 'Trace': ('spur', 'Detektiv', 'Detective'),
    'Document': ('dok', 'Dokument', 'Document'), 'Split': ('fixieren', 'Fixieren', 'Freeze'), 'FormatLineArea': ('linie', 'Linie und Fläche', 'Line and Area'),
    'MasterSlide': ('master', 'Master', 'Master'), 'PageFormat': ('seite', 'Seite', 'Page'), 'ShowPage': ('seitez', 'Seiten', 'Pages'),
    'Crop': ('schnitt', 'Zuschneiden', 'Crop'), 'ColorSettings': ('bildf', 'Bildfarben', 'Image Colors'), 'Transform': ('dreh', 'Umwandeln', 'Transform'),
}


def eigenschaften(o, **werte):
    for k, v in werte.items():
        ET.SubElement(o, 'property', name=k.replace('_', '-')).text = v


def objekt(klasse, ident, **werte):
    o = ET.Element('object', {'class': klasse, 'id': ident})
    eigenschaften(o, visible='True', can_focus='False', **werte)
    return o


def haengen(eltern, kind, expand='False'):
    c = ET.SubElement(eltern, 'child')
    c.append(kind)
    ET.SubElement(c, 'packing')
    eigenschaften(c[-1], expand=expand, fill='True', position=str(len(eltern.findall('child')) - 1))


def titel(ident):
    m = re.fullmatch(r'(\w+)-Section-([A-Za-z]+)(\d*)', ident or '')
    if not m:
        return None
    reiter, name, zahl = m.groups()
    return next((TITEL[k] for k in (f'{reiter}-{name}{zahl}', name + zahl, f'{reiter}-{name}', name) if k in TITEL), None)


def kinder(o):
    return [c for c in o.findall('child') if c.find('object') is not None]


def beschriften(reiter, deutsch, n):
    """Legt gleiche Nachbarn zusammen und setzt unter jede Gruppe ihren Namen."""
    gruppen, letzte = [], None
    for c in kinder(reiter):
        t = titel(c.find('object').get('id'))
        if t and letzte and letzte[0] == t[0]:
            letzte[2].append(c)
        else:
            letzte = (t[0], t, [c]) if t else (None, None, [c])
            gruppen.append(letzte)
    for o in (o for c in kinder(reiter) for o in c.iter('object') if o.get('class') == 'GtkBox'):
        for e in o.findall('property'):
            if e.get('name') == 'halign' and e.text == 'end':      # sonst klafft in der Gruppe eine Lücke
                e.text = 'start'
    for _, t, teile in gruppen:
        ziel = teile[0].find('object')
        for e in ziel.findall('property'):
            if e.get('name') == 'valign':
                e.text = 'fill'
        inhalt, striche = [], []
        for nr, c in enumerate(teile):
            for k in kinder(c.find('object')):
                ist_strich = k.find('object').get('class') == 'GtkSeparator'
                if ist_strich and not inhalt:
                    striche.append(k)
                elif not (ist_strich and nr):
                    inhalt.append(k)
        nachher = [inhalt.pop()] if inhalt and inhalt[-1].find('object').get('class') == 'GtkSeparator' else []
        for k in list(ziel.findall('child')):
            ziel.remove(k)
        for c in teile[1:]:
            reiter.remove(c)
        n[0] += 1
        reihe = objekt('GtkBox', f'afloatReihe{n[0]}', valign='center', spacing='3')
        for k in inhalt:
            haengen(reihe, k.find('object'))
        spalte = objekt('GtkBox', f'afloatGruppe{n[0]}', orientation='vertical', valign='fill', spacing='2', margin_start='4', margin_end='4')
        haengen(spalte, reihe, 'True')
        name = objekt('GtkLabel', f'afloatName{n[0]}', halign='center', label=(t[1] if deutsch else t[2]) if t else ' ')
        attribute = ET.SubElement(name, 'attributes')
        ET.SubElement(attribute, 'attribute', name='scale', value='0.85')
        haengen(spalte, name)
        for k in striche[:1]:
            haengen(ziel, k.find('object'))
        haengen(ziel, spalte)
        for k in nachher:
            haengen(ziel, k.find('object'))


def leiste(ident, befehl, klasse='GtkToolButton', stil='both-horiz', groesse='2'):
    o = objekt('sfxlo-NotebookbarToolBox', ident, toolbar_style=stil, show_arrow='False', icon_size=groesse)
    ET.SubElement(o, 'child').append(objekt(klasse, ident + 'Knopf', action_name=befehl, use_underline='True'))
    return o


def calc_start(start):
    """Start in Calc: Umbrechen und Verbinden beschriftet bei der Ausrichtung, Formatierung vor den Zellen."""
    teile = {c.find('object').get('id'): c for c in kinder(start)}
    noetig = ('Home-Section-Align1', 'Home-Section-Cell', 'Home-Section-Cell1', 'Home-Section-Condition')
    if any(k not in teile for k in noetig):
        return      # andere LibreOffice-Fassung, dann bleibt die Reihenfolge der Vorlage
    for o in start.iter('object'):
        for c in kinder(o):
            if c.find('object').get('id') == 'Home-WrapText':
                o.remove(c)
    start.remove(teile['Home-Section-Cell'])
    spalte = objekt('GtkBox', 'afloatText', orientation='vertical', valign='center')
    haengen(spalte, leiste('afloatUmbruch', '.uno:WrapText'))
    haengen(spalte, leiste('afloatVerbinden', '.uno:ToggleMergeCells'))
    haengen(teile['Home-Section-Align1'].find('object'), spalte)
    bedingt = teile['Home-Section-Condition']
    haengen(bedingt.find('object'), leiste('afloatTabelle', '.uno:AutoFormat', stil='both', groesse='3'))
    # Zellen hinter die Formatierung
    zellen = teile['Home-Section-Cell1']
    start.remove(zellen)
    start.insert(list(start).index(bedingt) + 1, zellen)
    strich = ET.Element('child')
    strich.append(objekt('GtkSeparator', 'afloatStrichZellen', orientation='vertical'))
    zellen.find('object').insert(next(i for i, k in enumerate(zellen.find('object')) if k.tag == 'child'), strich)


def suchen(start, deutsch):
    """Gruppe Bearbeiten: Suchen, Ersetzen, Alles auswählen gibt es sonst nur im Menü."""
    box = objekt('VclOptionalBox', 'Home-Section-AfloatEdit', valign='fill')
    stil = ET.SubElement(box, 'style')
    ET.SubElement(stil, 'class', name='priority-3')
    haengen(box, objekt('GtkSeparator', 'afloatStrich', orientation='vertical'))
    spalte = objekt('GtkBox', 'afloatSuche', orientation='vertical', valign='center')
    for n, befehl in enumerate(('.uno:SearchDialog', '.uno:SelectAll')):
        haengen(spalte, leiste(f'afloatZeile{n}', befehl))
    aussen = objekt('GtkBox', 'afloatSucheAussen', orientation='vertical', valign='fill', spacing='2')
    haengen(aussen, spalte, 'True')
    name = objekt('GtkLabel', 'afloatSucheName', halign='center', label='Bearbeiten' if deutsch else 'Editing')
    attribute = ET.SubElement(name, 'attributes')
    ET.SubElement(attribute, 'attribute', name='scale', value='0.85')
    haengen(aussen, name)
    haengen(box, aussen)
    haengen(start, box)


def bauen(quelle, deutsch):
    baum = ET.parse(quelle)
    n = [0]
    # Schreibrichtung braucht nur, wer auch von rechts nach links schreibt. Unter Format > Absatz bleibt sie erreichbar.
    if not os.environ.get('LANG', '').startswith(('ar', 'fa', 'he', 'ur', 'yi')):
        for o in baum.getroot().iter('object'):
            p = {e.get('name'): e for e in o.findall('property')}
            if 'action-name' in p and p['action-name'].text in ('.uno:ParaLeftToRight', '.uno:ParaRightToLeft') and 'visible' in p:
                p['visible'].text = 'False'
    for o in baum.getroot().iter('object'):
        if o.get('class') == 'sfxlo-PriorityMergedHBox' and any(titel(c.find('object').get('id')) for c in kinder(o)):
            ident = [c.find('object').get('id') for c in kinder(o)]
            if o.get('id') == 'Home' and 'Home-Section-Number' in ident:
                calc_start(o)
            beschriften(o, deutsch, n)
            if o.get('id') == 'Home' and 'Home-Section-Find' not in ident:
                suchen(o, deutsch)
    text = ET.tostring(baum.getroot(), encoding='unicode')
    return KOPF.format(hashlib.sha256(text.encode()).hexdigest()) + text


def unveraendert(datei):
    """Von uns und seither nicht über Extras > Anpassen geändert?"""
    text = datei.read_text()
    kopf = KOPF.format('0' * 64)
    rest = text[len(kopf):]
    return text[:len(kopf)] == KOPF.format(hashlib.sha256(rest.encode()).hexdigest())


def ziel(ort, app):
    return ort / f'config/soffice.cfg/modules/{app}/ui/notebookbar.ui'


def anlegen(ort, deutsch):
    for app in APPS:
        q, z = VORLAGEN / app / 'ui/notebookbar.ui', ziel(ort, app)
        if q.exists() and (not z.exists() or unveraendert(z)):
            try:
                neu = bauen(q, deutsch)
            except Exception:
                z.unlink(missing_ok=True)      # lieber die mitgelieferte Leiste als eine veraltete
                raise
            z.parent.mkdir(parents=True, exist_ok=True)
            z.write_text(neu)


def entfernen(ort):
    for app in APPS:
        z = ziel(ort, app)
        if z.exists() and unveraendert(z):
            z.unlink()
            for d in list(z.parents)[:5]:
                if d == ort or any(d.iterdir()):
                    break
                d.rmdir()
