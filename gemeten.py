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

def fetch(get, now):
    """Het laatste anderhalve uur: snelheid, richting en vlagen komen niet altijd tegelijk binnen, en zo is er toch een moment waarop alles er is."""
    names = places(); f = lambda m: datetime.fromtimestamp(now / 1000 + m * 60, timezone(timedelta(hours=1))).isoformat(timespec="milliseconds")
    def ask(w):
        try: return get(URL, {"Locatie": {"Code": w[0]}, "AquoPlusWaarnemingMetadata": {"AquoMetadata": {"Grootheid": {"Code": w[1]}, "ProcesType": "meting"}}, "Periode": {"Begindatumtijd": f(-90), "Einddatumtijd": f(10)}}, 2) or {}
        except Exception: return None
    with cf.ThreadPoolExecutor(6) as p: speed, turn = (list(p.map(ask, [(c, g) for c in names])) for g in ("WINDSHD", "WINDRTG"))
    bad = sum(x is None for x in speed + turn)
    if bad > len(names) / 2: raise ValueError(f"{bad} van {2 * len(names)} vragen over de wind mislukt")
    both = lambda l: {"WaarnemingenLijst": [w for o in l if o for w in o.get("WaarnemingenLijst") or []]}
    return make(both(speed), both(turn), names, now), len(names), bad
