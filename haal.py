"""Haalt de gegevens voor de app bij de bronnen op, controleert ze en zet ze klaar in de map publiek. Alleen de standaardbibliotheek van Python.

Elk onderdeel staat op zichzelf: mislukt er een, dan blijft het vorige goede bestand staan en komt de fout in stand.json.
Gebruik: python haal.py [--map publiek] [--alleen getij,stremmingen,...] [--nu]"""
import argparse, concurrent.futures as cf, gzip, hashlib, json, os, re, struct, sys, time, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__)); CET = timezone(timedelta(hours=1))
FIS = "https://www.vaarweginformatie.nl/wfswms/dataservice/1.4"; NTS = "https://www.vaarweginformatie.nl/frp/api/messages/nts/summaries"
TIDE = "https://ddapi20-waterwebservices.rijkswaterstaat.nl/ONLINEWAARNEMINGENSERVICES/OphalenWaarnemingen"
RAIL = "https://services-eu1.arcgis.com/i9nHmdn9BFM05DeE/arcgis/rest/services/Spoorbruggen/FeatureServer"
RWS = ("https://service.pdok.nl/rws/vaarwegmarkeringen-nederland/wfs/v1_0?service=WFS&version=2.0.0&request=GetFeature&typeNames=vaarwegmarkeringen-nederland:"
       "vaarweg_markeringen_drijvend_rd&outputFormat=application/json&srsName=EPSG:4326&count=1000&startIndex=")
FRL = ("https://geoportaal.fryslan.nl/arcgis/rest/services/ProvinciaalGeoRegister/PGR2/MapServer/7/query?f=json&outSR=4326&resultRecordCount=1000"
       "&outFields=SUBTHEMA,TYPE_OMSCHRIJVING,NAAM,TOPTEKEN,LICHT&orderByFields=OBJECTID&where=1%3D1&resultOffset=")
# Hoe oud een onderdeel mag worden voordat het opnieuw wordt opgehaald, in minuten.
AGE = {"getij": 9, "rivier": 29, "stremmingen": 29, "vaarwegen": 12 * 60, "spoorbruggen": 24 * 60, "tonnen": 24 * 60, "aanleg": 24 * 60, "wind": 119, "waarschuwing": 9, "gemeten": 9, "windverloop": 9, "regen": 9}
# Lukt het niet, dan pas na zoveel minuten opnieuw vragen: deze bron is een gewone website, geen dienst voor programma's.
WAIT = {"aanleg": 6 * 60, "wind": 29}
FORECAST = 3 * 60; STEP = 600_000

class Bad(Exception): pass

def get(url, body=None, times=3):
    for n in range(times):
        try:
            h = {"User-Agent": "Mozilla/5.0 (compatible; data-fetch)", "Accept-Encoding": "gzip"}
            if body is not None: h["Content-Type"] = "application/json"
            with urllib.request.urlopen(urllib.request.Request(url, None if body is None else json.dumps(body).encode(), h), timeout=60) as r:
                d = r.read(); d = gzip.decompress(d) if r.headers.get("Content-Encoding") == "gzip" else d
                return json.loads(d) if d.strip() else None
        except Exception:
            if n == times - 1: raise
            time.sleep(2 * (n + 1))

def ms(t): return int(t.timestamp() * 1000)

# ---- getij
def stations():
    """Codes van de plaatsen met een verwachting, uit hetzelfde bestand als de app."""
    with open(os.path.join(HERE, "plaatsen.txt"), encoding="utf8") as f: return [l.strip() for l in f if l.strip()]

def series(o, least):
    v = {}
    for w in (o or {}).get("WaarnemingenLijst") or []:
        for m in w["MetingenLijst"]:
            x = (m.get("Meetwaarde") or {}).get("Waarde_Numeriek")
            if x is not None and abs(x) < 1000: v[ms(datetime.fromisoformat(m["Tijdstip"]))] = int(x + .5) if x >= 0 else -int(-x + .5)
    if len(v) < least: return None
    a = min(v); return {"start": a, "op": 0, "cm": [v.get(t) for t in range(a, max(v) + 1, STEP)]}

def merge(old, new, first):
    v = {}
    for s in (old, new):
        if s: v.update({s["start"] + i * STEP: c for i, c in enumerate(s["cm"]) if c is not None and s["start"] + i * STEP >= first})
    if not v: return None
    a = min(v); return {"start": a, "op": new["op"], "cm": [v.get(t) for t in range(a, max(v) + 1, STEP)]}

def tide(old, now):
    old = old or {}; today = datetime.fromtimestamp(now / 1000, CET).replace(hour=0, minute=0, second=0, microsecond=0); day = ms(today)
    fc, me = dict(old.get("reeksen", {})), dict(old.get("gemeten", {})); codes = stations()
    def ask(code, kind, since=None):
        meta = {"Grootheid": {"Code": "WATHTE"}, "ProcesType": kind}
        if kind != "meting": meta["Groepering"] = {"Code": ""}
        f = lambda t: t.isoformat(timespec="milliseconds")
        b = datetime.fromtimestamp(since / 1000, CET) if since else today
        s = series(get(TIDE, {"Locatie": {"Code": code}, "AquoPlusWaarnemingMetadata": {"AquoMetadata": meta}, "Periode": {"Begindatumtijd": f(b), "Einddatumtijd": f(today + timedelta(days=1 if kind == "meting" else 4))}}, 2), 1 if kind == "meting" else 6)
        if s: s["op"] = now
        return s
    want = [("verwachting", c, None) for c in codes if now - fc.get(c, {}).get("op", 0) > FORECAST * 60_000]
    for c in codes:
        m = me.get(c); end = m["start"] + (len(m["cm"]) - 1) * STEP if m else 0; want.append(("meting", c, end if end > day else None))
    def one(w):
        try: return w, ask(w[1], w[0], w[2]), None
        except Exception as e: return w, None, e
    good, bad = {"verwachting": 0, "meting": 0}, 0
    with cf.ThreadPoolExecutor(6) as p:
        for (kind, c, _), s, e in p.map(one, want):
            bad += e is not None
            if not s: continue
            good[kind] += 1
            if kind == "meting": me[c] = merge(me.get(c), s, day - 86_400_000)
            else: fc[c] = s
    if bad > len(want) / 2: raise Bad(f"{bad} van {len(want)} vragen over het getij mislukt")
    end = lambda s: s["start"] + (len(s["cm"]) - 1) * STEP
    fc = {c: s for c, s in fc.items() if end(s) > now}; me = {c: s for c, s in me.items() if s and end(s) > now - 86_400_000}
    if len(fc) < len(codes) / 2: raise Bad(f"maar {len(fc)} van {len(codes)} verwachtingen")
    return {"opgehaald": now, "reeksen": fc, "gemeten": me}, f"{len(fc)} verwachtingen, {len(me)} metingen ({good['verwachting']} en {good['meting']} nieuw, {bad} mislukt)"

# ---- rivier
def level(o, now):
    """Stand van nu en laagste van het laatste etmaal, in cm NAP. Losse uitschieters tellen niet mee."""
    v = sorted((ms(datetime.fromisoformat(m["Tijdstip"])), x) for w in (o or {}).get("WaarnemingenLijst") or [] for m in w["MetingenLijst"] if (x := (m.get("Meetwaarde") or {}).get("Waarde_Numeriek")) is not None and abs(x) < 6000)
    v = [(t, x) for t, x in v if t <= now + 600_000]
    if len(v) < 6: return None
    mid = sorted(x for _, x in v)[len(v) // 2]; v = [(t, x) for t, x in v if abs(x - mid) < 300]
    # Een waarde die in een keer ver van beide buren ligt, is een meetfout.
    v = [p for i, p in enumerate(v) if not (0 < i < len(v) - 1 and abs(p[1] - v[i - 1][1]) > 40 and abs(p[1] - v[i + 1][1]) > 40)]
    if len(v) < 6: return None
    cm = sorted(x for _, x in v[-3:])[1]; low = min(x for _, x in v)
    return [int(cm // 1), v[-1][0], int(min(low, cm) // 1)]

def rivers(old, now):
    """Waterstanden waar de app de diepte van de rivieren mee uitrekent."""
    with open(os.path.join(HERE, "rivieren.txt"), encoding="utf8") as f: codes = [l.strip() for l in f if l.strip()]
    f = lambda t: t.isoformat(timespec="milliseconds"); end = datetime.fromtimestamp(now / 1000, CET)
    def one(c):
        try: return c, level(get(TIDE, {"Locatie": {"Code": c}, "AquoPlusWaarnemingMetadata": {"AquoMetadata": {"Grootheid": {"Code": "WATHTE"}, "Hoedanigheid": {"Code": "NAP"}, "ProcesType": "meting"}}, "Periode": {"Begindatumtijd": f(end - timedelta(hours=25)), "Einddatumtijd": f(end)}}, 2), now)
        except Exception: return c, None
    with cf.ThreadPoolExecutor(6) as p: new = {c: l for c, l in p.map(one, codes) if l}
    if len(new) < len(codes) / 2: raise Bad(f"maar {len(new)} van {len(codes)} waterstanden")
    # Wat nu ontbreekt, blijft met zijn eigen tijd staan; de app gebruikt niets ouder dan een dag.
    keep = {c: l for c, l in ((old or {}).get("meters") or {}).items() if c in codes and now - l[1] < 86_400_000}
    for c, l in new.items():
        if l[1] >= keep.get(c, [0, 0])[1]: keep[c] = l
    return {"opgehaald": now, "meters": keep}, f"{len(new)} van {len(codes)} waterstanden"

# ---- vaarwegen
KEEP = {k: v.split() for k, v in {
    "bridge": "Id Name City Geometry FairwaySectionId FairwayId CanOpen PhoneNumber OperatingTimesId Note IsRemoteControlled Condition MhwReferenceLevel",
    "lock": "Id Name City Geometry FairwaySectionId FairwayId PhoneNumber OperatingTimesId Note IsRemoteControlled Condition", "chamber": "Id ParentId Length GateWidth",
    "opening": "Id ParentId Type HeightClosed ClearanceHeightClosed ClearanceHeightOpened Width", "operatingtimes": "Id Name Note SignInPeriod NormalSchedules HolidaySchedules ExceptionSchedules",
    "radiocallinpoint": "ParentId VhfChannels Note", "section": "Id StartJunctionId EndJunctionId FairwayId Geometry", "fairway": "Id Name",
    "touristharbour": "Id Name Geometry VinHarbourId LongStayPlaces ShortStayPlaces SuppliesFuel Condition", "vinharbour": "Id City Note"}.items()}

# Getallen in de bron die niet kunnen kloppen: de app toont dan geen getal en waarschuwt. Kloppen ze weer, haal ze dan hier weg.
# Hoogte: Louis Raemaekersbrug, Nijvelaar, Drieborcht, spoorbrug Den Bosch (Dieze), Poldervaartbrug Wilnis, Oversluisbrug, 't Vonder. Lengte: Grote sluis Vianen, Blaricum, Oudewater, Beurssluis, Blauwediepsluis.
DOUBT = {"hoogte": [41233, 12784986, 12785028, 41407, 12034, 20095, 5040], "lengte": [45492, 24774128, 15288451, 37804, 21656337]}

def fairways(old, now):
    d, note = ways(old, now); return {**d, "twijfel": DOUBT}, note

def ways(old, now):
    g = get(FIS + "/geogeneration"); n = g["GeoGeneration"]
    if old and old.get("generation") == n and all(k in old for k in KEEP) and any("Width" in o for o in old["opening"]) and any("Id" in o for o in old["opening"]): return old, f"generatie {n}, niets nieuws"
    out = {"generation": n, "published": g.get("PublicationDate") or ""}; page = lambda t, o: get(f"{FIS}/{n}/{t}?offset={o}&count=500")
    with cf.ThreadPoolExecutor(4) as p:
        for t, first in zip(KEEP, list(p.map(lambda t: page(t, 0), KEEP))):
            total = first["TotalCount"]; rows = first["Result"] + [r for q in p.map(lambda o: page(t, o), range(500, total, 500)) for r in q["Result"]]
            if len(rows) < total: raise Bad(f"onvolledig: {t} {len(rows)} van {total}")
            if old and len(rows) < .8 * len(old.get(t, [])): raise Bad(f"{t} is ineens veel kleiner: {len(old[t])} naar {len(rows)}")
            out[t] = [{k: r[k] for k in KEEP[t] if k in r} for r in rows]
    return out, f"generatie {n}, {sum(len(out[t]) for t in KEEP)} onderdelen"

AHEAD = 120  # dagen vooruit, zodat de app ook voor een latere vertrekdag weet wat er dicht is

def notices(old, now):
    r = get(f"{NTS}?validFrom={now}&validUntil={now + AHEAD * 86_400_000}&ntsTypes=FTM&limitationGroup=ALL")
    if not isinstance(r, list): raise Bad("geen lijst met berichten")
    if old and len(old) > 40 and len(r) < len(old) / 4: raise Bad(f"ineens veel minder berichten: {len(old)} naar {len(r)}")
    import stremming
    try: ways = json.loads(gzip.decompress(open(os.path.join(MAP, "vaarwegen.json.gz"), "rb").read()))
    except Exception: ways = None
    # De uren zijn een aanvulling: lukt dat niet, dan gaan de berichten zelf gewoon door.
    try: note = stremming.add(r, old, ways, get)
    except Exception as e: note = f"zonder uren, {type(e).__name__}: {e}"
    return r, f"{len(r)} berichten, {note}"

# ---- spoorbruggen
def shift(counts):
    """Het rustigste patroon hoort op zondag; valt het op maandag, dan staan de datums een dag te laat."""
    avg = []
    for w in range(7):
        l = [n for d, n in counts if d.weekday() == w]; days = len({d for d, _ in counts if d.weekday() == w})
        if not days: return None
        avg.append(sum(l) / days)
    low = min(range(7), key=lambda w: avg[w])
    return None if avg[low] > .75 * sum(avg) / 7 else {6: 0, 0: 1}.get(low)

def rail(old, now):
    def q(layer, **p):
        r = get(f"{RAIL}/{layer}/query?" + urllib.parse.urlencode({"f": "json", **p}))
        if "error" in r: raise Bad("ProRail gaf een fout")
        return r
    today = datetime.fromtimestamp(now / 1000, CET).date(); slots = {}; off = 0
    while True:
        r = q(1, where=f"datum>=DATE '{today - timedelta(1)}' AND datum<DATE '{today + timedelta(60)}'", outFields="brug_afkorting,netto_open,netto_dicht,datum", orderByFields="OBJECTID", resultOffset=off, resultRecordCount=2000)
        for f in r["features"]:
            a = f["attributes"]
            if a["netto_open"] and a["netto_dicht"]: slots.setdefault(a["brug_afkorting"], {}).setdefault(date(1970, 1, 1) + timedelta(a["datum"] // 86_400_000), []).append((a["netto_open"], a["netto_dicht"]))
        off += len(r["features"])
        if not r["features"] or not r.get("exceededTransferLimit"): break
    s = shift([(d, len(l)) for b in slots.values() for d, l in b.items()])
    if s is None: raise Bad("datums van ProRail zijn niet te controleren")
    out = []
    for f in q(0, where="1=1", outFields="brug_afkorting,rws_naam,link", returnGeometry="false")["features"]:
        a = f["attributes"]; days = slots.get(a["brug_afkorting"]); pats, dj = [], {}
        if not days: continue
        for d in sorted(days):
            t = " ".join(f"{x}-{y}" for x, y in sorted(set(days[d])))
            if t not in pats: pats.append(t)
            dj[str(d - timedelta(s))] = pats.index(t)
        m = re.search(r"BRIDGE/(\d+)", a["link"] or ""); out.append({"id": int(m[1]) if m else 0, "name": a["rws_naam"] or "", "from": str(today), "to": str(today + timedelta(58)), "patterns": pats, "days": dj})
    if not out: raise Bad("geen spoorbruggen")
    return out, f"{len(out)} spoorbruggen, {s} dag verschoven"

# ---- betonning: het omzetten naar regels gebeurt in tonnen.py
def buoys(old, now):
    from tonnen import rws, frl
    out, n = {}, 0
    for base, f, key in ((RWS, rws, "RWS"), (FRL, frl, "Fryslân")):
        i = 0
        while True:
            r = get(base + str(i))
            if "error" in r: raise Bad(f"{key} gaf een fout")
            for x in r["features"]:
                l = f(x)
                if l: out[l] = None
            i += len(r["features"])
            if len(r["features"]) < 1000: break
        if key == "RWS" and len(out) < 5000: raise Bad("betonning onvolledig")
    if old and len(out) < .8 * len(old.split("\n")): raise Bad("ineens veel minder tonnen")
    return "\n".join(out), f"{len(out)} tonnen"

# ---- aanlegplekken van de Marrekrite
def moorings(old, now):
    import aanleg
    p = get(aanleg.URL + "points.json"); a = get(aanleg.URL + "attributes.json")
    if not p or not a: raise Bad("lege lijst")
    l = aanleg.rows(p, a, aanleg.names()); n = len(old.rstrip("\n").split("\n")) if old else 0
    if len(l) < 400 or len(l) < .9 * n: raise Bad(f"ineens veel minder aanlegplekken: {n} naar {len(l)}")
    d = "".join("\t".join(r) + "\n" for r in l); return d, f"{len(l)} aanlegplekken, {aanleg.changes(old, d) if old else 'eerste keer'}"

# ---- windverwachting van het KNMI
def forecast(old, now):
    import wind
    d, name = wind.fetch(now)
    if old and d["run"] < old["run"]: raise Bad("ouder dan wat we al hebben")
    return d, f"{name}, {d['hours']} uur, {(now - d['run']) / 3_600_000:.1f} uur oud"

# ---- windwaarschuwingen van het KNMI
def warnings(old, now):
    import waarschuwing
    d, name = waarschuwing.fetch(now)
    if old and d["gemaakt"] < old["gemaakt"]: raise Bad("ouder dan wat we al hebben")
    return d, f"{name}, {sum(len(a['waarschuwingen']) for a in d['gebieden'])} waarschuwingen, {(now - d['gemaakt']) / 3_600_000:.1f} uur oud"

# ---- gemeten wind: op en langs het water van Rijkswaterstaat, in het binnenland van het KNMI
def measured(old, now):
    import gemeten, land
    l, n, bad = gemeten.fetch(get, now)
    if len(l) < n / 2: raise Bad(f"maar {len(l)} van {n} plekken met wind")
    d = {"opgehaald": now, "bron": "Rijkswaterstaat", "velden": gemeten.FIELDS, "plekken": l, "knmi": [], "temperatuur": gemeten.warm(get, now)}
    # Lukt het KNMI niet, dan gaat het water gewoon door; waarom staat in het bestand.
    try:
        water = {k: v["p"] for k, v in gemeten.course(*gemeten.last[1][:3], now).items()}; rows, note = land.fetch(now, water); got = land.last[1]; more = land.spare(got); d["vlagenproef"] = land.compare(got, water); d["knmivlaag"] = []
        for r in l:
            v, g = more.get(r[0], {}).get(r[3], (None, None))
            if r[6] is None and g is not None and abs(v - r[4]) < .15: r[6] = max(g, r[4]); d["knmivlaag"].append(r[0])
        d["plekken"] = sorted(l + rows, key=lambda r: r[0]); d["knmi"] = [r[0] for r in rows]
        more, said = land.warm(got, d["temperatuur"]); d["temperatuur"] = sorted(d["temperatuur"] + more, key=lambda r: r[0]); d["temperatuurknmi"] = [r[0] for r in more]; note += "; " + said
    except Exception as e: note = f"land: {type(e).__name__}: {e}"[:200]; d["landfout"] = note; print("gemeten:", note)
    return d, f"{len(l)} van {n} plekken, {bad} vragen mislukt; {note}"

# ---- verloop van de gemeten wind, afgelopen 24 uur
def course(old, now):
    import gemeten, land
    d, full = gemeten.history(get, old, now); all = gemeten.unpack(d); water = {k: v for k, v in all.items() if k in set(gemeten.places().values())}; n = len(gemeten.places())
    if len(water) < n / 2: raise Bad(f"maar {len(water)} van {n} plekken met wind")
    before = gemeten.unpack(old) if old else {}; inland, more, note = land.history(now, before)
    # Ook de aangevulde vlagen van eerder: die geeft Rijkswaterstaat niet, dus die zijn weg als alles opnieuw is opgehaald.
    gemeten.gusts(water, more); gemeten.gusts(water, {k: {t: (x[0], x[2]) for t, x in o["p"].items()} for k, o in before.items()})
    return gemeten.pack({**inland, **water}, now, d["volledig"]), f"{len(water)} van {n} plekken, {'alles opnieuw' if full else 'aangevuld'}; {note}"

# ---- regen voor de komende 2 uur, in tegels; het overzicht komt in regen.json.gz
def rain(old, now):
    import regen
    d, tiles, name = regen.fetch(now)
    if old and d["start"] < old["start"]: raise Bad("ouder dan wat we al hebben")
    return (d, tiles), f"{name}, {(now - d['start']) / 60_000:.0f} minuten oud"

PARTS = {"getij": tide, "rivier": rivers, "vaarwegen": fairways, "stremmingen": notices, "spoorbruggen": rail, "tonnen": buoys, "aanleg": moorings, "wind": forecast, "waarschuwing": warnings, "gemeten": measured, "windverloop": course, "regen": rain}

def write(path, data):
    with open(path + ".nieuw", "wb") as f: f.write(data)
    os.replace(path + ".nieuw", path)

MAP = os.path.join(HERE, "publiek")

def main():
    global MAP
    a = argparse.ArgumentParser(); a.add_argument("--map", default=os.path.join(HERE, "publiek")); a.add_argument("--alleen", default=""); a.add_argument("--nu", action="store_true"); o = a.parse_args()
    os.makedirs(o.map, exist_ok=True); MAP = o.map; sp = os.path.join(o.map, "stand.json"); state = json.load(open(sp, encoding="utf8")) if os.path.exists(sp) else {}
    names = o.alleen.split(",") if o.alleen else list(PARTS); failed = False
    for n in names:
        now = int(time.time() * 1000); s = state.setdefault(n, {}); p = os.path.join(o.map, n + ".json.gz")
        if not o.nu and os.path.exists(p) and now - s.get("gelukt", 0) < AGE[n] * 60_000: print(f"{n}: nog vers"); continue
        if not o.nu and s.get("fout") and now - s.get("geprobeerd", 0) < WAIT.get(n, 0) * 60_000: print(f"{n}: later opnieuw, {s['fout']}"); continue
        try: old = json.loads(gzip.decompress(open(p, "rb").read())) if os.path.exists(p) else None
        except Exception: old = None
        t = time.time(); s["geprobeerd"] = now
        try:
            d, note = PARTS[n](old, now)
            # Losse stukken eerst: het overzicht wijst nooit naar iets wat er nog niet is.
            if isinstance(d, tuple):
                d, more = d
                for k, v in more.items(): write(os.path.join(o.map, k + ".json.gz"), gzip.compress(json.dumps(v, separators=(",", ":")).encode(), 9, mtime=0))
            raw = json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode(); h = hashlib.sha256(raw).hexdigest()[:16]
            if h != s.get("kenmerk") or not os.path.exists(p): z = gzip.compress(raw, 9, mtime=0); write(p, z); s.update(kenmerk=h, veranderd=now, bytes=len(z))
            s.update(gelukt=now, fout=None); print(f"{n}: {note}, {s['bytes'] // 1024} KB, {time.time() - t:.0f} s")
        except Exception as e: failed = True; s["fout"] = f"{type(e).__name__}: {e}"[:200]; print(f"{n}: MISLUKT {s['fout']}")
        write(sp, json.dumps(state, indent=1, ensure_ascii=False).encode())
    return failed

if __name__ == "__main__": sys.exit(1 if main() else 0)
