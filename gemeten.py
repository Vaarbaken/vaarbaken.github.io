"""Gemeten wind op en langs het water, van Rijkswaterstaat (WaterWebservices). Bron vermelden: Rijkswaterstaat.
Rijkswaterstaat geeft per plek meerdere getallen; alleen de bepalingsmethode zegt wat een getal is. Gebruikt wordt het gemiddelde over 10 minuten, omgerekend naar 10 m hoogte zoals bij het KNMI.
Is dat er niet, dan het gemiddelde op de hoogte van de mast zelf, met "mast": 1. Vlagen zijn de hoogste 3 seconden. Andere getallen (1 minuut, met het oog geschat, golfmetingen) doen niet mee.
Een plek zonder verse snelheid en richting van hetzelfde moment valt weg: geen getal is beter dan een verkeerd getal."""
import concurrent.futures as cf, os
from datetime import datetime, timedelta, timezone

URL = "https://ddapi20-waterwebservices.rijkswaterstaat.nl/ONLINEWAARNEMINGENSERVICES/OphalenWaarnemingen"
MEAN10, MEAN, GUST10, GUST, DIR = "other:F136", "other:F018", "other:F137", "other:F219", "other:F034"
MINUTE = 60_000; OLD = 120 * MINUTE; TEN = 1000  # Hoogtes staan in centimeters.
FIELDS = ["naam", "lat", "lon", "tijd", "snelheid", "richting", "vlaag", "mast"]

def places():
    """Code en de naam zoals die in de app komt. Alleen plekken die automatisch meten; twee masten op een platform is een plek."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "windplekken.txt"), encoding="utf8") as f: return dict(l.rstrip("\n").split("|") for l in f if l.strip() and l[0] != "#")

def rows(o):
    for w in (o or {}).get("WaarnemingenLijst") or []:
        a = w["AquoMetadata"]
        if a["ProcesType"] != "meting": continue
        for m in w["MetingenLijst"]:
            x = (m.get("Meetwaarde") or {}).get("Waarde_Numeriek"); i = m.get("WaarnemingMetadata") or {}
            # Kwaliteit 00 is gewoon; al het andere is door Rijkswaterstaat als twijfelachtig of ontbrekend gemerkt.
            if x is None or i.get("Kwaliteitswaardecode") not in ("00", "0", None): continue
            h = str(i.get("Bemonsteringshoogte") or "0"); yield w["Locatie"], a["WaardeBepalingsMethode"]["Code"], int(h) if h.lstrip("-").isdigit() else 0, int(datetime.fromisoformat(m["Tijdstip"]).timestamp() * 1000), x

def make(speed, turn, names, now):
    v, d, where = {}, {}, {}
    for l, c, h, t, x in rows(speed):
        if l["Code"] not in names or not now - OLD <= t <= now + 10 * MINUTE or not 0 <= x <= 60: continue
        if c == MEAN and h == TEN: c = MEAN10
        where[l["Code"]] = l; q = v.setdefault(l["Code"], {}).setdefault(c, {})
        # Twee meters op een plek: de hoogste telt, want de andere staat dan in de luwte.
        q[t] = max(x, q.get(t, 0))
    for l, c, h, t, x in rows(turn):
        if c == DIR and 0 <= x <= 360: d.setdefault(l["Code"], {})[t] = x % 360
    out = []
    for c, q in v.items():
        kind = next((k for k in (MEAN10, MEAN) if q.get(k)), None)
        if not kind or c not in d: continue
        # Snelheid en richting moeten van hetzelfde moment zijn.
        both = [t for t in q[kind] if t in d[c]]
        if not both: continue
        t = max(both); s = q[kind][t]; g = next((q[k][t] for k in ((GUST10, GUST) if kind == MEAN10 else (GUST, GUST10)) if t in q.get(k, {})), None)
        if g is not None and g < s: g = None
        l = where[c]
        if not (50.5 <= l["Lat"] <= 56 and 2 <= l["Lon"] <= 7.5): continue
        out.append([names[c], round(l["Lat"], 4), round(l["Lon"], 4), t, round(s, 1), round(d[c][t]), None if g is None else round(g, 1), int(kind == MEAN)])
    return sorted(calm(out), key=lambda r: r[0])

def calm(l):
    """Een meter die vrijwel niets aangeeft terwijl het bij de drie dichtstbijzijnde plekken stevig waait, is stuk."""
    far = lambda a, b: ((a[1] - b[1]) * 111.2) ** 2 + ((a[2] - b[2]) * 68) ** 2; keep = []
    for r in l:
        near = sorted((far(r, o), o[4]) for o in l if o is not r)[:3]
        if r[4] < 1 and len(near) == 3 and near[2][0] < 50 ** 2 and min(s for _, s in near) >= 5: continue
        keep.append(r)
    return keep

def ask(get, now, minutes):
    """Snelheid en richting van alle plekken over de laatste [minutes] minuten; None waar de vraag mislukte."""
    names = places(); f = lambda m: datetime.fromtimestamp(now / 1000 + m * 60, timezone(timedelta(hours=1))).isoformat(timespec="milliseconds")
    def one(w):
        try: return get(URL, {"Locatie": {"Code": w[0]}, "AquoPlusWaarnemingMetadata": {"AquoMetadata": {"Grootheid": {"Code": w[1]}, "ProcesType": "meting"}}, "Periode": {"Begindatumtijd": f(-minutes), "Einddatumtijd": f(10)}}, 2) or {}
        except Exception: return None
    with cf.ThreadPoolExecutor(6) as p: speed, turn = (list(p.map(one, [(c, g) for c in names])) for g in ("WINDSHD", "WINDRTG"))
    bad = sum(x is None for x in speed + turn)
    if bad > len(names) / 2: raise ValueError(f"{bad} van {2 * len(names)} vragen over de wind mislukt")
    both = lambda l: {"WaarnemingenLijst": [w for o in l if o for w in o.get("WaarnemingenLijst") or []]}
    return both(speed), both(turn), names, bad

# Plekken die ook de luchttemperatuur meten, gecontroleerd op 1-1-2027. Meters boven op een platform (hoogte ingevuld) doen niet mee.
WARM = ("Ameland, Nes", "Berkhout", "Cadzand", "Den Helder, De Kooy", "Hansweert", "Huibertgat", "Lauwersoog", "Markermeer, midden", "Marknesse", "Nieuw Beerta", "Rotterdam, luchthaven", "Stavoren", "Terschelling, Hoorn", "Terschelling, Noordzee", "Vlissingen", "Wierumergronden", "Wilhelminadorp")

def warm(get, now):
    """Luchttemperatuur in graden Celsius: [naam, lat, lon, tijd, temperatuur]. Een mislukte vraag is een plek minder."""
    f = lambda m: datetime.fromtimestamp(now / 1000 + m * 60, timezone(timedelta(hours=1))).isoformat(timespec="milliseconds")
    def one(w):
        try: o = get(URL, {"Locatie": {"Code": w[0]}, "AquoPlusWaarnemingMetadata": {"AquoMetadata": {"Compartiment": {"Code": "LT"}, "Grootheid": {"Code": "T"}, "ProcesType": "meting"}}, "Periode": {"Begindatumtijd": f(-RECENT), "Einddatumtijd": f(10)}}, 2) or {}
        except Exception: return None
        l = [(t, x, p) for p, _, h, t, x in rows(o) if 0 <= h <= 200 and now - RECENT * MINUTE <= t <= now + 10 * MINUTE and -35 <= x <= 45]
        # Twee verschillende waarden op hetzelfde moment: dan is niet te zeggen welke goed is.
        if not l: return None
        t = max(l, key=lambda r: r[0])[0]; v = [r for r in l if r[0] == t]
        return [w[1], round(v[0][2]["Lat"], 4), round(v[0][2]["Lon"], 4), t, round(v[0][1], 1)] if max(r[1] for r in v) - min(r[1] for r in v) <= .5 else None
    with cf.ThreadPoolExecutor(6) as p: return [r for r in p.map(one, [w for w in places().items() if w[1] in WARM]) if r]

last = None  # (moment, antwoord) van de vorige vraag in deze ronde: het verloop hoeft dan niet hetzelfde nog eens te vragen.

def fetch(get, now):
    """Het laatste anderhalve uur: snelheid, richting en vlagen komen niet altijd tegelijk binnen, en zo is er toch een moment waarop alles er is."""
    global last
    speed, turn, names, bad = a = ask(get, now, RECENT); last = (now, a)
    return make(speed, turn, names, now), len(names), bad

# ---- verloop over de afgelopen 24 uur
STEP = 10 * MINUTE; DAY = 1440 * MINUTE; RECENT = 90; FULL = 6 * 60 * MINUTE

def course(speed, turn, names, now):
    """Per plek {"mast", "p": {tijd: (snelheid, richting, vlaag of None)}}, met dezelfde regels als de meting van nu. Een reeks gebruikt altijd een en dezelfde bepalingsmethode."""
    v, d = {}, {}
    for l, c, h, t, x in rows(speed):
        if l["Code"] not in names or t % STEP or not now - DAY <= t <= now + 10 * MINUTE or not 0 <= x <= 60: continue
        if c == MEAN and h == TEN: c = MEAN10
        q = v.setdefault(l["Code"], {}).setdefault(c, {}); q[t] = max(x, q.get(t, 0))
    for l, c, h, t, x in rows(turn):
        if c == DIR and 0 <= x <= 360: d.setdefault(l["Code"], {})[t] = round(x) % 360
    out = {}
    for c, q in v.items():
        kind = next((k for k in (MEAN10, MEAN) if q.get(k)), None); g = [q.get(k, {}) for k in ((GUST10, GUST) if kind == MEAN10 else (GUST, GUST10))]
        p = {t: (round(x, 1), d[c][t], next((round(y[t], 1) for y in g if t in y and y[t] >= x), None)) for t, x in q[kind].items() if t in d.get(c, {})} if kind else {}
        if p: out[names[c]] = {"mast": int(kind == MEAN), "p": p}
    return out

def pack(l, now, full):
    start = now // STEP * STEP - DAY; n = DAY // STEP + 2; grid = [start + i * STEP for i in range(n)]
    return {"opgehaald": now, "volledig": full, "bron": "Rijkswaterstaat", "start": start, "stap": STEP, "plekken": {k: {"mast": o["mast"], "v": [round(o["p"][t][0] * 10) if t in o["p"] else None for t in grid], "r": [o["p"][t][1] if t in o["p"] else None for t in grid], "g": [round(o["p"][t][2] * 10) if t in o["p"] and o["p"][t][2] is not None else None for t in grid]} for k, o in sorted(l.items()) if any(t in o["p"] for t in grid)}}

def unpack(d): return {k: {"mast": o["mast"], "p": {d["start"] + i * d["stap"]: (v / 10, r, None if g is None else g / 10) for i, (v, r, g) in enumerate(zip(o["v"], o["r"], o.get("g") or [None] * len(o["v"]))) if v is not None}} for k, o in d["plekken"].items()}

def history(get, old, now):
    """Meestal alleen het laatste anderhalve uur erbij; een paar keer per dag alles opnieuw, zodat metingen die later binnenkwamen er ook in komen."""
    if not old or now - old["opgehaald"] > (RECENT - 30) * MINUTE or now - old["volledig"] > FULL:
        speed, turn, names, bad = ask(get, now, 1440)
        # Mislukte vragen zijn geen gaten: wat we al hadden blijft staan, en straks opnieuw alles vragen.
        return pack(join(unpack(old) if old and bad else {}, course(speed, turn, names, now)), now, old["volledig"] if old and bad else 0 if bad else now), True
    a = last[1] if last and now - last[0] < 5 * MINUTE else ask(get, now, RECENT)
    return pack(join(unpack(old), course(*a[:3], now)), now, old["volledig"]), False

def join(a, b):
    """Nieuw gaat voor. Meet een plek nu op een andere hoogte, dan horen de oude getallen er niet bij. Een vlaag die er al was blijft staan als de meting verder hetzelfde is."""
    out = {}
    for k in {**a, **b}:
        x, y = a.get(k), b.get(k)
        if not x or not y: out[k] = x or y; continue
        if x["mast"] != y["mast"]: out[k] = y; continue
        p = dict(x["p"])
        for t, n in y["p"].items(): o = p.get(t); p[t] = (*n[:2], o[2]) if n[2] is None and o and o[0] == n[0] else n
        out[k] = {"mast": y["mast"], "p": p}
    return out

def gusts(water, other):
    """Rijkswaterstaat geeft niet overal vlagen; het KNMI meet op een deel van die plekken met dezelfde meter. other: {naam: {tijd: (snelheid, vlaag)}}. Alleen als de snelheid ook gelijk is. Geeft de namen waar dat gebeurde."""
    seen = set()
    for k, o in water.items():
        for t, (v, g) in other.get(k, {}).items():
            n = o["p"].get(t)
            if n and n[2] is None and g is not None and abs(n[0] - v) < .15: o["p"][t] = (*n[:2], max(g, n[0])); seen.add(k)
    return seen
