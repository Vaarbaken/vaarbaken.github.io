"""Maakt de twee handleidingen voor de site uit de bronnen van de app.
  python handleidingen.py <map met de bronnen van de app>"""
import base64, html, os, re, sys
bron = sys.argv[1]; uit = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'website')
lees = lambda p: open(os.path.join(bron, p), encoding='utf8').read()
versie = re.search(r'versionName = "(.*?)"', lees('app/build.gradle.kts'))[1]
WIND = ('<div class="let"><strong>De verwachte wind is aan de kust vaak te laag.</strong> Bij metingen rond de jaarwisseling waaide het daar tot bijna 6 m/s harder dan Vaarbaken verwachtte. '
        'Dat kan twee windkrachten schelen. Gebruik deze wind aan zee en op het wad niet om te bepalen of je uitvaart. Luister naar het weerbericht op de marifoon.</div>')
# Nog niet in de tekst van de app zelf; zodra die er daar in staan, vallen ze hier vanzelf weg.
EXTRA = {'Wind': '''Het KNMI waarschuwt de scheepvaart vanaf windkracht 6. Geldt er een waarschuwing waar je vaart, dan staat die in een gekleurde balk op de kaart. Tik erop voor de tekst van het KNMI. Bij een route zie je ook de waarschuwingen voor gebieden verderop.
Dit geldt voor de kust, de Waddenzee, het IJsselmeer, het Markermeer en de Zeeuwse wateren. Voor rivieren, kanalen, de Randmeren en de Friese meren waarschuwt het KNMI niet.
Staat er **Waarschuwingen onbekend**, dan is er al meer dan twee uur niets gecontroleerd. Luister dan naar de marifoon. Er klinkt geen alarm.''',
 'Je tochten': '''Een tocht varen: tik hem aan en tik op **Vaar deze tocht**. Ben je meer dan 3 km weg, dan staat er **Vaar naar het begin**. Open de tocht daar opnieuw. Staat er **Wacht op GPS**, dan weet Vaarbaken nog niet waar je bent.'''}
STIJL = ''':root{color-scheme:light;--navy:#0b3c5d;--water:#cfe6f4;--ink:#13242e;--zacht:#48606e;--roze:#c2185b}*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:#fff;color:var(--ink);font:18px/1.6 "Segoe UI",Roboto,system-ui,sans-serif}header{background:var(--navy);color:#fff;padding:0 max(5vw,18px) 34px}header div,main{max-width:900px;margin:auto}
header a{color:#fff;text-decoration:none;display:inline-flex;align-items:center;gap:10px;min-height:70px;font-size:21px;font-weight:700}header p a{display:inline;min-height:0;font:inherit;text-decoration:underline}
h1{font-size:clamp(32px,5vw,44px);line-height:1.1;margin:10px 0}header p{color:#dcebf5;margin:0;font-size:19px}main{padding:30px max(5vw,18px) 80px}
h2{font-size:clamp(25px,4vw,32px);line-height:1.15;color:var(--navy);margin:56px 0 14px;padding-top:18px;border-top:3px solid var(--water)}h3{font-size:22px;margin:30px 0 6px}p{margin:12px 0}li{margin:8px 0}b{color:var(--navy)}
figure{margin:18px 0}img{max-width:100%;height:auto}figure img{display:block;width:100%;border-radius:12px;box-shadow:0 8px 28px #0b3c5d33}figcaption{color:var(--zacht);font-size:16px;margin-top:8px}
.inh{background:var(--water);border-radius:16px;padding:20px 28px;columns:2}.inh a{display:block;color:var(--navy);padding:7px 0;break-inside:avoid}.let{border:3px solid var(--roze);border-radius:16px;padding:18px 24px;margin:18px 0 24px}
table.t{border-collapse:collapse;width:100%;margin:10px 0 18px}.t td{padding:11px 14px 11px 0;border-bottom:1px solid #d5dee4;vertical-align:top;overflow-wrap:anywhere}.t .i{width:52px}.t .i+td{width:200px}.t .w{width:270px}
.kl{display:inline-block;width:26px;height:20px;border:1px solid #8aa;border-radius:4px;margin-right:10px;vertical-align:-4px}.vak{display:inline-block;color:#fff;border-radius:9px;padding:7px 12px;font-weight:600;line-height:1.3}
:focus-visible{outline:3px solid var(--roze);outline-offset:2px}@media(max-width:640px){.inh{columns:1}.t .w,.t .i+td{width:38%}}@media print{header{color:#000;background:none}h2{break-after:avoid}figure,tr{break-inside:avoid}}'''
def pagina(naam, titel, uitleg, inhoud):
    o = (f'<!DOCTYPE html>\n<html lang="nl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{titel} · Vaarbaken</title><link rel="icon" href="beeld/pictogram.png"><style>\n{STIJL}\n</style></head><body>\n'
         f'<header><div><a href="index.html"><img src="beeld/pictogram.png" width="38" height="38" alt="">Vaarbaken</a><h1>{titel}</h1><p>{uitleg}</p></div></header>\n<main>{inhoud}</main></body></html>\n')
    open(os.path.join(uit, naam), 'w', encoding='utf8', newline='\n').write(o); print(naam, len(o))
# Android: dezelfde tekst als in de app.
vet = lambda s: re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', html.escape(s, quote=False))
delen, koppen, lijst = [], [], None
def dicht():
    global lijst
    if lijst: delen.append(f'</{lijst}>'); lijst = None
tekst = lees('app/src/main/assets/handleiding.txt')
for k, x in EXTRA.items():
    if x.splitlines()[-1] not in tekst:
        a, b = re.split(rf'(?m)^(?=# {k}\r?$)', tekst); i = b.find('\n# ', 2); i = len(b) if i < 0 else i; tekst = a + b[:i].rstrip() + '\n' + x + '\n' + b[i:]
for r in tekst.splitlines():
    r = r.strip(); soort = 'ul' if r.startswith('- ') else 'ol' if re.match(r'\d+\. ', r) else None
    if soort != lijst: dicht()
    if not r: continue
    if r.startswith('# '):
        koppen.append(r[2:]); delen.append(f'<h2 id="h{len(koppen)}">{vet(r[2:])}</h2>'); delen += [WIND] if r == '# Wind' else []
    elif soort:
        if not lijst: lijst = soort; delen.append(f'<{soort}>')
        delen.append(f'<li>{vet(re.sub(r"^(- |[0-9]+[.] )", "", r))}</li>')
    else: delen.append(f'<p>{vet(r)}</p>')
dicht(); assert WIND in delen
inh = '<div class="inh">' + ''.join(f'<a href="#h{i}">{i}. {vet(k)}</a>' for i, k in enumerate(koppen, 1)) + '</div>'
pagina('handleiding-android.html', 'Handleiding voor Android', f'Bij versie {versie}. De handleiding staat ook in de app, bij Instellingen, Hulp en contact. Heb je Windows? <a href="handleiding-windows.html">Lees die handleiding</a>.', inh + '\n'.join(delen))
# Windows: dezelfde handleiding als in het programma, met losse plaatjes.
h = lees('handleiding/handleiding.html'); assert f'Bij versie {versie}.' in h
h = h[h.index('<main>') + 6:]; h = h[:h.index('</main>')] if '</main>' in h else re.sub(r'</body>.*', '', h, flags=re.S)
os.makedirs(os.path.join(uit, 'beeld/handleiding'), exist_ok=True); namen = {base64.b64encode(open(os.path.join(bron, 'handleiding/beeld', f), 'rb').read()).decode(): f for f in os.listdir(os.path.join(bron, 'handleiding/beeld'))}
def plaat(m):
    f = namen[m[1]]; open(os.path.join(uit, 'beeld/handleiding', f), 'wb').write(base64.b64decode(m[1])); return f'<img loading="lazy" src="beeld/handleiding/{f}"'
h = re.sub(r'<img src="data:image/jpeg;base64,([^"]+)"', plaat, h); assert 'base64' not in h
h, n = re.subn(r'(<h2 id="?h\d+"?>\d+\. De wind</h2>)', lambda m: m[1] + WIND, h); assert n == 1
pagina('handleiding-windows.html', 'Handleiding voor Windows', f'Bij versie {versie}. Deze handleiding zit ook in het programma, bij Instellingen, Hulp en contact. Heb je Android? <a href="handleiding-android.html">Lees die handleiding</a>.', h)
