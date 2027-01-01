"""Gemeten wind op de stations van het KNMI in het binnenland (10-minute-in-situ-meteorological-observations 1.0), CC BY 4.0. Bron vermelden: KNMI.
Gebruikt worden ff (gemiddelde over 10 minuten, op 10 m), dd (richting) en de hoogste van gff en fx (vlagen): gff vergeet alles van voor een plotselinge omslag in de wind, en een te lage vlaag is erger dan een te hoge. Het KNMI beschrijft de grootheden wel, maar niet hoe het bestand is ingedeeld. Daarom:
de namen en maten worden uit het bestand gelezen, en de stations die ook bij Rijkswaterstaat staan moeten op hetzelfde moment hetzelfde aangeven. Klopt dat niet, dan doet niets uit het bestand mee."""
import io, json, os, re, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://api.dataplatform.knmi.nl/open-data/v1/datasets/10-minute-in-situ-meteorological-observations/versions/1.0/files"
MINUTE = 60_000; STEP = 10 * MINUTE; DAY = 1440 * MINUTE; FRESH = 4; MORE = 14; LEAST = 5; PAT = re.compile(r"KMDS__OPER_P___10M_OBS_L2_(\d{12})\.nc")

def places():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landplekken.txt"), encoding="utf8") as f: return {int(a): b for a, b in (l.rstrip("\n").split("|") for l in f if l.strip() and l[0] != "#")}

def text(v):
    # Getallen uit numpy hebben zelf ook weer .flat; eerst omzetten naar gewone getallen, anders houdt dit nooit op.
    if hasattr(v, "tolist"): v = v.tolist()
    while isinstance(v, (list, tuple)): v = v[0]
    return v.decode("utf8", "replace") if isinstance(v, bytes) else str(v)

def line(d, n):
    """Een rij getallen per station; None waar niets gemeten is."""
    k = {float(text(d.attrs[a])) for a in ("_FillValue", "missing_value") if a in d.attrs}; v = [float(x) for x in d[()].flat]
    if len(v) != n: raise ValueError(f"{d.name}: {d.shape} past niet bij {n} stations")
    return [None if x != x or x in k else x * float(text(d.attrs.get("scale_factor", 1))) + float(text(d.attrs.get("add_offset", 0))) for x in v]

def number(s):
    """Zowel 06370 als 0-20000-0-06370 is station 370."""
    m = re.fullmatch(r"(?:0-20000-0-)?0?6(\d{3})", s.strip("\0 ")); return int(m[1]) if m else None

def read(f, name):
    """Geeft (tijd, {nummer: (lat, lon, snelheid, richting, vlaag, (gff, fx), temperatuur)}). De tijd is het einde van de tien minuten, zoals bij Rijkswaterstaat."""
    need = [x for x in ("station", "lat", "lon", "time", "ff", "dd", "gff") if x not in f]
    if need: raise ValueError(f"{', '.join(need)} ontbreekt; erin zit {', '.join(list(f)[:30])}")
    for x, u in [("ff", "m s-1"), ("gff", "m s-1")] + [("fx", "m s-1")] * ("fx" in f):
        if re.sub(r"[^a-z0-9-]", "", text(f[x].attrs.get("units", "")).lower()) not in ("ms-1", "ms"): raise ValueError(f"{x} staat in {text(f[x].attrs.get('units', 'onbekend'))[:20]}, niet in {u}")
    m = re.fullmatch(r"\s*(seconds|minutes|hours|days) since (\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?)?.*", text(f["time"].attrs["units"]))
    if not m or f["time"].size != 1: raise ValueError("tijd niet te lezen")
    t = int(datetime(*(int(x or 0) for x in m.groups()[1:]), tzinfo=timezone.utc).timestamp() * 1000 + float(list(f["time"][()].flat)[0]) * {"seconds": 1000, "minutes": MINUTE, "hours": 60 * MINUTE, "days": DAY}[m[1]])
    # Volgens het KNMI staat in de naam het begin en in het bestand het einde; het echte bestand week daarvan af. De tijd in het bestand telt, en check() stelt vast of die klopt.
    if t - stamp(name) not in (0, STEP): raise ValueError(f"de tijd in {name} is {(t - stamp(name)) / MINUTE:.0f} minuten later dan de naam")
    ids = [number(text(x)) for x in f["station"][()]]; n = len(ids); q = [line(f[x], n) for x in ("lat", "lon", "ff", "dd", "gff")] + [line(f["fx"], n) if "fx" in f else [None] * n]; out = {}
    # De temperatuur is een extraatje: klopt daar iets niet aan, dan gaat de wind gewoon door.
    unit = re.sub(r"[^a-z]", "", text(f["ta"].attrs.get("units", "")).lower()) if "ta" in f else ""; ta = line(f["ta"], n) if unit in ("degreescelsius", "degreecelsius", "celsius", "degc", "c") and f["ta"].size == n else [None] * n
    for i, a, la, lo, v, d, *both in zip(ids, ta, *q):
        if i is None or None in (la, lo, v, d) or not (50.5 <= la <= 56 and 2 <= lo <= 7.5) or not 0 <= v <= 60 or not 0 <= d <= 360: continue
        out[i] = (round(la, 4), round(lo, 4), round(v, 1), round(d) % 360, max((round(g, 1) for g in both if g is not None and v - .05 <= g <= 90), default=None), tuple(both), round(a, 1) if a is not None and -35 <= a <= 45 else None)
    return t, out

def stamp(name): return int(datetime.strptime(PAT.fullmatch(name)[1], "%Y%m%d%H%M").replace(tzinfo=timezone.utc).timestamp() * 1000)
def called(t): return f"KMDS__OPER_P___10M_OBS_L2_{datetime.fromtimestamp(t / 1000, timezone.utc):%Y%m%d%H%M}.nc"

def check(got, water, names):
    """De stations uit beide bronnen naast elkaar. water: {naam: {tijd: (snelheid, richting)}}. Het zijn dezelfde meters, dus op het juiste moment zijn de getallen gelijk;
    zijn ze dat tien minuten eerder of later vaker, dan klopt de tijd niet."""
    def pairs(d): return [(abs(s[i][2] - water[n[1:]][t + d][0]), abs((s[i][3] - water[n[1:]][t + d][1] + 540) % 360 - 180), s[i][2]) for t, s in got.items() for i, n in names.items() if n[0] == "=" and i in s and t + d in water.get(n[1:], {})]
    same = lambda a: sum(x[0] < .15 and (x[1] <= 2 or x[2] < 1) for x in a); a = pairs(0)
    if len(a) < LEAST: raise ValueError(f"maar {len(a)} metingen om mee te vergelijken")
    bad = [x for x in a if x[0] > 1 or x[1] > 20 and x[2] >= 3]; n = same(a); near = {d // MINUTE: (same(p), len(p)) for d in (-2 * STEP, -STEP, STEP, 2 * STEP) for p in [pairs(d)]}
    if len(bad) > len(a) / 4 or 2 * n < len(a) or any(2 * k >= m and k * len(a) >= n * m for k, m in near.values() if m >= LEAST): raise ValueError(f"{n} van {len(a)} metingen gelijk aan Rijkswaterstaat, {len(bad)} ver ernaast; bij andere minuten {near}")
    return len(a), n

def download(name, key):
    from waarschuwing import ask
    import h5py
    with urllib.request.urlopen(ask(f"{BASE}/{urllib.parse.quote(name, safe='')}/url", key)["temporaryDownloadUrl"], timeout=40) as r: raw = r.read()
    with h5py.File(io.BytesIO(raw), "r") as f: return read(f, name)

def newest(key):
    from waarschuwing import ask
    l = sorted((f["filename"] for f in ask(BASE + "?maxKeys=20&orderBy=lastModified&sorting=desc", key)["files"] if PAT.fullmatch(f["filename"])), reverse=True)
    if not l: raise ValueError("geen metingen bij het KNMI")
    return stamp(l[0])

def collect(want, key, get):
    """want: de tijden in de namen van de bestanden. Geeft de metingen op de tijd uit het bestand."""
    got = {}; miss = []; shift = set()
    for t in want:
        try: k, v = get(called(t), key); got[k] = v; shift.add(k - t)
        except (OSError, ValueError, KeyError) as e: miss.append(e)
    if want and not got: raise miss[0]
    if len(shift) > 1: raise ValueError("de tijd in de bestanden verschilt niet steeds evenveel van de naam")
    return got, shift.pop() if shift else 0

def series(got):
    """Per plek op land het verloop, in dezelfde vorm als bij Rijkswaterstaat."""
    return {n: {"mast": 0, "p": p} for i, n in places().items() if n[0] not in "=+" and (p := {t: s[i][2:5] for t, s in got.items() if i in s})}

def spare(got):
    """Vlagen op de plekken die ook bij Rijkswaterstaat staan: {naam: {tijd: (snelheid, vlaag)}}."""
    return {n[1:]: {t: (s[i][2], s[i][4]) for t, s in got.items() if i in s} for i, n in places().items() if n[0] in "=+"}

def compare(got, water):
    """Ter controle: hoe vaak is de vlaag van Rijkswaterstaat gelijk aan gff, en hoe vaak aan fx?"""
    a = [(g, *s[i][5]) for t, s in got.items() for i, n in places().items() if n[0] == "=" and i in s for g in [water.get(n[1:], {}).get(t, (0, 0, None))[2]] if g is not None]
    return {"n": len(a), "gff": sum(x[1] is not None and abs(x[0] - x[1]) < .15 for x in a), "fx": sum(x[2] is not None and abs(x[0] - x[2]) < .15 for x in a)}

def warm(got, water):
    """Temperatuur op land, en op plekken van Rijkswaterstaat die daar ontbreken. water: wat Rijkswaterstaat zelf geeft; waar beide meten moet het op hetzelfde moment gelijk zijn, anders doet de temperatuur van het KNMI niet mee."""
    p = places(); have = {r[0]: r for r in water}; pair = [(s[i][6], r[4]) for i, n in p.items() if n[0] == "=" and (r := have.get(n[1:])) and (s := got.get(r[3], {})).get(i) and s[i][6] is not None]; same = sum(abs(a - b) < .35 for a, b in pair)
    if len(pair) < 3 or same < .8 * len(pair): return [], f"temperatuur KNMI: {same} van {len(pair)} gelijk, doet niet mee"
    out = []
    for i, n in p.items():
        t = max((t for t, s in got.items() if i in s and s[i][6] is not None), default=None); n = n.lstrip("=")
        if t and n[0] != "+" and n not in have: x = got[t][i]; out.append([n, x[0], x[1], t, x[6]])
    return out, f"temperatuur KNMI: {same} van {len(pair)} gelijk"

last = None  # (moment, metingen, verschil tussen naam en tijd) als de controle in deze ronde goed was.

def key_():
    k = os.environ.get("KNMI_SLEUTEL", "").strip()
    if not k: raise ValueError("geen sleutel van het KNMI")
    return k

def fetch(now, water, get=download, top=newest):
    """De nieuwste metingen op land; de vier nieuwste bestanden, want een station kan een keer te laat zijn en Rijkswaterstaat loopt soms een half uur achter; zonder gedeeld moment is er niets te vergelijken."""
    global last
    last = None; key = key_(); end = top(key)
    if not now - 120 * MINUTE <= end <= now + 10 * MINUTE: raise ValueError(f"de nieuwste meting is {(now - end) / MINUTE:.0f} minuten oud")
    got, shift = collect([end - i * STEP for i in range(FRESH)], key, get); n, good = check(got, water, places()); rows = []
    for i, name in places().items():
        t = max((t for t, s in got.items() if i in s), default=None)
        if name[0] not in "=+" and t: x = got[t][i]; rows.append([name, x[0], x[1], t, x[2], x[3], x[4], 0])
    last = (now, got, shift); return rows, f"{len(rows)} op land, {good} van {n} gelijk aan Rijkswaterstaat"

def history(now, old, get=download):
    """Het verloop op land: wat er al was, het nieuwste, en elke ronde een paar bestanden van eerder tot het etmaal compleet is. Zonder geslaagde controle komt er niets bij."""
    names = set(places().values()); keep = {k: v for k, v in old.items() if k in names}
    if not last or not 0 <= now - last[0] < 5 * MINUTE: return keep, {}, "land niet aangevuld"
    got = dict(last[1]); have = {t for v in keep.values() for t, x in v["p"].items() if x[2] is not None} | set(got); end = max(got)
    shift = last[2]; want = [t - shift for t in range(end - STEP, now - DAY, -STEP) if t not in have][:MORE]
    try: more, _ = collect(want, key_(), get)
    except (OSError, ValueError, KeyError): more = {}
    import gemeten
    got = {**more, **got}; return gemeten.join(keep, series(got)), spare(got), f"land {len(got)} bestanden"
